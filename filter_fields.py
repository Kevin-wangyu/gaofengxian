# -*- coding: utf-8 -*-
"""条件选股派生字段物化：涨停/龙虎 6 窗口次数 + free_float_mv / fhsl_pct / c70 / c90 / profit_pct。

口径严格对齐 app.py::_limitup_counts、web/detail.html::countByWindows、
gene_analysis_1.py 与 docs/FILTER.md：
  窗口：m1=30、m3=90、m6=180、y1=365、y2=730、y3=1095（自然日含当日 [dt-(n-1), dt]）。
  limup_<k> = 窗口内 limitup_days.is_limitup IS TRUE 的交易日数
              （涨停 = 未复权价 c >= round(prev_c*1.098,2)-0.01 且 vol>0，按 symbol 匹配）
  lhb_<k>   = 窗口内 lhb_view 去重上榜日数（按 6 位 code 匹配，同日多原因计 1 次；
              龙虎榜源数据 2020-01 至今，此前日期为 0，不伪造历史）
  free_float_mv = round(stocks.free_shares * ua.c / 1e8, 2)  亿元（未复权收盘价）
  fhsl_pct      = round(100 * (1 - (rank_n - 1) / rank_total), 2)  %（rank_n 为空则 NULL）
  c70           = 600 档筹码三角分布衰减（computeChips 复刻）的 P85-P15 集中度（0-100）
  c90           = 同一筹码分布的 P95-P5 集中度（0-100，与 gene_analysis_1.py 逐日等价）
  profit_pct    = 同一筹码分布在当日 close 以下（获利筹码）的占比 ×100（0-100，同 gene_analysis_1.py::profit）

既供 build_data.py 全量构建调用，也可对已有 build.duckdb 单独回填并重写 daily_bw.parquet。
"""
from __future__ import annotations

import multiprocessing as mp
import time
from pathlib import Path

import duckdb
import numpy as np

N_BINS = 600
WIN_KEYS = ("m1", "m3", "m6", "y1", "y2", "y3")
WIN_DAYS = (30, 90, 180, 365, 730, 1095)
GENE_COLS = tuple(f"limup_{k}" for k in WIN_KEYS) + tuple(f"lhb_{k}" for k in WIN_KEYS)
EXTRA_COLUMNS = ("symbol", "dt") + GENE_COLS + ("free_float_mv", "fhsl_pct", "c70", "c90", "profit_pct")
DATA = Path(__file__).resolve().parent / "data"


def compute_chip_metrics(low: np.ndarray, high: np.ndarray, close: np.ndarray,
                         fhsl: np.ndarray, n_bins: int = N_BINS) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """与 gene_analysis_1.py::computeChips + profit/c70/c90 逐日等价的向量化实现（一次遍历同时算三档）。

    返回 (c70, c90, profit_pct)：
      c70 = P85-P15 / (P85+P15)，c90 = P95-P5 / (P95+P5)，profit_pct = close 以下筹码占比 ×100，单位均为 %。
    """
    lo = np.nanmin(low)
    hi = np.nanmax(high)
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        hi = lo + 1.0
    bin_w = (hi - lo) / n_bins
    prices = lo + bin_w * (np.arange(n_bins, dtype="float64") + 0.5)
    days = len(close)
    out70 = np.full(days, np.nan, dtype="float64")
    out90 = np.full(days, np.nan, dtype="float64")
    out_profit = np.full(days, np.nan, dtype="float64")
    chips = np.zeros(n_bins, dtype="float64")
    for start in range(0, days, 256):
        end = min(days, start + 256)
        l = low[start:end, None]
        h = high[start:end, None]
        cl = close[start:end, None]
        avg = (h + l + cl) / 3.0
        mask = (prices >= l) & (prices <= h)
        db = np.where((avg - l) != 0, avg - l, 1.0)
        da = np.where((h - avg) != 0, h - avg, 1.0)
        w = np.where(
            mask,
            np.where(prices <= avg, (prices - l) / db, 0.0)
            + np.where(prices > avg, (h - prices) / da, 0.0),
            0.0,
        )
        w = np.maximum(w, 0.0)
        s = w.sum(axis=1)
        t = fhsl[start:end] / 100.0
        turns = np.clip(np.where(np.isfinite(t), t, 0.0), 0.0, 0.95)
        keeps = 1.0 - turns
        ks = np.where(s > 0, turns / np.where(s > 0, s, 1.0), 0.0)
        for j in range(end - start):
            chips *= keeps[j]
            if s[j] > 0:
                chips += ks[j] * w[j]
            total = chips.sum()
            if total > 0:
                cdf = np.cumsum(chips)
                i5 = min(int(np.searchsorted(cdf, 0.05 * total, side="left")), n_bins - 1)
                i15 = min(int(np.searchsorted(cdf, 0.15 * total, side="left")), n_bins - 1)
                i85 = min(int(np.searchsorted(cdf, 0.85 * total, side="left")), n_bins - 1)
                i95 = min(int(np.searchsorted(cdf, 0.95 * total, side="left")), n_bins - 1)
                q70lo, q70hi = prices[i15], prices[i85]
                q90lo, q90hi = prices[i5], prices[i95]
                out70[start + j] = (q70hi - q70lo) / ((q70hi + q70lo) or 1.0) * 100.0
                out90[start + j] = (q90hi - q90lo) / ((q90hi + q90lo) or 1.0) * 100.0
                out_profit[start + j] = chips[prices <= cl[j, 0]].sum() / total * 100.0
    return out70, out90, out_profit


