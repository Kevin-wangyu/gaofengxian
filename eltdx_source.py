# -*- coding: utf-8 -*-
"""多数据源适配层：quantdb（既有基线，只读） + eltdx（在线增量，独立目录）。

设计原则（用户第71轮拍板）：
1. 既有 quantdb 派生文件 daily_bw.parquet / daily_fw.parquet / limitup_days.parquet
   绝不被覆盖或重写；eltdx 只把「quantdb 最大日期之后」的缺失日期写入 data/eltdx/。
2. 两源统一适配：视图层按 (symbol, dt) 优先级读 quantdb 优先、eltdx 补尾，
   已有标的/日期/数据项即跳过，不静默覆盖已有数据。
3. 增量行的全部派生字段（MA、fhsl/rank、max20、亮暗分区、12 窗口基因次数、
   free_float_mv、fhsl_pct、c70/c90/profit_pct）复用 build_data.py 与
   filter_fields.py 的原始计算逻辑，口径与历史行完全一致。
4. 复权基准取自 quantdb 最后共同交易日的 hfq/qfq 因子（bw/ua、fw/ua），
   不臆造 eltdx 后复权系数；未复权 OHLC/成交量与 quantdb 逐例核对一致。
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import date, datetime
from pathlib import Path

import duckdb
import numpy as np

PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
MAIN_PREFIX = r"^(000|001|002|003|600|601|603|605)"
ITEM_KEYS = ("kline_bw", "kline_fw", "limitup", "indicators", "chips", "genes")
STATE_LOCK = threading.RLock()


def log(msg: str) -> None:
    print(f"[eltdx {time.time() - t0:6.1f}s] {msg}", flush=True)


t0 = time.time()


def source_dir() -> Path:
    """eltdx 增量落地目录；可由 source_paths.json 的 eltdx.current 覆盖。"""
    try:
        cfg = json.loads((DATA / "source_paths.json").read_text(encoding="utf-8"))
        cur = cfg.get("eltdx", {}).get("current")
        if isinstance(cur, str) and cur.strip() and Path(cur).is_absolute():
            p = Path(cur.strip())
            p.mkdir(parents=True, exist_ok=True)
            return p
    except Exception:
        pass
    p = DATA / "eltdx"
    p.mkdir(parents=True, exist_ok=True)
    return p


def quantdb_root() -> Path:
    try:
        cfg = json.loads((DATA / "source_paths.json").read_text(encoding="utf-8"))
        cur = cfg.get("quantdb", {}).get("current")
        if isinstance(cur, str) and cur.strip() and Path(cur).is_absolute():
            return Path(cur.strip())
    except Exception:
        pass
    return Path(r"D:\Users\KFish\Documents\Data\quantdb")


def q(path: Path) -> str:
    return str(path).replace("'", "''")


def base_max_date() -> str | None:
    c = duckdb.connect()
    try:
        r = c.execute(f"SELECT max(strftime(dt,'%Y-%m-%d')) FROM read_parquet('{q(DATA / 'daily_bw.parquet')}')").fetchone()
        return r[0] if r else None
    finally:
        c.close()


def meta_path() -> Path:
    return source_dir() / "meta.json"


def eltdx_meta() -> dict:
    try:
        return json.loads(meta_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def parquet_list(base_name: str, inc_name: str | None = None) -> str:
    """返回 read_parquet([...]) 的文件列表字面量；quantdb 在前（不覆盖优先），eltdx 增量在后。"""
    files = [str(DATA / base_name)]
    inc = source_dir() / inc_name if inc_name else None
    if inc and inc.exists():
        files.append(str(inc))
    return "[" + ", ".join("'" + f.replace("'", "''") + "'" for f in files) + "]"


def universe() -> list[tuple[str, str]]:
    """既有主板股票池 → eltdx 代码映射（不扩大 universe，不臆造 free_shares）。"""
    c = duckdb.connect()
    try:
        syms = [r[0] for r in c.execute(
            f"SELECT symbol FROM read_parquet('{q(DATA / 'stocks.parquet')}') ORDER BY symbol"
        ).fetchall()]
    finally:
        c.close()
    return [(s, ("sh" if s.startswith("6") else "sz") + s.split(".")[0]) for s in syms]


def fetch_bars(codes: list[str], count: int = 25, log_fn=None, workers: int = 1) -> dict[str, list[dict]]:
    """批量拉取 eltdx 不复权日线（与 quantdb daily_unadjusted 同口径）。

    workers>1 时按 100 只分块并发（每线程独立 Client），保持返回顺序确定。
    """
    import eltdx

    chunks = [codes[i:i + 100] for i in range(0, len(codes), 100)]

    def _one(chunk: list[str]) -> dict[str, list[dict]]:
        client = eltdx.Client()
        part: dict[str, list[dict]] = {}
        try:
            res = client.bars.get(chunk, period="day", adjust="none", count=count, all_pages=False)
            for code, series in res.items():
                bars = []
                for b in series.bars:
                    dt = b.time.date().isoformat() if hasattr(b.time, "date") else str(b.time)[:10]
                    bars.append({
                        "dt": dt, "open": float(b.open), "high": float(b.high),
                        "low": float(b.low), "close": float(b.close),
                        "volume": float(b.volume_lots) * 100.0,
                        "amount": round(float(b.amount) / 1e4, 2),
                    })
                part[code] = bars
        finally:
            client.close()
        return part

    out: dict[str, list[dict]] = {}
    if workers > 1 and len(chunks) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=workers) as ex:
            parts = list(ex.map(_one, chunks))
        for part in parts:
            out.update(part)
            if log_fn:
                log_fn(f"拉取 eltdx 行情 {len(out):,}/{len(codes)}（并发 {workers}）")
    else:
        client = eltdx.Client()
        try:
            for i, chunk in enumerate(chunks):
                res = client.bars.get(chunk, period="day", adjust="none", count=count, all_pages=False)
                for code, series in res.items():
                    bars = []
                    for b in series.bars:
                        dt = b.time.date().isoformat() if hasattr(b.time, "date") else str(b.time)[:10]
                        bars.append({
                            "dt": dt, "open": float(b.open), "high": float(b.high),
                            "low": float(b.low), "close": float(b.close),
                            "volume": float(b.volume_lots) * 100.0,
                            "amount": round(float(b.amount) / 1e4, 2),
                        })
                    out[code] = bars
                if log_fn:
                    log_fn(f"拉取 eltdx 行情 {min(i + 100, len(codes))}/{len(codes)}")
        finally:
            client.close()
    return out


def _overlap_factors(c: duckdb.DuckDBPyConnection, last_dt: str) -> dict[str, tuple[float, float]]:
    """每只股票在最后共同交易日的 hfq/qfq 系数：bw/ua、fw/ua。"""
    root = quantdb_root()
    ua = root / "1_kline_data" / "daily_unadjusted" / f"dt={last_dt.replace('-', '')}" / "data.parquet"
    rows = c.execute(f"""
        SELECT b.symbol, b.close / u.close AS hfq_f, f.close / u.close AS qfq_f
        FROM read_parquet('{q(DATA / 'daily_bw.parquet')}') b
        JOIN read_parquet('{q(DATA / 'daily_fw.parquet')}') f ON f.symbol=b.symbol AND f.dt=b.dt
        JOIN read_parquet('{q(ua)}') u ON u.symbol=b.symbol AND CAST(u.time AS DATE)=b.dt
        WHERE b.dt = CAST('{last_dt}' AS DATE) AND u.close > 0
    """).fetchall()
    return {r[0]: (float(r[1]), float(r[2])) for r in rows}


def _existing_inc_keys(name: str) -> set[tuple[str, str]]:
    p = source_dir() / name
    if not p.exists():
        return set()
    c = duckdb.connect()
    try:
        return set(c.execute(
            f"SELECT symbol, strftime(dt,'%Y-%m-%d') FROM read_parquet('{q(p)}')"
        ).fetchall())
    finally:
        c.close()


def universe_count() -> int:
    c = duckdb.connect()
    try:
        return int(c.execute(f"SELECT count(*) FROM read_parquet('{q(DATA / 'stocks.parquet')}')").fetchone()[0])
    finally:
        c.close()


def _empty_plan(bm: str, last: str, eltdx_max: str | None, sym_count: int) -> dict:
    return {
        "ok": True, "base_max_date": bm, "last_date": last, "refresh_date": None, "eltdx_max_date": eltdx_max,
        "dates": [], "date_range": None, "symbol_count": 0, "universe_count": sym_count,
        "pending_cells": 0, "skipped_cells": 0, "items": list(ITEM_KEYS),
        "items_desc": {
            "kline_bw": "后复权日线 OHLC/成交量/成交额",
            "kline_fw": "前复权日线 OHLC/成交量/成交额",
            "limitup": "逐日涨停标记",
            "indicators": "MA5~250 / 自由换手率 / 排名 / max20 / 亮暗分区",
            "chips": "筹码分布所需 low/high/close/fhsl 与 c70/c90/profit_pct",
            "genes": "6 窗口 × 2 类基因次数 / 自由流通市值 / 换手分位",
        },
        "no_factor_symbols": [], "needs_confirmation": False,
    }


def plan() -> dict:
    """只读探查待补日期/标的/数据项；不做任何写入。

    第89轮性能修复：探查阶段只用 3 只高流动性标的（约 1.5s）取得在线交易日历，
    再与增量 parquet 已有键比对得出精确的待补记录数；不再在探查阶段全市场拉取
    3402 只 × 25 根日线（原耗时约 150~200s）。全市场拉取仅在用户确认后的 apply() 执行。
    """
    with STATE_LOCK:
        bm = base_max_date()
        meta = eltdx_meta()
        last = meta.get("last_date") or bm
        if not last:
            raise RuntimeError("基线 quantdb 数据不存在，无法规划 eltdx 增量")
        floor = max(bm, last)
        # 活跃标的探查在线交易日（000001/600519/000858 覆盖全部 A 股交易日，不停牌）
        probe = fetch_bars(["000001", "600519", "000858"], count=10)
        probe_max = max((b["dt"] for v in probe.values() for b in v), default=None)
        # 第92轮：数据库当前最新日期（> 基线）必须同步刷新——未收盘更新后收盘数据会变化；
        # 仅刷新这一个日期，历史日期不回写。
        refresh_date = last if last and last > bm else None
        new_dates = {b["dt"] for v in probe.values() for b in v if b["dt"] > floor}
        if not new_dates and not refresh_date:
            return _empty_plan(bm, last, probe_max, sym_count=universe_count())
        dates = sorted(new_dates | ({refresh_date} if refresh_date else set()))
        syms = universe()
        inc_bw = _existing_inc_keys("daily_bw.parquet")
        inc_fw = _existing_inc_keys("daily_fw.parquet")
        inc_lu = _existing_inc_keys("limitup_days.parquet")
        already = 0
        pending = 0
        pending_syms = 0
        for sym, _ in syms:
            done = 0
            for d in dates:
                if d == refresh_date:
                    continue  # 刷新日无论是否已有都算待写
                key = (sym, d)
                if key in inc_bw and key in inc_fw and key in inc_lu:
                    done += 1
            already += done
            miss = len(dates) - done
            pending += miss
            if miss:
                pending_syms += 1
        return {
            "ok": True,
            "base_max_date": bm,
            "last_date": last,
            "refresh_date": refresh_date,
            "eltdx_max_date": probe_max,
            "dates": dates,
            "date_range": (dates[0], dates[-1]) if dates else None,
            "symbol_count": pending_syms,
            "universe_count": len(syms),
            "pending_cells": pending,
            "skipped_cells": already,
            "items": list(ITEM_KEYS),
            "items_desc": {
                "kline_bw": "后复权日线 OHLC/成交量/成交额",
                "kline_fw": "前复权日线 OHLC/成交量/成交额",
                "limitup": "逐日涨停标记",
                "indicators": "MA5~250 / 自由换手率 / 排名 / max20 / 亮暗分区",
                "chips": "筹码分布所需 low/high/close/fhsl 与 c70/c90/profit_pct",
                "genes": "6 窗口 × 2 类基因次数 / 自由流通市值 / 换手分位",
            },
            "no_factor_symbols": [],
            "needs_confirmation": pending > 0,
        }


def fetch_realtime_day(codes: list[str], dt: str, log_fn=None) -> dict[str, list[dict]]:
    """按日期一次返回全市场当日 OHLC 快照（eltdx realtime_rank，约 10s）。

    仅适用「当日」行情；历史日期 eltdx 无全市场按日接口，仍走 fetch_bars。
    与 bars.get 不复权日线逐字段一致（volume_hand×100 股，amount/1e4 万元）。
    """
    import eltdx

    client = eltdx.Client()
    out: dict[str, list[dict]] = {}
    try:
        r = client.helpers.realtime_rank(category="沪深A股", count=10000)
        want = set(codes)
        for row in r.rows:
            if row.full_code not in want or not row.last_price or row.raw is None:
                continue
            out[row.full_code] = [{
                "dt": dt, "open": float(row.raw.open_price), "high": float(row.raw.high_price),
                "low": float(row.raw.low_price), "close": float(row.last_price),
                "volume": float(row.volume_hand) * 100.0,
                "amount": round(float(row.amount) / 1e4, 2),
            }]
        if log_fn:
            log_fn(f"按日期 {dt} 一次返回全市场快照 {len(out):,} 只")
    finally:
        client.close()
    return out


def _write_inc(name: str, rows: list[dict], cols: list[str], replace_dates: list[str] | None = None) -> int:
    """仅追加/补齐增量文件中缺失的 (symbol, dt)；replace_dates 内日期先删旧行再写。"""
    import pandas as pd

    p = source_dir() / name
    if not rows:
        return 0
    df = pd.DataFrame(rows)[cols]
    if p.exists():
        old = duckdb.connect().execute(f"SELECT * FROM read_parquet('{q(p)}')").df()
        if replace_dates:
            old = old[~old["dt"].astype(str).str[:10].isin(replace_dates)]
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(subset=["symbol", "dt"], keep="first").sort_values(["symbol", "dt"])
    tmp = p.with_suffix(".tmp.parquet")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, p)
    return len(df)


def _write_inc_dates(name: str, rows: list[dict], keys: list[str], replace_dates: list[str] | None = None) -> int:
    """按指定键（如 dt 或 dt,symbol）追加增量；replace_dates 内的日期先剔除旧行再写入。"""
    import pandas as pd

    if not rows:
        return 0
    p = source_dir() / name
    df = pd.DataFrame(rows)
    if p.exists():
        old = duckdb.connect().execute(f"SELECT * FROM read_parquet('{q(p)}')").df()
        if replace_dates:
            old = old[~old["dt"].astype(str).str[:10].isin(replace_dates)]
        df = pd.concat([old, df], ignore_index=True)
    df = df.drop_duplicates(subset=keys, keep="first").sort_values(keys)
    tmp = p.with_suffix(".tmp.parquet")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, p)
    return len(df)


def backfill_pool_views(dates: list[str] | None = None, log_fn=log,
                        replace_dates: list[str] | None = None) -> dict:
    """补齐股票池依赖的 daily_counts / day_hits 增量（仅按 max20_gt50 口径，与 build_data.py 一致）。"""
    inc = source_dir() / "daily_bw.parquet"
    if not inc.exists():
        return {"daily_counts": 0, "day_hits": 0}
    rep = set(replace_dates or [])
    c = duckdb.connect()
    try:
        have = set(c.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') FROM read_parquet('{q(source_dir() / 'daily_counts.parquet')}')"
        ).fetchall()) if (source_dir() / "daily_counts.parquet").exists() else set()
        all_dates = {r[0] for r in c.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') FROM read_parquet('{q(inc)}')"
        ).fetchall()}
        todo = sorted(((all_dates if dates is None else set(dates) & all_dates) - have) | (rep & all_dates))
        if not todo:
            return {"daily_counts": 0, "day_hits": 0}
        din = ",".join("'" + d + "'" for d in todo)
        dc = c.execute(f"""SELECT CAST(dt AS DATE) AS dt, count(*) AS cnt FROM read_parquet('{q(inc)}')
            WHERE strftime(dt,'%Y-%m-%d') IN ({din}) AND max20_gt50 GROUP BY dt ORDER BY dt""").df()
        dh = c.execute(f"""SELECT CAST(dt AS DATE) AS dt, symbol FROM read_parquet('{q(inc)}')
            WHERE strftime(dt,'%Y-%m-%d') IN ({din}) AND max20_gt50 ORDER BY dt, symbol""").df()
        n_dc = _write_inc_dates("daily_counts.parquet", dc.to_dict("records"), ["dt"], replace_dates or None)
        n_dh = _write_inc_dates("day_hits.parquet", dh.to_dict("records"), ["dt", "symbol"], replace_dates or None)
        log_fn(f"股票池依赖补齐：daily_counts={n_dc:,} day_hits={n_dh:,} 日期={todo}")
        return {"daily_counts": n_dc, "day_hits": n_dh}
    finally:
        c.close()


def apply(pl: dict | None = None, log_fn=log) -> dict:
    """执行已确认的增量更新：计算完整派生字段并只写入新的 (symbol, dt)。"""
    from filter_fields import build_extras_table, merge_into_bw_final

    pl = pl or plan()
    if not pl["dates"] or pl["pending_cells"] == 0:
        return {"ok": True, "skipped": True, "message": "eltdx 无缺失日期，跳过更新", "last_date": pl["last_date"]}

    bm = pl["base_max_date"]
    syms = universe()
    codes_all = [code for _, code in syms]
    new_dates = set(pl["dates"])
    refresh_date = pl.get("refresh_date")
    today = date.today().isoformat()
    # 第92轮：当日数据优先按日期一次取全市场快照（~10s，避免 3402 只逐只查询）；
    # 历史日期 eltdx 无按日全市场 OHLC 接口，只取待补日期+1根的最小窗口。
    hist_dates = [d for d in pl["dates"] if not (d == today and d == pl.get("eltdx_max_date"))]
    bars_by_code: dict[str, list[dict]] = {}
    if not hist_dates:
        log_fn(f"按日期 {today} 一次获取全市场行情…")
        bars_by_code = fetch_realtime_day(codes_all, today, log_fn=log_fn)
    else:
        log_fn("开始拉取全市场 eltdx 行情…")
        bars_by_code = fetch_bars(codes_all, count=len(hist_dates) + 1, log_fn=log_fn, workers=4)
        if today in new_dates and today == pl.get("eltdx_max_date"):
            rt = fetch_realtime_day(codes_all, today, log_fn=log_fn)
            for code, rows in rt.items():
                exist = {b["dt"] for b in bars_by_code.get(code, [])}
                bars_by_code.setdefault(code, []).extend(b for b in rows if b["dt"] not in exist)
    c0 = duckdb.connect()
    try:
        factors = _overlap_factors(c0, bm)
        stocks = c0.execute(f"SELECT * FROM read_parquet('{q(DATA / 'stocks.parquet')}')").fetchall()
        stock_cols = [d[0] for d in c0.execute(f"DESCRIBE SELECT * FROM read_parquet('{q(DATA / 'stocks.parquet')}')").fetchall()]
    finally:
        c0.close()

    # 1) 组装新增行（不复权 ua + 按 quantdb 因子折算的前/后复权）；refresh_date 同样重新计算
    new_bw, new_fw, new_ua = [], [], []
    for sym, code in syms:
        fac = factors.get(sym)
        if not fac:
            continue
        hfq, qfq = fac
        for b in bars_by_code.get(code, []):
            if b["dt"] not in new_dates or b["dt"] <= bm:
                continue
            new_ua.append((sym, b["dt"], b["open"], b["high"], b["low"], b["close"], b["volume"], b["amount"]))
            new_bw.append((sym, b["dt"], b["open"] * hfq, b["high"] * hfq, b["low"] * hfq,
                           b["close"] * hfq, b["volume"], b["amount"]))
            new_fw.append((sym, b["dt"], b["open"] * qfq, b["high"] * qfq, b["low"] * qfq,
                           b["close"] * qfq, b["volume"], b["amount"]))
    if not new_bw:
        return {"ok": True, "skipped": True, "message": "eltdx 无新增可写标的日期", "last_date": pl["last_date"]}

    work = source_dir() / "_work.duckdb"
    if work.exists():
        work.unlink()
    con = duckdb.connect(str(work))
    try:
        con.execute("SET threads=10")
        con.execute("SET memory_limit='14GB'")
        con.execute("SET preserve_insertion_order=false")
        con.execute("CREATE TABLE stocks (" + ", ".join(
            f"{c} {'BIGINT' if c == 'free_shares' else 'VARCHAR'}" for c in stock_cols) + ")")
        con.executemany("INSERT INTO stocks VALUES (" + ",".join("?" for _ in stock_cols) + ")", stocks)

        # 合并基线 + 既有增量（排除待刷日期）+ 本次新增：保证 MA/fhsl/max20 等滚动窗口完整
        import pandas as pd
        bw_cols = ["symbol", "dt", "open", "high", "low", "close", "volume", "amount"]
        dts_sql = ",".join("'" + d + "'" for d in new_dates)
        inc_bw_p = q(source_dir() / "daily_bw.parquet")
        inc_fw_p = q(source_dir() / "daily_fw.parquet")
        con.register("_new_bw", pd.DataFrame(new_bw, columns=bw_cols))
        con.execute(f"""CREATE OR REPLACE TABLE bw AS
            SELECT symbol, CAST(dt AS DATE) AS dt, "open", high, low, close, volume, amount
            FROM read_parquet('{q(DATA / 'daily_bw.parquet')}')
            UNION ALL SELECT symbol, CAST(dt AS DATE), "open", high, low, close, volume, amount
            FROM _new_bw
            UNION ALL SELECT symbol, CAST(dt AS DATE), "open", high, low, close, volume, amount
            FROM read_parquet('{inc_bw_p}')
            WHERE strftime(dt,'%Y-%m-%d') NOT IN ({dts_sql}) AND dt > CAST('{bm}' AS DATE)""")

        con.register("_new_fw", pd.DataFrame(new_fw, columns=bw_cols))
        con.execute(f"""CREATE OR REPLACE TABLE fw AS
            SELECT symbol, CAST(dt AS DATE) AS dt, "open", high, low, close, volume, amount
            FROM read_parquet('{q(DATA / 'daily_fw.parquet')}')
            UNION ALL SELECT symbol, CAST(dt AS DATE), "open", high, low, close, volume, amount
            FROM _new_fw
            UNION ALL SELECT symbol, CAST(dt AS DATE), "open", high, low, close, volume, amount
            FROM read_parquet('{inc_fw_p}')
            WHERE strftime(dt,'%Y-%m-%d') NOT IN ({dts_sql}) AND dt > CAST('{bm}' AS DATE)""")

        ua_cols = ["symbol", "dt", "open", "high", "low", "close", "volume", "amount"]
        con.register("_new_ua", pd.DataFrame(new_ua, columns=ua_cols))
        con.register("_fac", pd.DataFrame([(s, f[0]) for s, f in factors.items()], columns=["symbol", "hfq"]))
        root = quantdb_root()
        ua_glob = str(root / r"1_kline_data\daily_unadjusted\dt=*\data.parquet")
        con.execute(f"""CREATE OR REPLACE TABLE ua AS
            SELECT symbol, CAST(time AS DATE) AS dt, "open", high, low, close, volume, amount
            FROM read_parquet('{q(ua_glob)}')
            WHERE CAST(time AS DATE) >= CAST('{bm}' AS DATE) - INTERVAL 10 DAY
            UNION ALL SELECT symbol, CAST(dt AS DATE), "open", high, low, close, volume, amount FROM _new_ua
            UNION ALL SELECT b.symbol, CAST(b.dt AS DATE), b."open"/f.hfq, b.high/f.hfq,
                             b.low/f.hfq, b.close/f.hfq, b.volume, b.amount
            FROM read_parquet('{inc_bw_p}') b JOIN _fac f ON f.symbol = b.symbol
            WHERE strftime(b.dt,'%Y-%m-%d') NOT IN ({dts_sql}) AND b.dt > CAST('{bm}' AS DATE)""")

        # 交易日历：既有日历 + 新增日期，pos 保持历史序号不变
        cal_file = str(root / r"2_base_sector\trading_calendar\trading_days.parquet")
        con.execute(f"""CREATE OR REPLACE TABLE cal AS
            SELECT row_number() OVER (ORDER BY d) AS pos, d AS dt FROM (
              SELECT DISTINCT CAST(strptime(CAST(TradingDate AS VARCHAR), '%Y%m%d') AS DATE) AS d
              FROM read_parquet('{q(cal_file)}') WHERE IsTradingDay = 1
              UNION SELECT DISTINCT CAST(dt AS DATE) FROM _new_bw
            )""")

        log_fn(f"已载入合并历史 + 新增 {len(new_bw):,} 行（{len(new_dates)} 个日期）")

        # 以下 SQL 与 build_data.py 第 3b~7 节逐字等价
        con.execute("""CREATE OR REPLACE TABLE ua_lag AS
            SELECT *, lag(close) OVER (PARTITION BY symbol ORDER BY dt) AS prev_c FROM ua""")
        con.execute("""CREATE OR REPLACE TABLE limitup_days AS
            SELECT symbol, dt,
                   CASE WHEN volume > 0 AND prev_c IS NOT NULL
                             AND close >= round(prev_c * 1.098, 2) - 0.01
                        THEN TRUE ELSE FALSE END AS is_limitup
            FROM ua_lag""")
        MA_N = (5, 10, 20, 30, 60, 120, 250)
        ma_expr = ", ".join(
            f"avg(close) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN {n-1} PRECEDING AND CURRENT ROW) AS ma{n}"
            for n in MA_N)
        con.execute(f"CREATE OR REPLACE TABLE bw_ma AS SELECT *, {ma_expr} FROM bw")
        con.execute(f"CREATE OR REPLACE TABLE fw_ma AS SELECT *, {ma_expr} FROM fw")
        lead_expr = ", ".join(f"lead(high, {i}) OVER w AS lh{i}" for i in range(1, 21))
        max_expr = "greatest(" + ",".join(f"lh{i}" for i in range(1, 21)) + ")"
        con.execute(f"""CREATE OR REPLACE TABLE bw_sig AS
            SELECT symbol, dt, "open", high, low, close, volume, amount,
                   ma5, ma10, ma20, ma30, ma60, ma120, ma250,
                   {lead_expr},
                   count(high) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 1 FOLLOWING AND 20 FOLLOWING) AS fut_n
            FROM bw_ma
            WINDOW w AS (PARTITION BY symbol ORDER BY dt ROWS BETWEEN UNBOUNDED PRECEDING AND 20 FOLLOWING)""")
        con.execute(f"""CREATE OR REPLACE TABLE bw_sig2 AS
            SELECT *, CAST(CASE WHEN fut_n = 20 AND {max_expr} / NULLIF(close, 0) > 1.5 THEN 1 ELSE 0 END AS BOOLEAN) AS max20_gt50
            FROM bw_sig""")
        con.execute("""CREATE OR REPLACE TABLE bw_turn AS
            SELECT b.*, p.pos, b.volume / NULLIF(s.free_shares, 0) * 100.0 AS fhsl,
                   row_number() OVER (PARTITION BY b.symbol ORDER BY b.dt) AS seq
            FROM bw_sig2 b JOIN stocks s ON s.symbol = b.symbol JOIN cal p ON p.dt = b.dt""")
        con.execute("""CREATE OR REPLACE TABLE bw_turn2 AS SELECT *,
            avg(fhsl) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS fhsl_ma5
            FROM bw_turn""")
        con.execute("""CREATE OR REPLACE TABLE bw_valid AS SELECT *,
            CASE WHEN seq >= 5 AND fhsl_ma5 IS NOT NULL THEN fhsl_ma5 END AS fhsl_ma5_valid FROM bw_turn2""")
        con.execute("""CREATE OR REPLACE TABLE bw_rank AS SELECT *,
            rank_n_raw AS rank_n,
            CAST(CASE WHEN fhsl_ma5_valid IS NULL THEN 0 ELSE rank_total END AS INTEGER) AS rank_total
            FROM (SELECT *, rank() OVER (PARTITION BY dt ORDER BY fhsl_ma5_valid DESC NULLS LAST) AS rank_n_raw,
                         count(fhsl_ma5_valid) OVER (PARTITION BY dt) AS rank_total FROM bw_valid)""")
        con.execute("""CREATE OR REPLACE TABLE bw_rank2 AS SELECT *,
            CAST(CASE WHEN fhsl_ma5_valid IS NULL THEN NULL ELSE rank_n END AS INTEGER) AS rank_n_final
            FROM bw_rank""")
        con.execute("CREATE OR REPLACE TABLE hits AS SELECT symbol, dt, pos FROM bw_rank2 WHERE max20_gt50")
        con.execute("CREATE OR REPLACE TABLE hits2 AS SELECT *, lag(pos) OVER (PARTITION BY symbol ORDER BY pos) AS prev_pos FROM hits")
        con.execute("""CREATE OR REPLACE TABLE hits3 AS SELECT *,
            sum(CASE WHEN prev_pos IS NULL OR pos - prev_pos > 10 THEN 1 ELSE 0 END)
              OVER (PARTITION BY symbol ORDER BY pos ROWS UNBOUNDED PRECEDING) AS seg FROM hits2""")
        con.execute("CREATE OR REPLACE TABLE seg_range AS SELECT symbol, seg, min(pos) AS lo, max(pos) AS hi FROM hits3 GROUP BY symbol, seg")
        con.execute("""CREATE OR REPLACE TABLE cover_map AS SELECT DISTINCT b.symbol, b.pos
            FROM bw_rank2 b JOIN seg_range r ON b.symbol = r.symbol AND b.pos BETWEEN r.lo AND r.hi""")
        con.execute("""CREATE OR REPLACE TABLE seg_window AS SELECT r.symbol, r.seg, r.lo, r.hi, b.pos, b.high
            FROM seg_range r JOIN bw_rank2 b ON b.symbol = r.symbol AND b.pos BETWEEN r.lo AND r.hi + 20""")
        con.execute("""CREATE OR REPLACE TABLE seg_peak AS SELECT symbol, seg, lo, min(pos) AS peak_pos FROM (
            SELECT *, max(high) OVER (PARTITION BY symbol, seg) AS seg_maxh FROM seg_window) t
            WHERE high = seg_maxh GROUP BY symbol, seg, lo""")
        con.execute("""CREATE OR REPLACE TABLE zone_map AS SELECT DISTINCT b.symbol, b.pos,
            CASE WHEN m.pos IS NOT NULL THEN 2 WHEN p.peak_pos IS NOT NULL AND b.pos BETWEEN p.lo AND p.peak_pos THEN 1 ELSE 0 END AS zone
            FROM bw_rank2 b LEFT JOIN cover_map m ON m.symbol = b.symbol AND m.pos = b.pos
            LEFT JOIN seg_peak p ON p.symbol = b.symbol AND b.pos BETWEEN p.lo AND p.peak_pos""")
        con.execute("""CREATE OR REPLACE TABLE bw_final AS
            SELECT b.symbol, b.dt, b."open" AS open, b.high, b.low, b.close, b.volume, b.amount,
                   b.ma5, b.ma10, b.ma20, b.ma30, b.ma60, b.ma120, b.ma250,
                   round(b.fhsl, 6) AS fhsl, round(b.fhsl_ma5, 6) AS fhsl_ma5,
                   b.rank_n_final AS rank_n, b.rank_total, b.max20_gt50,
                   CASE WHEN m.pos IS NULL THEN FALSE ELSE TRUE END AS cover,
                   COALESCE(z.zone, 0) AS zone, b.pos
            FROM bw_rank2 b LEFT JOIN cover_map m ON m.symbol = b.symbol AND m.pos = b.pos
            LEFT JOIN zone_map z ON z.symbol = b.symbol AND z.pos = b.pos""")
        log_fn("基础派生字段完成，开始 17 列选股/筹码派生字段（与 filter_fields.py 同口径）")
        build_extras_table(con, log=log_fn)
        merge_into_bw_final(con, write_parquet=False, log=log_fn)

        # 仅导出新增日期行；已有 (symbol, dt) 全部跳过
        bw_all_cols = [r[0] for r in con.execute("DESCRIBE bw_final").fetchall()]
        fw_all_cols = [r[0] for r in con.execute("DESCRIBE fw_ma").fetchall()]
        dt_in = ",".join("'" + d + "'" for d in pl["dates"])
        bw_rows = con.execute(
            f"SELECT {','.join(bw_all_cols)} FROM bw_final WHERE strftime(dt,'%Y-%m-%d') IN ({dt_in}) ORDER BY symbol, dt"
        ).df()
        fw_rows = con.execute(
            f"SELECT {','.join(fw_all_cols)} FROM fw_ma WHERE strftime(dt,'%Y-%m-%d') IN ({dt_in}) ORDER BY symbol, dt"
        ).df()
        lu_rows = con.execute(
            f"SELECT symbol, dt, is_limitup FROM limitup_days WHERE strftime(dt,'%Y-%m-%d') IN ({dt_in}) ORDER BY symbol, dt"
        ).df()
        inc_bw = _existing_inc_keys("daily_bw.parquet")
        inc_fw = _existing_inc_keys("daily_fw.parquet")
        inc_lu = _existing_inc_keys("limitup_days.parquet")
        rep = [refresh_date] if refresh_date else None
        bw_rows = bw_rows[~bw_rows.apply(lambda r: str(r["dt"])[:10] != refresh_date and (r["symbol"], str(r["dt"])[:10]) in inc_bw, axis=1)]
        fw_rows = fw_rows[~fw_rows.apply(lambda r: str(r["dt"])[:10] != refresh_date and (r["symbol"], str(r["dt"])[:10]) in inc_fw, axis=1)]
        lu_rows = lu_rows[~lu_rows.apply(lambda r: str(r["dt"])[:10] != refresh_date and (r["symbol"], str(r["dt"])[:10]) in inc_lu, axis=1)]
        n_bw = _write_inc("daily_bw.parquet", bw_rows.to_dict("records"), bw_all_cols, replace_dates=rep)
        n_fw = _write_inc("daily_fw.parquet", fw_rows.to_dict("records"), fw_all_cols, replace_dates=rep)
        n_lu = _write_inc("limitup_days.parquet", lu_rows.to_dict("records"), ["symbol", "dt", "is_limitup"], replace_dates=rep)
        backfill_pool_views(pl["dates"], log_fn, replace_dates=rep)
        all_dates = sorted(set(pl["dates"]) | set(eltdx_meta().get("dates", [])))
        result = {
            "ok": True, "skipped": False,
            "dates": pl["dates"], "date_range": [pl["dates"][0], pl["dates"][-1]],
            "last_date": max(all_dates), "base_max_date": bm,
            "rows": {"daily_bw": n_bw, "daily_fw": n_fw, "limitup_days": n_lu},
            "symbols": int(bw_rows["symbol"].nunique()) if len(bw_rows) else 0,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "source": "eltdx",
        }
        meta_path().write_text(json.dumps({**result, "dates": all_dates}, ensure_ascii=False, indent=2), encoding="utf-8")
        log_fn(f"增量写出完成：bw={n_bw:,} fw={n_fw:,} limitup={n_lu:,} 最新日期={result['last_date']}")
        return result
    finally:
        con.close()
        if work.exists():
            work.unlink()


def integrity_check() -> dict:
    """检查两源合并后的日期连续性、缺失、重复、派生字段与源数据一致性。"""
    c = duckdb.connect()
    issues: list[dict] = []
    try:
        bm = base_max_date()
        meta = eltdx_meta()
        bw_list = parquet_list("daily_bw.parquet", "daily_bw.parquet")
        fw_list = parquet_list("daily_fw.parquet", "daily_fw.parquet")
        lu_list = parquet_list("limitup_days.parquet", "limitup_days.parquet")
        stocks_n = c.execute(f"SELECT count(*) FROM read_parquet('{q(DATA / 'stocks.parquet')}')").fetchone()[0]

        # 1) 两源各自与合并视图的重复键
        for label, lst in (("daily_bw", bw_list), ("daily_fw", fw_list), ("limitup_days", lu_list)):
            dup = c.execute(f"""SELECT count(*) FROM (
                SELECT symbol, dt FROM read_parquet({lst}) GROUP BY symbol, dt HAVING count(*) > 1)""").fetchone()[0]
            if dup:
                issues.append({"level": "error", "type": "duplicate", "dataset": label, "count": dup})

        # 2) 日期连续性与每日覆盖
        dates = [r[0] for r in c.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') AS d FROM read_parquet({bw_list}) ORDER BY d"
        ).fetchall()]
        base_dates = [r[0] for r in c.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') AS d FROM read_parquet('{q(DATA / 'daily_bw.parquet')}') ORDER BY d"
        ).fetchall()]
        inc_dates = [r[0] for r in c.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') AS d FROM read_parquet('{q(source_dir() / 'daily_bw.parquet')}') ORDER BY d"
        ).fetchall()] if (source_dir() / "daily_bw.parquet").exists() else []
        if inc_dates and inc_dates[0] <= bm:
            issues.append({"level": "error", "type": "overlap_with_quantdb", "dates": inc_dates[:5]})
        if inc_dates and sorted(set(base_dates) & set(inc_dates)):
            issues.append({"level": "error", "type": "overlap_with_quantdb", "dates": sorted(set(base_dates) & set(inc_dates))[:5]})
        if inc_dates and inc_dates != sorted(inc_dates):
            issues.append({"level": "error", "type": "unsorted_increment", "dates": inc_dates[:5]})
        if inc_dates and meta.get("dates") and set(inc_dates) != set(meta["dates"]):
            issues.append({"level": "warn", "type": "meta_date_mismatch",
                           "meta": meta.get("dates"), "actual": inc_dates})
        if inc_dates and dates != sorted(set(base_dates) | set(inc_dates)):
            issues.append({"level": "error", "type": "date_gap", "detail": "合并日期与两源并集不一致"})
        for d in inc_dates:
            n = c.execute(
                f"SELECT count(*) FROM read_parquet('{q(source_dir() / 'daily_bw.parquet')}') WHERE strftime(dt,'%Y-%m-%d')=?", [d]
            ).fetchone()[0]
            if n < stocks_n * 0.9:
                issues.append({"level": "warn", "type": "partial_coverage", "date": d, "rows": n, "universe": stocks_n})

        # 3) 派生字段与源数据一致性（全量历史 + 增量）
        checks = {
            "fhsl": f"""SELECT count(*) FROM read_parquet({bw_list}) b JOIN read_parquet('{q(DATA / 'stocks.parquet')}') s
                        ON s.symbol=b.symbol WHERE s.free_shares>0 AND b.fhsl IS NOT NULL
                        AND abs(b.fhsl - b.volume/s.free_shares*100.0) > 0.001""",
            "fhsl_pct": f"""SELECT count(*) FROM read_parquet({bw_list}) WHERE rank_n IS NOT NULL AND rank_total>0 AND fhsl_pct IS NOT NULL
                        AND abs(fhsl_pct - round(100*(1-(rank_n-1)/rank_total),2)) > 0.011""",
            # 仅校验增量日期：quantdb 基线历史存在停牌/新股的 c70 等 NULL（既有口径，不重写基线）
            "free_float_mv": f"""SELECT count(*) FROM read_parquet({bw_list}) b JOIN read_parquet('{q(DATA / 'stocks.parquet')}') s
                        ON s.symbol=b.symbol WHERE strftime(b.dt,'%Y-%m-%d') > '{bm}' AND s.free_shares>0
                        AND (b.free_float_mv IS NULL OR NOT isfinite(b.free_float_mv))""",
            "bad_chip_fields": f"""SELECT count(*) FROM read_parquet({bw_list})
                        WHERE strftime(dt,'%Y-%m-%d') > '{bm}' AND
                        (c70 IS NULL OR c90 IS NULL OR profit_pct IS NULL
                           OR NOT isfinite(c70) OR NOT isfinite(c90) OR NOT isfinite(profit_pct) OR c70<0 OR c90<0)""",
            "null_extra_fields": f"""SELECT count(*) FROM read_parquet({bw_list}) WHERE strftime(dt,'%Y-%m-%d') > '{bm}' AND (
                        limup_m1 IS NULL OR limup_m3 IS NULL OR limup_m6 IS NULL OR limup_y1 IS NULL OR limup_y2 IS NULL OR limup_y3 IS NULL OR
                        lhb_m1 IS NULL OR lhb_m3 IS NULL OR lhb_m6 IS NULL OR lhb_y1 IS NULL OR lhb_y2 IS NULL OR lhb_y3 IS NULL OR
                        free_float_mv IS NULL OR fhsl_pct IS NULL OR c70 IS NULL OR c90 IS NULL OR profit_pct IS NULL)""",
            "fw_bw_alignment": f"""SELECT count(*) FROM read_parquet({bw_list}) b ANTI JOIN read_parquet({fw_list}) f
                        ON f.symbol=b.symbol AND f.dt=b.dt""",
            "lu_bw_alignment": f"""SELECT count(*) FROM read_parquet({bw_list}) b ANTI JOIN read_parquet({lu_list}) l
                        ON l.symbol=b.symbol AND l.dt=b.dt""",
            "base_fw_bw_alignment": f"""SELECT count(*) FROM read_parquet('{q(DATA / 'daily_bw.parquet')}') b
                        ANTI JOIN read_parquet('{q(DATA / 'daily_fw.parquet')}') f ON f.symbol=b.symbol AND f.dt=b.dt""",
            "base_lu_bw_alignment": f"""SELECT count(*) FROM read_parquet('{q(DATA / 'daily_bw.parquet')}') b
                        ANTI JOIN read_parquet('{q(DATA / 'limitup_days.parquet')}') l ON l.symbol=b.symbol AND l.dt=b.dt""",
        }
        if inc_dates:
            inc_bw_p = q(source_dir() / "daily_bw.parquet")
            checks["inc_fw_bw_alignment"] = f"""SELECT count(*) FROM read_parquet('{inc_bw_p}') b
                        ANTI JOIN read_parquet('{q(source_dir() / 'daily_fw.parquet')}') f ON f.symbol=b.symbol AND f.dt=b.dt"""
            checks["inc_lu_bw_alignment"] = f"""SELECT count(*) FROM read_parquet('{inc_bw_p}') b
                        ANTI JOIN read_parquet('{q(source_dir() / 'limitup_days.parquet')}') l ON l.symbol=b.symbol AND l.dt=b.dt"""
        detail = {k: c.execute(sql).fetchone()[0] for k, sql in checks.items()}
        if detail["fhsl"]:
            issues.append({"level": "error", "type": "fhsl_mismatch", "count": detail["fhsl"]})
        if detail["fhsl_pct"]:
            issues.append({"level": "error", "type": "fhsl_pct_mismatch", "count": detail["fhsl_pct"]})
        if detail["bad_chip_fields"]:
            issues.append({"level": "error", "type": "invalid_chip_fields", "count": detail["bad_chip_fields"]})
        if detail["free_float_mv"]:
            issues.append({"level": "error", "type": "null_free_float_mv", "count": detail["free_float_mv"]})
        if detail["null_extra_fields"]:
            issues.append({"level": "error", "type": "null_extra_fields", "count": detail["null_extra_fields"]})
        # baseline 的 fw/limitup 稀疏缺口是既有口径（limitup_days 仅存涨停日），增量不得新增缺口
        if detail["fw_bw_alignment"] > detail["base_fw_bw_alignment"]:
            issues.append({"level": "error", "type": "fw_missing_rows", "count": detail["fw_bw_alignment"] - detail["base_fw_bw_alignment"]})
        if detail["lu_bw_alignment"] > detail["base_lu_bw_alignment"]:
            issues.append({"level": "error", "type": "limitup_missing_rows", "count": detail["lu_bw_alignment"] - detail["base_lu_bw_alignment"]})
        for ik in ("inc_fw_bw_alignment", "inc_lu_bw_alignment"):
            if detail.get(ik):
                issues.append({"level": "error", "type": ik, "count": detail[ik]})

        # 4) 增量与 eltdx 在线源一致性（抽样每日 20 只核对不复权收盘价）
        src_check = {"sampled": 0, "mismatch": 0}
        if inc_dates:
            syms = universe()
            sample = syms[:20]
            live = fetch_bars([code for _, code in sample], count=25)
            inc_bw = source_dir() / "daily_bw.parquet"
            factors = _overlap_factors(c, bm)
            for sym, code in sample:
                fac = factors.get(sym)
                if not fac:
                    continue
                for b in live.get(code, []):
                    if b["dt"] not in inc_dates:
                        continue
                    src_check["sampled"] += 1
                    r = c.execute(
                        f"SELECT close FROM read_parquet('{q(inc_bw)}') WHERE symbol=? AND dt=CAST(? AS DATE)",
                        [sym, b["dt"]],
                    ).fetchone()
                    if not r or abs(float(r[0]) - b["close"] * fac[0]) > 0.02:
                        src_check["mismatch"] += 1
            if src_check["mismatch"]:
                issues.append({"level": "error", "type": "eltdx_source_mismatch", **src_check})

        return {
            "ok": not any(i["level"] == "error" for i in issues),
            "checked_at": datetime.now().isoformat(timespec="seconds"),
            "base_max_date": bm,
            "eltdx_last_date": meta.get("last_date"),
            "latest_date": dates[-1] if dates else None,
            "total_dates": len(dates),
            "total_rows": c.execute(f"SELECT count(*) FROM read_parquet({bw_list})").fetchone()[0],
            "universe": stocks_n,
            "increment_dates": inc_dates,
            "checks": detail,
            "source_sample": src_check,
            "issues": issues,
        }
    finally:
        c.close()


def cli() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="eltdx 增量数据源")
    ap.add_argument("action", choices=("plan", "apply", "check"))
    args = ap.parse_args()
    if args.action == "plan":
        print(json.dumps(plan(), ensure_ascii=False, indent=2))
    elif args.action == "apply":
        print(json.dumps(apply(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(integrity_check(), ensure_ascii=False, indent=2))


def reset_connections() -> None:
    """通知 app.py 重建内存 DuckDB 视图以加载新增量文件。"""
    import app
    with app.BUILD_LOCK:
        if app._con is not None:
            app._con.close()
        app._con = None
        app._STOCK_CACHE = None
        app._SCAN_CACHE.clear()
        app._LATEST_DAY_CACHE.clear()
        app._LHB_META_CACHE.clear()
        app._STOCK_RESP_CACHE.clear()
        app._LIMITUP_CACHE.clear()
        app._LHB_INDEX_CACHE.clear()
        app._MAINLINE_CACHE.clear()
    try:
        import sim_trade
        sim_trade.invalidate_views()
    except Exception:
        pass


if __name__ == "__main__":
    cli()