def compute_concentrations(low: np.ndarray, high: np.ndarray, close: np.ndarray,
                           fhsl: np.ndarray, n_bins: int = N_BINS) -> tuple[np.ndarray, np.ndarray]:
    """兼容旧调用：只返回 (c70, c90)。"""
    c70, c90, _ = compute_chip_metrics(low, high, close, fhsl, n_bins)
    return c70, c90


def compute_c70(low: np.ndarray, high: np.ndarray, close: np.ndarray,
                fhsl: np.ndarray, n_bins: int = N_BINS) -> np.ndarray:
    """兼容旧调用：只返回 c70。"""
    return compute_chip_metrics(low, high, close, fhsl, n_bins)[0]


def _window_counts(events: np.ndarray | None, dts: np.ndarray, days: int) -> np.ndarray:
    """自然日窗口 [dt-(days-1), dt]（含当日）内已排序事件数。"""
    if events is None or len(events) == 0:
        return np.zeros(len(dts), dtype="int32")
    left = np.searchsorted(events, dts - np.timedelta64(days - 1, "D"), side="left")
    right = np.searchsorted(events, dts, side="right")
    return (right - left).astype("int32")


def _symbol_worker(task):
    """单只股票：一次遍历算出 12 个窗口次数 + 5 个派生字段，返回列式数组字典。"""
    symbol, rows, lu_dates, lhb_dates, free_shares = task
    # rows: [(dt, low, high, close, fhsl, ua_c, rank_n, rank_total), ...]
    dts = np.array([r[0] for r in rows], dtype="datetime64[D]")
    low = np.array([r[1] if r[1] is not None else np.nan for r in rows], dtype="float64")
    high = np.array([r[2] if r[2] is not None else np.nan for r in rows], dtype="float64")
    close = np.array([r[3] if r[3] is not None else np.nan for r in rows], dtype="float64")
    fhsl = np.array([r[4] if r[4] is not None else np.nan for r in rows], dtype="float64")
    ua_c = np.array([r[5] if r[5] is not None else np.nan for r in rows], dtype="float64")
    rank_n = np.array([r[6] if r[6] is not None else np.nan for r in rows], dtype="float64")
    rank_total = np.array([r[7] if r[7] is not None else np.nan for r in rows], dtype="float64")

    out: dict[str, np.ndarray] = {"symbol": symbol, "dt": dts}
    for k, days in zip(WIN_KEYS, WIN_DAYS):
        out[f"limup_{k}"] = _window_counts(lu_dates, dts, days)
        out[f"lhb_{k}"] = _window_counts(lhb_dates, dts, days)

    # free_float_mv：亿元，未复权收盘价 × 自由流通股本
    if free_shares is not None and np.isfinite(free_shares) and free_shares > 0:
        mv = np.round(ua_c * float(free_shares) / 1e8, 2)
        mv = np.where(np.isfinite(mv), mv, np.nan)
    else:
        mv = np.full(len(rows), np.nan, dtype="float64")
    out["free_float_mv"] = mv

    # fhsl_pct：全市场换手率排名百分位（rank_n 为空则 NULL）
    valid = np.isfinite(rank_n) & np.isfinite(rank_total) & (rank_total > 0)
    pct = np.full(len(rows), np.nan, dtype="float64")
    pct[valid] = np.round(100.0 * (1.0 - (rank_n[valid] - 1.0) / rank_total[valid]), 2)
    out["fhsl_pct"] = pct

    out["c70"], out["c90"], out["profit_pct"] = compute_chip_metrics(low, high, close, fhsl)
    return out


def _safe_worker(task):
    """Windows spawn 不回传子进程 traceback，显式包装以便定位异常。"""
    import traceback
    try:
        return ("OK", _symbol_worker(task))
    except Exception:
        return ("ERR", task[0], traceback.format_exc())


def _stream_tasks(con):
    """按 symbol 分组流式产出 _symbol_worker 的任务参数。

    使用独立只读语义连接：DuckDB Python 的 con.execute() 返回同一连接对象，
    若边流式 fetchmany 边在主连接 INSERT，会把进行中的结果集覆盖掉。
    读取 con 所属的 DuckDB 文件（quantdb 基线构建为 build.duckdb，eltdx 增量为 _work.duckdb），
    避免增量构建误从旧基线库取数导致新增日期 17 列派生字段全为 NULL。
    """
    row = con.execute("SELECT database_name FROM duckdb_tables() WHERE table_name='bw_final' LIMIT 1").fetchone()
    db_name = row[0] if row else ""
    db_file = ""
    if db_name and db_name != "memory":
        for entry in con.execute("PRAGMA database_list").fetchall():
            if entry[1] == db_name and entry[2]:
                db_file = entry[2]
                break
    reader = duckdb.connect(db_file or str(DATA / "build.duckdb"), read_only=False)
    try:
        lu_by_sym: dict[str, list] = {}
        for sym, dt in reader.execute(
            "SELECT symbol, dt FROM limitup_days WHERE is_limitup IS TRUE ORDER BY symbol, dt"
        ).fetchall():
            lu_by_sym.setdefault(sym, []).append(np.datetime64(dt, "D"))
        lu_by_sym = {k: np.unique(np.array(v, dtype="datetime64[D]")) for k, v in lu_by_sym.items()}

        # 龙虎榜按 6 位代码去重上榜日，与 app._lhb_index() / web detail.countByWindows 完全一致。
        lhb_by_code: dict[str, list] = {}
        lhb_path = DATA / "lhb.parquet"
        if lhb_path.exists():
            for code, day in reader.execute(
                f"SELECT DISTINCT code, day FROM read_parquet('{str(lhb_path).replace(chr(39), chr(39)*2)}') ORDER BY code, day"
            ).fetchall():
                lhb_by_code.setdefault(str(code)[:6], []).append(np.datetime64(day, "D"))
        lhb_by_code = {k: np.unique(np.array(v, dtype="datetime64[D]")) for k, v in lhb_by_code.items()}

        fs_by_sym = {r[0]: r[1] for r in reader.execute("SELECT symbol, free_shares FROM stocks").fetchall()}
        # build.duckdb::ua 用 (c, vol)，eltdx 增量 _work.duckdb::ua 用 (close, volume)
        ua_cols = {r[0] for r in reader.execute("DESCRIBE ua").fetchall()}
        ua_c = "c" if "c" in ua_cols else "close"
        cur = reader.execute(f"""
            SELECT b.symbol, b.dt, b.low, b.high, b.close, b.fhsl,
                   b.rank_n, b.rank_total, u.{ua_c}, s.free_shares
            FROM bw_final b
            LEFT JOIN ua u ON u.symbol = b.symbol AND u.dt = b.dt
            LEFT JOIN stocks s ON s.symbol = b.symbol
            ORDER BY b.symbol, b.dt
        """)
        cur_sym = None
        rows: list = []
        while True:
            batch = cur.fetchmany(200_000)
            if not batch:
                break
            for r in batch:
                if cur_sym is not None and r[0] != cur_sym:
                    yield (cur_sym, rows, lu_by_sym.get(cur_sym),
                           lhb_by_code.get(cur_sym.split(".")[0][:6]), fs_by_sym.get(cur_sym))
                    rows = []
                cur_sym = r[0]
                # 顺序须与 _symbol_worker 一致：dt, low, high, close, fhsl, ua_c, rank_n, rank_total
                rows.append((r[1], r[2], r[3], r[4], r[5], r[8], r[6], r[7]))
        if cur_sym is not None and rows:
            yield (cur_sym, rows, lu_by_sym.get(cur_sym),
                   lhb_by_code.get(cur_sym.split(".")[0][:6]), fs_by_sym.get(cur_sym))
    finally:
        reader.close()


def _extra_table_ddl() -> str:
    cols = ["symbol VARCHAR", "dt DATE"]
    for c in GENE_COLS:
        cols.append(f"{c} INTEGER")
    cols += ["free_float_mv DOUBLE", "fhsl_pct DOUBLE", "c70 DOUBLE", "c90 DOUBLE", "profit_pct DOUBLE"]
    return "CREATE OR REPLACE TABLE bw_extras (" + ", ".join(cols) + ")"


def build_extras_table(con, n_workers: int | None = None, log=print) -> None:
    """计算 17 列派生字段并写入 con 中的 bw_extras 表（按 symbol, dt 唯一）。"""
    n_workers = n_workers or max(1, min(12, (mp.cpu_count() or 4) - 2))
    t0 = time.time()
    con.execute(_extra_table_ddl())
    import pandas as pd

    cols_sql = ", ".join(EXTRA_COLUMNS)

    def flush(chunks):
        df = pd.concat([pd.DataFrame(d) for d in chunks], ignore_index=True)
        con.register("_extras_chunk", df)
        con.execute(f"INSERT INTO bw_extras SELECT {cols_sql} FROM _extras_chunk")
        con.unregister("_extras_chunk")

    import itertools
    chunks = []
    done = 0
    # 分批在主线程消费 DuckDB 游标，避免 _handle_tasks 后台线程与主线程并发访问同一连接。
    gen = _stream_tasks(con)
    with mp.Pool(processes=n_workers) as pool:
        while True:
            batch = list(itertools.islice(gen, 120))
            if not batch:
                break
            for result in pool.imap_unordered(_safe_worker, batch, chunksize=1):
                if result[0] == "ERR":
                    raise RuntimeError(f"派生字段计算失败（{result[1]}）：\n{result[2]}")
                d = result[1]
                chunks.append(d)
                done += len(d["dt"])
                if log and len(chunks) >= 100:
                    flush(chunks)
                    chunks = []
                    log(f"  派生字段已写入 {done:,} 行（{time.time() - t0:.1f}s）")
    if chunks:
        flush(chunks)
    n = con.execute("SELECT count(*) FROM bw_extras").fetchone()[0]
    if log:
        log(f"派生字段完成：{n:,} 行，{time.time() - t0:.1f}s（{n_workers} 进程）")
    if n != done:
        raise RuntimeError(f"派生字段行数不一致：{n} != {done}")


def merge_into_bw_final(con, write_parquet: bool = True, log=print) -> None:
    """把 bw_extras 合并进 bw_final，并可选同步重写 daily_bw.parquet。"""
    # 兼容旧版 build.duckdb（bw_final 已含旧四列）：先移除旧派生列再统一并入。
    existing = {r[0] for r in con.execute("DESCRIBE bw_final").fetchall()}
    for c in EXTRA_COLUMNS[2:]:
        if c in existing:
            con.execute(f"ALTER TABLE bw_final DROP COLUMN {c}")
    con.execute("""
        CREATE OR REPLACE TABLE bw_final_with_extras AS
        SELECT b.*, e.* EXCLUDE (symbol, dt)
        FROM bw_final b LEFT JOIN bw_extras e ON e.symbol=b.symbol AND e.dt=b.dt
    """)
    con.execute("DROP TABLE bw_final")
    con.execute("ALTER TABLE bw_final_with_extras RENAME TO bw_final")
    if write_parquet:
        con.execute(f"""
            COPY (SELECT * FROM bw_final ORDER BY symbol, dt)
            TO '{DATA / 'daily_bw.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
        """)
    if log:
        cols = [r[0] for r in con.execute("DESCRIBE bw_final").fetchall()]
        log("bw_final 已含派生字段，列：" + ",".join(cols))


def backfill(log=print) -> None:
    """对现有 build.duckdb 回填 17 列并重写 daily_bw.parquet（不重读 quantdb）。"""
    con = duckdb.connect(str(DATA / "build.duckdb"))
    con.execute("SET threads=10")
    con.execute("SET memory_limit='14GB'")
    con.execute("SET preserve_insertion_order=false")
    build_extras_table(con, log=log)
    merge_into_bw_final(con, log=log)
    con.close()


if __name__ == "__main__":
    backfill()
