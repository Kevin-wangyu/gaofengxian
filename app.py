# -*- coding: utf-8 -*-
"""投研可视化系统 — FastAPI 后端。

启动： conda activate stock && python app.py  ->  http://127.0.0.1:8765

所有查询走 DuckDB 直接读 Parquet 后端数据库；前复权/后复权按请求切换。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from collections import OrderedDict
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import eltdx_source as ES

PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
WEB = PROJ / "web"
MA_LIST = (5, 10, 20, 30, 60, 120, 250)

# 共性基因副图：20 条并列条件全部满足=1，任一不满足（含字段缺失）=0。
# 口径统一取 daily_bw_view（后复权 close/ma* + 物化派生字段），与复权/周期切换无关。
# 每项格式：(中文口径, 左值字段, 运算符, 右值或右值字段)
# COMMON_GENE_CONDITIONS = (
#     ("C>MA10", "close", ">", "ma10"),
#     ("C>MA20", "close", ">", "ma20"),
#     ("C>MA120", "close", ">", "ma120"),
#     ("C>MA250", "close", ">", "ma250"),
#     ("自由流通市值<300亿", "free_float_mv", "<", 300),
#     ("近1月涨停次数>=3次", "limup_m1", ">=", 3),
#     ("今日涨停", "is_limitup", "IS TRUE", 1),
# )
COMMON_GENE_CONDITIONS = (
    ("70%筹码集中度<18", "c70", "<", 18.0),
    ("90%筹码集中度<25", "c90", "<", 25.0),
    ("自由流通市值<150亿", "free_float_mv", "<", 150.0),
    ("获利盘比例>70%", "profit_pct", ">", 70.0),
    ("自由换手率分位数>88", "fhsl_pct", ">", 88.0),
    ("自由换手率>5", "fhsl", ">", 5.0),

    ("C>MA5", "close", ">", "ma5"),
    ("C>MA10", "close", ">", "ma10"),
    ("C>MA20", "close", ">", "ma20"),
    ("C>MA30", "close", ">", "ma30"),
    ("C>MA60", "close", ">", "ma60"),
    ("C>MA120", "close", ">", "ma120"),

    ("MA5>MA10", "ma5", ">", "ma10"),
    ("MA5>MA20", "ma5", ">", "ma20"),
    ("MA5>MA30", "ma5", ">", "ma30"),
    ("MA5>MA60", "ma5", ">", "ma60"),
    ("MA10>MA20", "ma10", ">", "ma20"),

    ("近2年涨停次数>=3", "limup_y2", ">=", 3.0),
    ("近6月涨停次数>1", "limup_m6", ">", 1.0),
    ("lhb_y2>0", "lhb_y2", ">", 0.0),
)
# 第86轮共性基因副图 3 行标志；第88轮：第1行涨停日紫圆，第2行红后延续(绿/黄，C<MA5 黄)至灰/空白。
# 第2行按「离场(灰) > 满足条件A(红) > 延续(绿)」优先级取最高一档。
COMMON_CONTINUE_CONDITIONS = (
    ("C>MA10", "close", ">", "ma10"),
    ("C>MA20", "close", ">", "ma20"),
    ("C>MA30", "close", ">", "ma30"),
    ("C>MA60", "close", ">", "ma60"),
    ("MA5>MA20", "ma5", ">", "ma20"),
    ("MA10>MA20", "ma10", ">", "ma20"),
    ("换手率分位>85%", "fhsl_pct", ">", 85.0),
    ("自由换手率>5%", "fhsl", ">", 5.0),
    ("获利盘>30%", "profit_pct", ">", 30.0),
    ("自由流通市值<300亿", "free_float_mv", "<", 300.0),
)
COMMON_EXIT_CONDITIONS = (
    ("C<MA20", "close", "<", "ma20"),
    ("C<MA30", "close", "<", "ma30"),
    ("获利盘<30%", "profit_pct", "<", 30.0),
    ("MA5<MA20", "ma5", "<", "ma20"),
    ("MA10<MA20", "ma10", "<", "ma20"),
)
COMMON_RISE_CHIP_CONDITIONS = (
    ("筹码发散c90>12%", "c90", ">", 12.0),
    ("筹码发散c70>8%", "c70", ">", 8.0),
)
COMMON_CYCLE_DAYS = 7


def _num(row: dict, key: str) -> float | None:
    v = row.get(key)
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def common_gene_value(bw_row: dict, ind_row: dict, limitup_dates: set | frozenset = ()) -> int:
    """按 20 条共性基因条件逐条判定：全满足=1，否则=0。"""
    merged = dict(bw_row)
    merged.update(ind_row)
    merged["is_limitup"] = 1 if merged.get("dt") in limitup_dates else 0
    for _, lkey, op, rhs in COMMON_GENE_CONDITIONS:
        a, b = _num(merged, lkey), _num(merged, rhs) if isinstance(rhs, str) else rhs
        if a is None or b is None:
            return 0
        if op == "<" and not a < b:
            return 0
        if op == ">" and not a > b:
            return 0
        if op == ">=" and not a >= b:
            return 0
        if op == "IS TRUE" and not (a == 1 and b == 1):
            return 0
    return 1


def _conds_all(merged: dict, conds) -> bool:
    for _, lkey, op, rhs in conds:
        a, b = _num(merged, lkey), _num(merged, rhs) if isinstance(rhs, str) else rhs
        if a is None or b is None:
            return False
        if op == "<" and not a < b:
            return False
        if op == ">" and not a > b:
            return False
        if op == ">=" and not a >= b:
            return False
    return True


def _conds_any(merged: dict, conds) -> bool:
    for _, lkey, op, rhs in conds:
        a, b = _num(merged, lkey), _num(merged, rhs) if isinstance(rhs, str) else rhs
        if a is not None and b is not None:
            if (op == "<" and a < b) or (op == ">" and a > b) or (op == ">=" and a >= b):
                return True
    return False


def common_row_flags(bw_row: dict, ind_row: dict, limitup_dates: set | frozenset,
                     lhb_dates: set | frozenset, cycle_left: int,
                     after_red: bool = False) -> tuple[int, int, int, bool]:
    """第86轮共性基因副图 3 行标志（第88轮扩充）：(周期0/1/2, 状态0/1/2/3, 上升0/1, next_after_red)。

    周期：0=空白，1=7日涨停持仓期(红)，2=当日涨停(紫)。
    状态：0=空白，1=延续(绿)，2=满足条件A(红)，3=离场(灰)，4=延续且C<MA5(黄)；重叠优先级 灰>红>绿/黄。
    第88轮：绿色/黄色只能在红色之后出现并持续，直至灰色或空白中断（after_red 逐日递推）；
    延续条件满足且 C<MA5 时由绿改黄（黄同样延续红后链条）。
    """
    merged = dict(bw_row)
    merged.update(ind_row)
    dt = merged.get("dt")
    r1 = (2 if dt in limitup_dates else 1) if cycle_left > 0 else 0
    if _conds_any(merged, COMMON_EXIT_CONDITIONS):
        r2, next_after_red = 3, False
    elif common_gene_value(bw_row, ind_row, limitup_dates):
        r2, next_after_red = 2, True
    elif after_red and _conds_all(merged, COMMON_CONTINUE_CONDITIONS):
        c, ma5 = _num(merged, "close"), _num(merged, "ma5")
        r2, next_after_red = (4 if (c is not None and ma5 is not None and c < ma5) else 1), True
    else:
        r2, next_after_red = 0, False
    r3 = 1 if ((dt in lhb_dates or dt in limitup_dates) and _conds_any(merged, COMMON_RISE_CHIP_CONDITIONS)) else 0
    return r1, r2, r3, next_after_red


def classify_limitup_board(op, hi, lo, cl, pc):
    """第81轮涨停板细分（共同前提：收盘价等于涨停价，且 is_limitup 已确认）。

    后复权 OHLC 与不复权同除同一复权因子，故用同尺度比例/价格差判定：
      limit_up = close（涨停价）、limit_down = prev_c * 0.9 / 1.1（跌停价）、eps = 0.0005 * prev_c。
    返回 一字板 / T字板 / 地天板 / 长下影板·锤头板 / 长下影板 / 大阳板 / 普通实体板 / None。
    """
    if None in (op, hi, lo, cl, pc) or pc <= 0:
        return None
    if cl < pc * 1.095:
        return None  # 收盘价未达涨停价（1.098 容差边界/ST 5% 板/除权）
    eps = 0.0005 * pc
    limit_down = pc * 0.9 / 1.1
    flat_open = abs(op - cl) <= eps
    flat_high = abs(hi - cl) <= eps
    flat_low = abs(lo - cl) <= eps
    if flat_open and flat_high and flat_low:
        return "一字板"
    if flat_open and flat_high and lo < cl - eps:
        return "T字板"
    if op >= cl - eps:
        return None
    if lo <= limit_down * 1.01:
        return "地天板"
    body, shadow = cl - op, op - lo
    if body > 0 and shadow >= 2 * body:
        return ("长下影板·锤头板" if shadow >= 3 * body and body / pc * 100 < 3 else "长下影板")
    if shadow < 2 * body:
        return "大阳板" if (cl / op - 1) * 100 >= 5 else "普通实体板"
    return None


def _r12_score_at(closes: list, i: int, r: dict, lb: int) -> tuple[float, bool] | None:
    """第81轮 R12 score 单一公式核心（供逐日全历史与单日窗口共用，口径完全一致）。

    仅一字板/T字板计算 score（第81轮新分类，其他涨停类别一概不计算）；
    score = 20日涨幅×100 + (close/MA5−1)×100 + 10×连板数。
    返回 (score, low_heat)；low_heat = 20日涨幅<40% 且 close/MA5−1<8%，用于序号优先级分组。
    """
    c0 = closes[i]
    prev_c = closes[i - 1] if i > 0 else None
    if i < 20 or c0 is None or c0 <= 0 or prev_c is None or prev_c <= 0:
        return None
    win = closes[i - 4:i + 1]
    if any(x is None or x <= 0 for x in win):
        return None
    c20 = closes[i - 20]
    if c20 is None or c20 <= 0:
        return None
    op, hi, lo = _num(r, "open"), _num(r, "high"), _num(r, "low")
    if classify_limitup_board(op, hi, lo, c0, prev_c) not in ("一字板", "T字板"):
        return None
    ma5 = sum(win) / 5.0
    twenty_pct = (c0 / c20 - 1) * 100
    ma5_pct = (c0 / ma5 - 1) * 100
    score = twenty_pct + ma5_pct + 10 * lb
    if score != score or abs(score) == float("inf"):
        return None
    return score, (twenty_pct < 40.0 and ma5_pct < 8.0)


def symbol_score_by_dt(bw: list[dict], common_by_dt: dict) -> dict:
    """第81轮：逐日计算 R12 score（仅新分类的一字板/T字板有值，其余一概不计算）。

    score = 20日涨幅×100 + (close/MA5−1)×100 + 10×连板数；连板数用后复权 close >= 上日 close×1.095 连续计数。
    第79轮起不再以 7 条共性基因为前提，与股票池序号/排序口径统一；仅供展示、排序与前三标记，不改既有筛选口径。
    """
    closes = [_num(r, "close") for r in bw]
    lb = 0
    out = {}
    for i, r in enumerate(bw):
        ds = r["dt"]
        c0 = closes[i]
        prev_c = closes[i - 1] if i > 0 else None
        # 连板数：与回测一致 c >= p*1.095 逐日递推，不连续即归零
        if prev_c is not None and prev_c > 0 and c0 is not None and c0 >= prev_c * 1.095:
            lb += 1
        else:
            lb = 0
        res = _r12_score_at(closes, i, r, lb)
        if res is not None:
            out[ds] = res[0]
    return out


# 第79轮：按日期缓存全市场 R12 score 候选排名（低热优先组在前，组内按 score 升序）
_SCORE_RANK_CACHE: dict = {}
_SCORE_RANK_MAX = 64


def r12_score_rank(eff_dt: str) -> list[dict]:
    """返回指定交易日全部一字/T字板 score 候选，含 score_rank（1..N）与 score_priority。

    第81轮：仅一字板/T字板计算 score，优先低热组（20日涨幅<40% 且 close/MA5−1<8%）按 score 升序给序号；
    不足 3 个时，其余一字/T字板按 score 升序继续给序号。不使用 7 条共性基因过滤。
    """
    c = con()
    key = (id(c), eff_dt)
    cached = _SCORE_RANK_CACHE.get(key)
    if cached is not None:
        return cached
    cand = rows(
        """SELECT b.symbol FROM daily_bw_view b
           JOIN limitup_view l ON l.symbol = b.symbol AND l.dt = b.dt AND l.is_limitup IS TRUE
           WHERE b.dt = CAST(? AS DATE)""",
        [eff_dt],
    )
    syms = [r["symbol"] for r in cand]
    scored = []
    if syms:
        ph = ",".join("?" for _ in syms)
        low_dt = (date.fromisoformat(eff_dt) - timedelta(days=150)).isoformat()
        win_rows = rows(
            f"""WITH w AS (
                  SELECT symbol, strftime(dt, '%Y-%m-%d') AS dt, open, high, low, close,
                         row_number() OVER (PARTITION BY symbol ORDER BY dt DESC) AS rn
                  FROM daily_bw_view
                  WHERE symbol IN ({ph}) AND dt >= CAST(? AS DATE) AND dt <= CAST(? AS DATE)
                )
                SELECT symbol, dt, open, high, low, close FROM w WHERE rn <= 90 ORDER BY symbol, dt""",
            syms + [low_dt, eff_dt],
        )
        by_sym: dict[str, list[dict]] = {}
        for r in win_rows:
            by_sym.setdefault(r["symbol"], []).append(r)
        for sym, bw in by_sym.items():
            idx = next((i for i, r in enumerate(bw) if r["dt"] == eff_dt), -1)
            if idx < 20:
                continue
            closes = [_num(r, "close") for r in bw]
            lb = 0
            for k in range(idx, 0, -1):
                pk, ck = closes[k - 1], closes[k]
                if pk is not None and pk > 0 and ck is not None and ck >= pk * 1.095:
                    lb += 1
                else:
                    break
            res = _r12_score_at(closes, idx, bw[idx], lb)
            if res is not None:
                sc, low_heat = res
                scored.append((0 if low_heat else 1, sc, sym))
    scored.sort(key=lambda x: (x[0], x[1], x[2]))
    out = [{"symbol": sym, "score": round(sc, 2), "score_rank": i, "score_priority": tier == 0}
           for i, (tier, sc, sym) in enumerate(scored, 1)]
    if len(_SCORE_RANK_CACHE) >= _SCORE_RANK_MAX:
        _SCORE_RANK_CACHE.clear()
    _SCORE_RANK_CACHE[key] = out
    return out


app = FastAPI(title="投研可视化系统", docs_url=None)
app.mount("/vendor", StaticFiles(directory=str(WEB / "vendor")), name="vendor")


@app.get("/theme.css")
def theme_css():
    return FileResponse(str(WEB / "theme.css"), media_type="text/css")


@app.get("/theme.js")
def theme_js():
    return FileResponse(str(WEB / "theme.js"), media_type="application/javascript")


@app.get("/settings.css")
def settings_css():
    return FileResponse(str(WEB / "settings.css"), media_type="text/css")


@app.get("/settings.js")
def settings_js():
    return FileResponse(str(WEB / "settings.js"), media_type="application/javascript")


@app.middleware("http")
async def no_cache_frontend(request, call_next):
    # 前端迭代期禁止浏览器缓存 HTML/JS，避免旧 settings.js 与新页面混用导致「已保存条件：undefined」。
    response = await call_next(request)
    ct = response.headers.get("content-type", "")
    if ct.startswith("text/html") or ct.startswith("application/javascript"):
        response.headers["Cache-Control"] = "no-store"
    return response

_con: duckdb.DuckDBPyConnection | None = None
# FastAPI 同步端点跑在线程池，多个请求会并发访问同一 DuckDB 连接。
# DuckDB 单连接不是线程安全的：并发 execute/fetch 会互相踩，曾导致 /api/stock 返回缺 bars 的错结果。
# 用可重入锁把「execute → fetch」整体串行化（con() 初始化也在此锁内）。
DB_LOCK = threading.RLock()


def con() -> duckdb.DuckDBPyConnection:
    """内存 DuckDB + Parquet VIEW：不锁定 build.duckdb，构建脚本可随时重跑。"""
    global _con
    with DB_LOCK:
        if _con is None:
            _con = duckdb.connect(":memory:")
            _con.execute("SET threads=4")
            _con.execute("SET memory_limit='4GB'")
            p = str(DATA).replace("'", "''")
            # 多源统一适配：quantdb 基线只读优先，eltdx 增量仅补基线最大日期之后的缺失 (symbol, dt)
            for name, src in [
                ("daily_bw_view", ES.parquet_list("daily_bw.parquet", "daily_bw.parquet")),
                ("daily_fw_view", ES.parquet_list("daily_fw.parquet", "daily_fw.parquet")),
                ("stocks_view", ES.parquet_list("stocks.parquet")),
                ("daily_counts_view", ES.parquet_list("daily_counts.parquet", "daily_counts.parquet")),
                ("day_hits_view", ES.parquet_list("day_hits.parquet", "day_hits.parquet")),
                # 第82轮涨停口径：c >= round(prev_c*1.098,2)-0.01 且 收盘价=最高价（封板）。
                # limitup_days.parquet 保留原始 1.098 布尔标记，VIEW 层再与后复权同尺度 close=high 求交；
                # 复权因子为正的等比缩放，故 ua 的 c=high 等价于 bw 的 close=high，数据更新后最新日期自动生效。
                ("shape_feats_view", ES.parquet_list("shape_feats.parquet")),
                ("shape_pairs_view", ES.parquet_list("shape_pairs.parquet")),
            ]:
                _con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet({src})")
            # 第82轮涨停口径：c >= round(prev_c*1.098,2)-0.01 且 收盘价=最高价（封板）。
            # limitup_days.parquet 保留原始 1.098 标记，VIEW 层再按后复权同尺度 close=high 求交；
            # 复权因子为正的等比缩放，故 ua 的 c=high 等价于 bw 的 close=high，数据更新后最新日期自动生效。
            _con.execute(f"""CREATE VIEW limitup_view AS
                SELECT l.symbol, l.dt, TRUE AS is_limitup
                FROM read_parquet({ES.parquet_list('limitup_days.parquet', 'limitup_days.parquet')}) l
                JOIN daily_bw_view b ON b.symbol = l.symbol AND b.dt = l.dt
                WHERE l.is_limitup IS TRUE AND b.close >= b.high * (1 - 1e-7)""")
            # 龙虎榜：文件可能尚不存在（未构建），存在时才建 VIEW，避免拖垮其它接口。
            lhb = DATA / "lhb.parquet"
            if lhb.exists():
                _con.execute(f"CREATE VIEW lhb_view AS SELECT * FROM read_parquet('{str(lhb).replace(chr(39), chr(39)*2)}')")
            # 总龙头（mainline）：同样惰性建 VIEW，仅供标注/展示，不参与选股口径。
            ml = DATA / "mainline.parquet"
            if ml.exists():
                _con.execute(f"CREATE VIEW mainline_view AS SELECT * FROM read_parquet('{str(ml).replace(chr(39), chr(39)*2)}')")
        return _con


def scalar(sql: str, params: list | None = None):
    with DB_LOCK:
        row = con().execute(sql, params or []).fetchone()
    return row[0] if row else None


def rows(sql: str, params: list | None = None) -> list[dict]:
    with DB_LOCK:
        cur = con().execute(sql, params or [])
        cols = [d[0] for d in cur.description]
        data = cur.fetchall()
    return [dict(zip(cols, r)) for r in data]


# 周/月副图换手率与分位数的全市场横截面聚合缓存。结构：{'con': 当前连接对象, 'week': {...}, 'month': {...}}
# 以连接对象身份判定失效：数据重建会把 _con 置 None 并重连，旧缓存随之丢弃，无需改动三处重建点。
_SEC_RANK_CACHE: dict = {}


def _period_sec_ranks(period: str) -> dict[tuple[str, str], tuple]:
    """返回 {(group_key, symbol): (日换手率之和, 横截面排名, 有效样本数)}。

    group_key: week=该周周一 ISO 日期，month=YYYY-MM（与 api_stock 的 agg() 一致）。
    口径：对 daily_bw_view 全部股票按自然周/月分组，组内 SUM(fhsl)，再按该聚合值在组内
    降序 rank() 排名（最高换手率名次数值最小），rank_total=组内有效样本数。
    fhsl 恒取 daily_bw_view（daily_fw 无 fhsl 列），故前/后复权下副图数值一致。
    """
    c = con()
    cache = _SEC_RANK_CACHE
    if cache.get('con') is not c:
        cache.clear()
        cache['con'] = c
    if period in cache:
        return cache[period]
    grp = "strftime(date_trunc('week', dt), '%Y-%m-%d')" if period == 'week' else "strftime(dt, '%Y-%m')"
    with DB_LOCK:
        cur = c.execute(f"""WITH d AS (
              SELECT {grp} AS grp, symbol, fhsl FROM daily_bw_view WHERE fhsl IS NOT NULL
            ), agg AS (
              SELECT grp, symbol, SUM(fhsl) AS sf FROM d GROUP BY grp, symbol
            ), rk AS (
              SELECT grp, symbol, sf,
                     rank() OVER (PARTITION BY grp ORDER BY sf DESC) AS rn,
                     count(*) OVER (PARTITION BY grp) AS rt
              FROM agg
            )
            SELECT grp, symbol, sf, rn, rt FROM rk""")
        mp = {(r[0], r[1]): (r[2], r[3], r[4]) for r in cur.fetchall()}
    cache[period] = mp
    return mp


def check_ready():
    if not (DATA / "daily_bw.parquet").exists():
        raise HTTPException(503, "数据尚未生成，请先运行 build_data.py")


# ---------------- 数据源路径配置（三个更新项可切换，持久化到 data/source_paths.json） ----------------
# 现有配置里原本没有路径项，这里接入可枚举路径列表：current 为当前使用路径，options 为可切换候选。
SOURCE_CFG_FILE = DATA / "source_paths.json"
_DEFAULT_SOURCES = {
    "quantdb": {
        "current": r"D:\Users\KFish\Documents\Data\quantdb",
        "options": [
            r"D:\Users\KFish\Documents\Data\quantdb",
            str(PROJ.parent / "quantdb"),
            str(DATA / "quantdb"),
        ],
    },
    "lhb": {
        "current": str(PROJ.parent / "lhb-scraper" / "lhb_data"),
        "options": [
            str(PROJ.parent / "lhb-scraper" / "lhb_data"),
            str(DATA / "lhb_data"),
            str(PROJ.parent / "lhb_data"),
        ],
    },
    "mainline": {
        "current": str(PROJ.parent / "mainline-scraper" / "mainline_data"),
        "options": [
            str(PROJ.parent / "mainline-scraper" / "mainline_data"),
            str(DATA / "mainline_data"),
            str(PROJ.parent / "mainline_data"),
        ],
    },
    "eltdx": {
        "current": str(DATA / "eltdx"),
        "options": [str(DATA / "eltdx")],
    },
}


def load_sources() -> dict:
    """读取数据源配置；缺省项用内置枚举补齐，兼容旧配置。"""
    cfg = json.loads(json.dumps(_DEFAULT_SOURCES))
    try:
        saved = json.loads(SOURCE_CFG_FILE.read_text(encoding="utf-8"))
        for key in cfg:
            if key not in saved or not isinstance(saved[key], dict):
                continue
            cur = saved[key].get("current")
            if isinstance(cur, str) and cur.strip():
                cfg[key]["current"] = cur.strip()
            opts = saved[key].get("options")
            if isinstance(opts, list) and opts:
                cfg[key]["options"] = [str(o) for o in opts]
    except Exception:
        pass
    return cfg


def save_sources(cfg: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    SOURCE_CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def source_path(key: str) -> Path:
    """某项数据源的当前路径（路径切换后所有更新/指纹判断都走这里）。"""
    cur = load_sources().get(key, {}).get("current")
    return Path(cur or _DEFAULT_SOURCES[key]["current"])


BUILD_LOCK = threading.Lock()
BUILD_STATE: dict = {"running": False, "last_ok": None, "last_error": None, "log": [], "started_at": None, "finished_at": None}

# ---------------- quantdb 增量指纹 ----------------
# build_data.py 会把全部分区读进来重建 Parquet（CREATE OR REPLACE + COPY 覆盖），
# 本身是"全量重写"；这里在触发端加目录指纹短路：源分区无新/变文件时跳过重建，
# 效果与 lhb/mainline 的"有增量才更新"一致，避免每次空跑全量。
QUANTDB_STATE_FILE = DATA / "quantdb_state.json"


# 目录指纹短 TTL 缓存：设置页轮询/刷新状态时避免每次遍历数千个源分区文件。
# 触发实际重建时传 force=True 取实时指纹；数据重建后主动失效，保证增量判定不滞后。
_SCAN_CACHE: dict = {}
_SCAN_TTL = 3.0


def _cached_scan(key: str, fn, force: bool = False) -> dict:
    now = time.monotonic()
    hit = _SCAN_CACHE.get(key)
    if not force and hit and now - hit[0] < _SCAN_TTL:
        return hit[1]
    val = fn()
    _SCAN_CACHE[key] = (now, val)
    return val


def quantdb_scan(force: bool = False) -> dict:
    """扫描 quantdb 参与构建的分区/基础文件，返回 (文件数, 最大mtime, 总字节)。"""
    root = source_path("quantdb")
    key = ("quantdb", str(root))
    if not force:
        hit = _SCAN_CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _SCAN_TTL:
            return hit[1]
    patterns = [
        "1_kline_data/daily_backward/dt=*/data.parquet",
        "1_kline_data/daily_forward/dt=*/data.parquet",
        "1_kline_data/daily_unadjusted/dt=*/data.parquet",
        "2_base_sector/trading_calendar/trading_days.parquet",
        "2_base_sector/instrument_detail/instrument_list.parquet",
        "3_financial_data/capital/*.parquet",
    ]
    files, max_mt, total = 0, 0.0, 0
    for pat in patterns:
        for fp in root.glob(pat):
            try:
                st = fp.stat()
                files += 1
                max_mt = max(max_mt, st.st_mtime)
                total += st.st_size
            except OSError:
                pass
    out = {"files": files, "max_mtime": max_mt, "bytes": total, "path": str(root)}
    _SCAN_CACHE[key] = (time.monotonic(), out)
    return out


def quantdb_load_state() -> dict:
    try:
        return json.loads(QUANTDB_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _src_latest_trade_day() -> str:
    """源 daily_backward 分区的最新交易日（YYYY-MM-DD），空则 ''。"""
    root = source_path("quantdb")
    dirs = sorted((root / "1_kline_data" / "daily_backward").glob("dt=*"))
    days = []
    for d in dirs:
        m = re.fullmatch(r"dt=(\d{4})(\d{2})(\d{2})", d.name)
        if m:
            days.append("-".join(m.groups()))
    return max(days) if days else ""


_LATEST_DAY_CACHE: dict = {}


def _parquet_latest_trade_day() -> str:
    """产物 daily_bw.parquet 的最新交易日（YYYY-MM-DD），空则 ''。按连接身份缓存。"""
    pq = DATA / "daily_bw.parquet"
    if not pq.exists():
        return ""
    try:
        with DB_LOCK:
            c = con()
            if _LATEST_DAY_CACHE.get("con") is c and "day" in _LATEST_DAY_CACHE:
                return _LATEST_DAY_CACHE["day"]
            r = c.execute("SELECT max(CAST(dt AS VARCHAR)) FROM read_parquet(?)", [str(pq)]).fetchone()
            v = str(r[0]) if r and r[0] else ""
            v = v[:10]  # 兼容 DATE / TIMESTAMP / VARCHAR，统一取 YYYY-MM-DD
            _LATEST_DAY_CACHE.clear()
            _LATEST_DAY_CACHE.update({"con": c, "day": v})
            return v
    except Exception:
        return ""


def quantdb_has_increment(force: bool = False) -> bool:
    """quantdb 是否有尚未构建进 Parquet 的源变更（含路径切换 / 交易日落后）。

    判据优先级（实证优先，不盲信 state 指纹）：
    1. 产物不存在 → 有源即需构建；
    2. 源最新交易日 > 产物最新交易日 → 有增量（覆盖 state 指纹被错误认领的情形）；
    3. 路径切换 / state 文件指纹变化 → 有增量（兜底捕获非日期类变更）。
    """
    cur = quantdb_scan(force=force)
    prev = quantdb_load_state()
    if not (DATA / "daily_bw.parquet").exists():
        return cur["files"] > 0
    src_day = _src_latest_trade_day()
    out_day = _parquet_latest_trade_day()
    if src_day and out_day and src_day > out_day:
        return True
    if not prev:
        return True
    if prev.get("path") and cur.get("path") and prev["path"] != cur["path"]:
        return True
    return (cur["files"] != prev.get("files") or
            cur["bytes"] != prev.get("bytes") or
            abs(cur["max_mtime"] - prev.get("max_mtime", 0)) > 1e-6)


# 龙虎榜：增量更新只检查 lhb_data 目录是否有新/变文件，不调用过时爬虫。
LHB_SRC = PROJ.parent / "lhb-scraper" / "lhb_data"
LHB_PARQUET = DATA / "lhb.parquet"
LHB_STATE_FILE = DATA / "lhb_state.json"
LHB_LOCK = threading.Lock()
LHB_STATE: dict = {"running": False, "last_ok": None, "last_error": None, "log": [], "finished_at": None}


def lhb_scan(force: bool = False) -> dict:
    """扫描龙虎榜源目录，返回增量指纹：按日 JSON 数量 + 最大 mtime + 总字节。"""
    src = source_path("lhb")
    key = ("lhb", str(src))
    if not force:
        hit = _SCAN_CACHE.get(key)
        if hit and time.monotonic() - hit[0] < _SCAN_TTL:
            return hit[1]
    if not src.exists():
        out = {"files": 0, "max_mtime": 0.0, "bytes": 0, "path": str(src)}
        _SCAN_CACHE[key] = (time.monotonic(), out)
        return out
    files = list(src.glob("????-??-??.json"))
    max_mt = 0.0
    total = 0
    for fp in files:
        try:
            st = fp.stat()
            max_mt = max(max_mt, st.st_mtime)
            total += st.st_size
        except OSError:
            pass
    out = {"files": len(files), "max_mtime": max_mt, "bytes": total, "path": str(src)}
    _SCAN_CACHE[key] = (time.monotonic(), out)
    return out


def lhb_load_state() -> dict:
    try:
        return json.loads(LHB_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def lhb_has_increment() -> bool:
    """是否存在尚未构建进 parquet 的增量文件。"""
    cur = lhb_scan()
    prev = lhb_load_state()
    if not LHB_PARQUET.exists():
        return cur["files"] > 0
    # 路径切换视为一次新源，强制重建（state 里记录上次构建所用路径）。
    if prev.get("path") and cur.get("path") and prev["path"] != cur["path"]:
        return True
    return (cur["files"] != prev.get("files") or
            cur["bytes"] != prev.get("bytes") or
            abs(cur["max_mtime"] - prev.get("max_mtime", 0)) > 1e-6)


_LHB_META_CACHE: dict = {}


def lhb_meta() -> dict:
    prev = lhb_load_state()
    cur = lhb_scan()
    built = LHB_PARQUET.exists()
    info = {"built": built, "source_files": cur["files"], "last_build": prev.get("built_at"),
            "has_increment": lhb_has_increment()}
    if built:
        try:
            with DB_LOCK:
                c = con()
                # 统计值只随 parquet 重建变化（重建会更换 _con），按连接身份缓存
                stats = _LHB_META_CACHE.get("stats")
                if _LHB_META_CACHE.get("con") is not c or stats is None:
                    stats = {
                        "rows": c.execute("SELECT count(*) FROM lhb_view").fetchone()[0],
                        "days": c.execute("SELECT count(DISTINCT day) FROM lhb_view").fetchone()[0],
                    }
                    rng = c.execute("SELECT min(day), max(day) FROM lhb_view").fetchone()
                    stats["date_min"] = str(rng[0]) if rng[0] else None
                    stats["date_max"] = str(rng[1]) if rng[1] else None
                    _LHB_META_CACHE.clear()
                    _LHB_META_CACHE.update({"con": c, "stats": stats})
                info.update(stats)
        except Exception:
            pass
    return info


def python_exe() -> str:
    env_py = os.environ.get("STOCK_PYTHON")
    if env_py and Path(env_py).exists():
        return env_py
    candidates = [
        r"D:\Softwares\miniconda3\envs\stock\python.exe",
        r"C:\Users\KFish\miniconda3\envs\stock\python.exe",
        sys.executable,
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return sys.executable


@app.get("/", response_class=HTMLResponse)
def index():
    """新首页：简洁搜索 + 功能盒 + 左下设置。"""
    return FileResponse(str(WEB / "home.html"))


@app.get("/analysis", response_class=HTMLResponse)
def analysis():
    """原高收益分析首页（五段折线图）：从新首页功能盒进入。"""
    return FileResponse(str(WEB / "index.html"))


@app.get("/detail", response_class=HTMLResponse)
def detail():
    return FileResponse(str(WEB / "detail.html"))


@app.get("/simulator", response_class=HTMLResponse)
def simulator():
    """模拟交易训练：开始页 + 看板（iframe 复用 detail.html）+ 悬浮交易 + 后台看板。"""
    return FileResponse(str(WEB / "simulator.html"))


@app.get("/showcase", response_class=HTMLResponse)
def showcase():
    """A股主板展台：detail 版面 + 只读股票池系统（不含模拟交易账户 UI）。"""
    return FileResponse(str(WEB / "showcase.html"))


# ---------- 模拟交易接口 ----------
import sim_trade  # noqa: E402  （放在路由之后，避免影响既有导入顺序）
import filter_engine  # noqa: E402  条件选股：只读白名单查询 + AI 计划编译


def _sim_error(e: Exception):
    if isinstance(e, (ValueError, KeyError)):
        raise HTTPException(400 if isinstance(e, ValueError) else 404, str(e))
    if isinstance(e, RuntimeError):
        raise HTTPException(409, str(e))
    raise e


@app.get("/api/sim/profiles")
def api_sim_profiles():
    return sim_trade.list_profiles()


@app.post("/api/sim/profile")
def api_sim_create(payload: dict):
    try:
        return sim_trade.create_profile(
            payload.get("name"), payload.get("initial_cash"),
            payload.get("stamp_rate", 0), payload.get("start_date"),
        )
    except Exception as e:
        _sim_error(e)


@app.delete("/api/sim/profile/{pid}")
def api_sim_delete(pid: str):
    sim_trade.delete_profile(pid)
    return {"ok": True}


@app.get("/api/sim/profile/{pid}")
def api_sim_get(pid: str, dt: str | None = None):
    try:
        return sim_trade.profile_snapshot(pid, dt)
    except Exception as e:
        _sim_error(e)


@app.post("/api/sim/order")
def api_sim_order(payload: dict):
    try:
        return sim_trade.place_order(
            payload.get("profile_id"), payload.get("date"), payload.get("side"),
            payload.get("symbol"), payload.get("name"),
            payload.get("quantity"), payload.get("price"),
        )
    except Exception as e:
        _sim_error(e)


@app.get("/api/sim/price")
def api_sim_price(symbol: str = Query(...), dt: str = Query(...)):
    """交易/展示统一的前复权当日收盘价与最低/最高价；与 K 线显示模式无关。"""
    try:
        close, low, high = sim_trade.day_prices(symbol, dt)
        return {"symbol": symbol, "dt": dt, "price": close, "low": low, "high": high}
    except Exception as e:
        _sim_error(e)


@app.get("/api/sim/next-date")
def api_sim_next_date(dt: str = Query(...)):
    return {"next": sim_trade.next_trade_date(dt)}


@app.post("/api/sim/advance")
def api_sim_advance(payload: dict):
    try:
        return sim_trade.advance_date(payload.get("profile_id"), payload.get("date"))
    except Exception as e:
        _sim_error(e)


@app.get("/api/sim/daily/{pid}")
def api_sim_daily(pid: str):
    try:
        return sim_trade.daily_series(pid)
    except Exception as e:
        _sim_error(e)


@app.get("/api/sim/pool")
def api_sim_pool(dt: str = Query(...), mode: str = Query("lhb"), profile_id: str | None = None):
    try:
        return sim_trade.filter_pool(dt, mode, profile_id)
    except Exception as e:
        _sim_error(e)


@app.get("/api/watchlist/pool")
def api_watchlist_pool(dt: str = Query(...), symbols: str = Query("")):
    """自选股池：纯只读查询，不写档案、不改 day_hits / sim_trade 口径。"""
    check_ready()
    codes = []
    for raw in symbols.split(","):
        code = raw.strip().upper()
        if re.fullmatch(r"\d{6}\.(SZ|SH|BJ)", code) and code not in codes:
            codes.append(code)
        if len(codes) >= 200:
            break
    if not codes:
        return []
    ph = ",".join("?" for _ in codes)
    return rows(
        f"SELECT s.symbol, s.name, b.fhsl FROM stocks_view s "
        f"LEFT JOIN daily_bw_view b ON b.symbol=s.symbol AND b.dt=CAST(? AS DATE) "
        f"WHERE s.symbol IN ({ph}) ORDER BY b.fhsl DESC NULLS LAST, s.symbol",
        [dt] + codes,
    )


@app.get("/api/ai/config")
def api_ai_config_get():
    """读取运行时 AI 配置状态；只返回公开字段，API 密钥绝不下发。"""
    return filter_engine.public_runtime_config()


@app.post("/api/ai/config")
def api_ai_config_set(payload: dict):
    """保存左下角设置里的 OpenAI 兼容配置到当前进程内存（不落文件、不写日志）。"""
    try:
        return filter_engine.set_runtime_ai_config(payload)
    except filter_engine.FilterBlocked as e:
        return JSONResponse({"ok": False, "code": e.code, "message": e.message}, status_code=422)


@app.post("/api/ai/models")
def api_ai_models(payload: dict):
    """实时拉取 OpenAI 兼容 /models；模型名只取自网关响应，不内置默认值。"""
    try:
        config = payload if any(k in payload for k in ("baseUrl", "apiKey")) else None
        return {"ok": True, "models": filter_engine.fetch_models(config)}
    except filter_engine.FilterBlocked as e:
        return JSONResponse({"ok": False, "code": e.code, "message": e.message,
                             "missing": e.missing}, status_code=503)


@app.post("/api/sim/filter/plan")
def api_sim_filter_plan(payload: dict):
    """自然语言 → 结构化筛选计划；AI 未配置时返回 503，不伪造默认条件。"""
    check_ready()
    query = str(payload.get("query") or "").strip()
    dt = str(payload.get("dt") or "")
    try:
        plan = filter_engine.ai_plan(query, dt, filter_engine.get_runtime_ai_config())
        return {"ok": True, "plan": plan,
                "formula": filter_engine.render_formula(plan, dt)}
    except filter_engine.FilterBlocked as e:
        return JSONResponse({"ok": False, "code": e.code, "message": e.message,
                             "missing": e.missing}, status_code=503)
    except filter_engine.FilterError as e:
        raise HTTPException(422, str(e))


@app.post("/api/sim/filter/formula")
def api_sim_filter_formula(payload: dict):
    """从已保存计划渲染具体只读数据库查询公式（不调用 AI，不替换近似字段）。"""
    check_ready()
    dt = str(payload.get("dt") or "")
    try:
        plan = filter_engine.validate_plan(payload.get("plan"), dt)
        return {"ok": True, "plan": plan, "formula": filter_engine.render_formula(plan, dt)}
    except filter_engine.FilterError as e:
        raise HTTPException(422, str(e))


@app.post("/api/sim/filter/formula/run")
def api_sim_filter_formula_run(payload: dict):
    """直接执行可编辑的只读查询公式（严格白名单反解析，不调用 AI 语义分析）。

    dryRun=true 时只解析/校验并返回规范化计划与公式，供「保存条件」持久化同步使用。
    """
    check_ready()
    formula = str(payload.get("formula") or "").strip()
    try:
        plan = filter_engine.parse_formula(formula)
        canonical = filter_engine.render_formula(plan, "")
        if payload.get("dryRun"):
            return {"ok": True, "plan": plan, "formula": canonical}
        sql, params = filter_engine.build_query(plan, "")
        data = rows(sql, params)
        return {"ok": True, "list": data, "count": len(data), "explain": plan["explain"],
                "plan": plan, "formula": canonical}
    except filter_engine.FilterError as e:
        raise HTTPException(422, str(e))


@app.post("/api/sim/filter/run")
def api_sim_filter_run(payload: dict):
    """执行结构化计划：服务端二次校验后由白名单重建参数化只读 SELECT。"""
    check_ready()
    dt = str(payload.get("dt") or "")
    try:
        plan = filter_engine.validate_plan(payload.get("plan"), dt)
        sql, params = filter_engine.build_query(payload.get("plan"), dt)
        data = rows(sql, params)
        return {"ok": True, "list": data, "count": len(data), "explain": plan["explain"],
                "formula": filter_engine.render_formula(plan, dt)}
    except filter_engine.FilterError as e:
        raise HTTPException(422, str(e))


# 搜索输入/股票名称的归一化：去掉全部空白与特殊符号，全角转半角、统一大写（A/a、Ａ→A 同价）。
_SEARCH_CLEAN_RE = re.compile(r"[^0-9A-Z\u4e00-\u9fff]")
_STOCK_CACHE: dict | None = None


def normalize_search(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    return _SEARCH_CLEAN_RE.sub("", text).upper()


def stock_catalog() -> list[dict]:
    """股票目录缓存：代码/名称归一化 + 最新交易日，供搜索与直接跳转使用。"""
    global _STOCK_CACHE
    with DB_LOCK:
        if _STOCK_CACHE is None:
            stocks = rows("SELECT symbol, name, list_date FROM stocks_view ORDER BY symbol")
            latest = {
                r["symbol"]: r["dt"]
                for r in rows("SELECT symbol, max(dt) AS dt FROM daily_bw_view GROUP BY symbol")
            }
            _STOCK_CACHE = [
                {
                    "symbol": s["symbol"],
                    "name": s["name"] or "",
                    "symbol6": (s["symbol"] or "").split(".")[0],
                    "code_key": normalize_search(s["symbol"]),
                    "name_key": normalize_search(s["name"] or ""),
                    "latest": latest.get(s["symbol"]),
                }
                for s in stocks
            ]
        return _STOCK_CACHE


_CATALOG_INDEX: dict = {}


def _catalog_index() -> dict:
    """为目录建立三个精确命中哈希表（字段已预处理归一化），避免每次搜索重算并线性扫描。"""
    cat = stock_catalog()
    idx = _CATALOG_INDEX
    if idx.get("cat") is not cat:
        idx.clear()
        idx["cat"] = cat
        idx["symbol6"] = {s["symbol6"]: s for s in cat}
        idx["code_key"] = {s["code_key"]: s for s in cat}
        exact_name = {}
        for s in cat:
            exact_name.setdefault(s["name_key"], s)
        idx["name_key"] = exact_name
    return idx


def find_stock(query: str) -> dict | None:
    key = normalize_search(query)
    if not key:
        return None
    idx = _catalog_index()
    # 精确命中优先：六位代码 > 完整代码 > 归一化后的名称。
    for field in ("symbol6", "code_key", "name_key"):
        hit = idx[field].get(key)
        if hit is not None:
            return hit
    # 输入更长时支持前缀：代码前缀（>=3）、名称前缀（>=2），命中即止。
    if len(key) >= 2:
        for field in ("code_key", "name_key"):
            for s in idx["cat"]:
                if s[field].startswith(key):
                    return s
    return None


@app.get("/api/stocks")
def api_stocks():
    check_ready()
    return [
        {"symbol": s["symbol"], "name": s["name"], "symbol6": s["symbol6"], "latest": s["latest"]}
        for s in stock_catalog()
    ]


@app.get("/api/stock-info")
def api_stock_info(symbol: str = Query(...)):
    check_ready()
    row = rows(
        "SELECT s.symbol, s.name, strftime(max(d.dt), '%Y-%m-%d') AS latest "
        "FROM stocks_view s LEFT JOIN daily_bw_view d ON d.symbol=s.symbol "
        "WHERE s.symbol=? GROUP BY s.symbol, s.name",
        [symbol],
    )
    if not row:
        raise HTTPException(404, "股票不存在")
    return row[0]


@app.get("/api/search")
def api_search(q: str = Query("", description="六位代码或股票名称")):
    check_ready()
    key = normalize_search(q)
    if not key:
        return {"query": q, "normalized": key, "exact": None, "matches": []}
    idx = _catalog_index()
    catalog = idx["cat"]
    exact = find_stock(q)
    code_hits = []
    for s in catalog:
        if s["code_key"].startswith(key):
            code_hits.append(s)
            if len(code_hits) >= 30:
                break
    name_hits = []
    for s in catalog:
        if key in s["name_key"]:
            name_hits.append(s)
            if len(name_hits) >= 30:
                break
    seen = set()
    matches = []
    for s in ([exact] if exact else []) + code_hits + name_hits:
        if not s or s["symbol"] in seen:
            continue
        seen.add(s["symbol"])
        matches.append({"symbol": s["symbol"], "name": s["name"], "symbol6": s["symbol6"], "latest": s["latest"]})
    return {"query": q, "normalized": key, "exact": (
        {"symbol": exact["symbol"], "name": exact["name"], "symbol6": exact["symbol6"], "latest": exact["latest"]}
        if exact else None), "matches": matches}


@app.get("/api/meta")
def api_meta():
    check_ready()
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    meta["ma_list"] = list(MA_LIST)
    meta["base_date_max"] = meta.get("date_max")
    meta["date_max"] = scalar("SELECT max(strftime(dt, '%Y-%m-%d')) FROM daily_bw_view") or meta.get("date_max")
    em = ES.eltdx_meta()
    meta["eltdx_last_date"] = em.get("last_date")
    meta["sources"] = ["quantdb"] + (["eltdx"] if em.get("last_date") else [])
    if (DATA / "shape_meta.json").exists():
        meta["shape"] = json.loads((DATA / "shape_meta.json").read_text(encoding="utf-8"))
    return meta


@app.get("/api/counts")
def api_counts():
    check_ready()
    return rows("SELECT strftime(dt, '%Y-%m-%d') AS dt, cnt FROM daily_counts_view ORDER BY dt")


@app.get("/api/trade_dates")
def api_trade_dates():
    """完整交易日历（到最新交易日），供上一日/下一日翻页；与命中统计口径 /api/counts 解耦。"""
    check_ready()
    return [r["dt"] for r in rows(
        "SELECT DISTINCT strftime(dt, '%Y-%m-%d') AS dt FROM daily_bw_view ORDER BY dt"
    )]


@app.get("/api/day_hits")
def api_day_hits(dt: str = Query(...)):
    check_ready()
    # 第六轮：按当日自由换手率(fhsl)降序；同值按 symbol 保证稳定
    return rows(
        "SELECT h.symbol, s.name, b.fhsl AS fhsl FROM day_hits_view h "
        "LEFT JOIN stocks_view s USING (symbol) "
        "LEFT JOIN daily_bw_view b ON b.symbol=h.symbol AND b.dt=CAST(h.dt AS DATE) "
        "WHERE h.dt = CAST(? AS DATE) ORDER BY b.fhsl DESC NULLS LAST, h.symbol",
        [dt],
    )


# 第64轮：股池 max20 档位与六项排序指标（按日期选择器当前显示日期计算；仅用于展示与排序，不改筛选口径）
_POOL_METRICS_CACHE: dict = {}
_POOL_METRICS_MAX = 128
_POOL_LEADS = ", ".join(f"lead(high,{k}) OVER (PARTITION BY symbol ORDER BY dt) h{k}" for k in range(1, 21))
_POOL_MAX20 = "GREATEST(" + ",".join(f"h{k}" for k in range(1, 21)) + ")"


@app.get("/api/pool/metrics")
def api_pool_metrics(dt: str = Query(""), symbols: str = Query("")):
    """按指定日期返回股池每只股票的 max20(%)、七项排序指标、涨停类别与连续涨停数。

    max20 = (max(high[t+1..t+20]) / close[t] - 1) * 100，与 daily_bw.parquet::max20_gt50
    同源同口径（后复权、窗口不含当日、需满 20 个未来交易日，否则 None）。
    其余指标取当日截面：前复权收盘价来自 daily_fw_view，fhsl / free_float_mv(亿元) /
    c70 / c90(%) 来自 daily_bw_view；第75轮新增 ret3 = (close[t] / close[t-3] - 1) * 100
    （后复权收盘价、最近 3 个已完成交易日前收为基准，不足 3 日则 None），与选股字段 ret3 同口径。
    涨停类别（第81轮细分）仅对当日 limitup_view.is_limitup IS TRUE 且收盘价等于涨停价的股票给出：
      一字板 = 开=高=低=收=涨停价（全天未打开）；
      T字板 = 开=高=收=涨停价、最低<涨停价（盘中打开后回封）；
      地天板 = 开<涨停价、最低<=跌停价上浮1%（约20%振幅）；
      长下影板 = 开<涨停价、最低>跌停价上浮1%、下影>=2×实体（锤头板为其子标签：下影>=3×实体且实体<前收3%）；
      大阳板 = 开<涨停价、最低>跌停价上浮1%、下影<2×实体、实体涨幅(close/open-1)>=5%；
      普通实体板 = 同前提且实体涨幅<5%。
    采用后复权同尺度比例/价差（limit_up=close、limit_down=prev_c*0.9/1.1、eps=0.0005*prev_c），
    与不复权精确价分类逐只一致，且数据更新后最新日期自动生效。
    limitup_streak = 截至锚点日连续 limitup_view.is_limitup IS TRUE 的交易日数（含当日）。
    第76轮新增 score / score_rank，第81轮重算：仅一字板/T字板计算 score（其余一概不计算），低热优先组在前、组内按 score 升序，及 score_top3。
    仅供展示与排序，不参与任何既有筛选口径。
    """
    check_ready()
    syms, seen = [], set()
    for s in (symbols or "").split(","):
        s = s.strip()
        if s and s not in seen:
            seen.add(s)
            syms.append(s)
    syms = syms[:5000]
    eff_dt = (dt or "").strip() or (scalar("SELECT max(strftime(dt, '%Y-%m-%d')) FROM daily_bw_view") or "")
    if not syms or not eff_dt:
        return {"dt": eff_dt, "metrics": {}}
    key = (id(con()), eff_dt, tuple(syms))
    cached = _POOL_METRICS_CACHE.get(key)
    if cached is not None:
        return {"dt": eff_dt, "metrics": cached, "score_top3": [x for x in r12_score_rank(eff_dt) if x["score_rank"] <= 3]}
    ph = ",".join("?" for _ in syms)
    # 先在 symbol 分区内取未来 20 日最高价与上日收盘价，再按日期过滤；不可先按日期过滤，否则 lead/lag 全为 NULL。
    lu_type_sql = """
        CASE WHEN l.symbol IS NOT NULL AND w.prev_c > 0 AND w.close >= w.prev_c * 1.095
                  AND w.open IS NOT NULL AND w.high IS NOT NULL AND w.low IS NOT NULL
          THEN CASE
                 WHEN ABS(w.open - w.close) <= 0.0005*w.prev_c
                  AND ABS(w.high - w.close) <= 0.0005*w.prev_c
                  AND ABS(w.low - w.close) <= 0.0005*w.prev_c THEN '一字板'
                 WHEN ABS(w.open - w.close) <= 0.0005*w.prev_c
                  AND ABS(w.high - w.close) <= 0.0005*w.prev_c
                  AND w.low < w.close - 0.0005*w.prev_c THEN 'T字板'
                 WHEN w.open < w.close - 0.0005*w.prev_c
                  AND w.low <= w.prev_c * 0.9 / 1.1 * 1.01 THEN '地天板'
                 WHEN w.open < w.close - 0.0005*w.prev_c
                  AND w.low > w.prev_c * 0.9 / 1.1 * 1.01
                  AND w.close - w.open > 0
                  AND w.open - w.low >= 2 * (w.close - w.open)
                  THEN CASE WHEN w.open - w.low >= 3 * (w.close - w.open)
                                 AND (w.close - w.open) / w.prev_c * 100 < 3
                            THEN '长下影板·锤头板' ELSE '长下影板' END
                 WHEN w.open < w.close - 0.0005*w.prev_c
                  AND w.low > w.prev_c * 0.9 / 1.1 * 1.01
                  AND w.open - w.low < 2 * (w.close - w.open)
                  AND (w.close / w.open - 1) * 100 >= 5 THEN '大阳板'
                 WHEN w.open < w.close - 0.0005*w.prev_c
                  AND w.low > w.prev_c * 0.9 / 1.1 * 1.01
                  AND w.open - w.low < 2 * (w.close - w.open) THEN '普通实体板'
                 ELSE NULL END
          ELSE NULL END AS limitup_type,
        CASE WHEN w.prev_c > 0 AND w.open IS NOT NULL THEN (w.open / w.prev_c - 1) * 100 ELSE NULL END AS open_pct,
        CASE WHEN w.prev_c > 0 AND w.low IS NOT NULL THEN (w.low / w.prev_c - 1) * 100 ELSE NULL END AS low_pct
    """
    # 第78轮提速：lead(high,1..20) 只需 eff_dt 后 20 个交易日，日历窗口 [eff_dt-20天, eff_dt+45天]
    # 即可覆盖；lag(close)/lag(close,3) 用近 180 天轻量 hist 计算，停牌超 180 天的少数个股再按全历史回补，
    # 结果与全历史完全一致（停牌/长假跨度的 ret3 与涨停类别不丢）。
    low_dt = (date.fromisoformat(eff_dt) - timedelta(days=20)).isoformat()
    high_dt = (date.fromisoformat(eff_dt) + timedelta(days=45)).isoformat()
    hist_lo = (date.fromisoformat(eff_dt) - timedelta(days=180)).isoformat()
    sql = f"""
        WITH hist AS (
          SELECT symbol, dt,
                 lag(close) OVER (PARTITION BY symbol ORDER BY dt) AS prev_c,
                 lag(close, 3) OVER (PARTITION BY symbol ORDER BY dt) AS c3
          FROM daily_bw_view
          WHERE symbol IN ({ph}) AND dt >= CAST(? AS DATE) AND dt <= CAST(? AS DATE)
        ), w0 AS (
          SELECT symbol, dt, open, low, high, close, fhsl, free_float_mv, c70, c90, {_POOL_LEADS}
          FROM daily_bw_view
          WHERE symbol IN ({ph}) AND dt >= CAST(? AS DATE) AND dt <= CAST(? AS DATE)
        ), w AS (
          SELECT w0.*, h.prev_c, h.c3 FROM w0
          LEFT JOIN hist h ON h.symbol = w0.symbol AND h.dt = w0.dt
        )
        SELECT w.symbol, ({_POOL_MAX20} / NULLIF(w.close, 0) - 1) * 100 AS max20,
               CASE WHEN w.c3 > 0 THEN (w.close / w.c3 - 1) * 100 END AS ret3,
               w.fhsl, w.free_float_mv, w.c70, w.c90, w.open, w.high, w.low, w.close, w.prev_c, w.c3,
               CASE WHEN l.symbol IS NOT NULL THEN TRUE ELSE FALSE END AS is_lu, {lu_type_sql}
        FROM w LEFT JOIN limitup_view l
          ON l.symbol = w.symbol AND l.dt = w.dt AND l.is_limitup IS TRUE
        WHERE w.dt = CAST(? AS DATE)
    """
    bw = rows(sql, syms + [hist_lo, eff_dt] + syms + [low_dt, high_dt, eff_dt])
    missing = [r["symbol"] for r in bw if r["prev_c"] is None or r["c3"] is None]
    if missing:
        mph = ",".join("?" for _ in missing)
        fb = {r["symbol"]: r for r in rows(f"""
            WITH b AS (
              SELECT symbol, dt, close, row_number() OVER (PARTITION BY symbol ORDER BY dt DESC) AS rn
              FROM daily_bw_view WHERE symbol IN ({mph}) AND dt <= CAST(? AS DATE)
            )
            SELECT symbol, max(CASE WHEN rn=2 THEN close END) AS prev_c,
                   max(CASE WHEN rn=4 THEN close END) AS c3
            FROM b WHERE rn <= 4 GROUP BY symbol
        """, missing + [eff_dt])}
        for r in bw:
            f = fb.get(r["symbol"])
            if not f:
                continue
            if r["prev_c"] is None:
                r["prev_c"] = f["prev_c"]
            if r["c3"] is None and f["c3"] is not None:
                r["c3"] = f["c3"]
                r["ret3"] = (r["close"] / f["c3"] - 1) * 100 if r["close"] and f["c3"] > 0 else None
            pc = r["prev_c"]
            op, hi, lo, cl = r["open"], r["high"], r["low"], r["close"]
            r["open_pct"] = (op / pc - 1) * 100 if pc and pc > 0 and op is not None else None
            r["low_pct"] = (lo / pc - 1) * 100 if pc and pc > 0 and lo is not None else None
            if r["is_lu"]:
                r["limitup_type"] = classify_limitup_board(op, hi, lo, cl, pc)
    # 第78轮提速：连板数只需对当日涨停股按交易日历回溯，替代 3184 只 × 全历史双窗口函数；
    # 若某股在 40 个交易日内全为涨停则继续向前扩展，保证与原口径逐只完全一致。
    lu_syms = [r["symbol"] for r in rows(
        f"SELECT symbol FROM limitup_view WHERE dt = CAST(? AS DATE) AND is_limitup IS TRUE AND symbol IN ({ph})",
        [eff_dt] + syms,
    )]
    streaks: dict[str, int] = {}
    if lu_syms:
        lph = ",".join("?" for _ in lu_syms)
        all_days: list[str] = []
        lut: dict[tuple[str, str], bool] = {}
        offset = 0
        while True:
            days = [r["dt"] for r in rows(
                "SELECT DISTINCT strftime(dt, '%Y-%m-%d') AS dt FROM daily_bw_view "
                "WHERE dt <= CAST(? AS DATE) ORDER BY dt DESC LIMIT 40 OFFSET ?",
                [eff_dt, offset],
            )]
            if not days:
                break
            all_days.extend(days)
            lo, hi = days[-1], days[0]
            for r in rows(
                f"SELECT symbol, strftime(dt, '%Y-%m-%d') AS dt, is_limitup FROM limitup_view "
                f"WHERE symbol IN ({lph}) AND dt >= CAST(? AS DATE) AND dt <= CAST(? AS DATE)",
                lu_syms + [lo, hi],
            ):
                lut[(r["symbol"], r["dt"])] = bool(r["is_limitup"])
            streaks = {}
            for sym in lu_syms:
                cnt = 0
                for d in all_days:
                    if lut.get((sym, d)):
                        cnt += 1
                    else:
                        break
                streaks[sym] = cnt
            if len(days) < 40 or all(v < len(all_days) for v in streaks.values()):
                break
            offset += 40
    fw = rows(
        f"SELECT symbol, close AS fclose FROM daily_fw_view WHERE dt = CAST(? AS DATE) AND symbol IN ({ph})",
        [eff_dt] + syms,
    )
    def _fnum(v):
        return None if v is None else float(v)
    ranking = r12_score_rank(eff_dt)
    score_map = {x["symbol"]: x for x in ranking}
    metrics = {
        r["symbol"]: {
            "max20": _fnum(r["max20"]),
            "ret3": _fnum(r["ret3"]),
            "fhsl": _fnum(r["fhsl"]),
            "free_float_mv": _fnum(r["free_float_mv"]),
            "c70": _fnum(r["c70"]),
            "c90": _fnum(r["c90"]),
            "fclose": None,
            "limitup_type": r["limitup_type"],
            "limitup_streak": streaks.get(r["symbol"]),
            "open_pct": _fnum(r["open_pct"]),
            "low_pct": _fnum(r["low_pct"]),
            # 第79轮：score 与当日名次（仅一字/T字板，低热优先组在前、组内 score 升序）
            "score": score_map.get(r["symbol"], {}).get("score"),
            "score_rank": score_map.get(r["symbol"], {}).get("score_rank"),
        }
        for r in bw
    }
    for r in fw:
        if r["symbol"] in metrics:
            metrics[r["symbol"]]["fclose"] = None if r["fclose"] is None else float(r["fclose"])
    if len(_POOL_METRICS_CACHE) >= _POOL_METRICS_MAX:
        _POOL_METRICS_CACHE.clear()
    _POOL_METRICS_CACHE[key] = metrics
    return {"dt": eff_dt, "metrics": metrics, "score_top3": [x for x in ranking if x["score_rank"] <= 3]}


@app.get("/api/similar")
def api_similar(dt: str = Query(...), symbol: str = Query(...)):
    """形态相似股池：当日 + 指定股票，sim 降序；阈值在 build_shapes.py 中固化。"""
    check_ready()
    if not (DATA / "shape_pairs.parquet").exists():
        raise HTTPException(503, "形态相似数据尚未生成，请先运行 build_shapes.py")
    return rows(
        "SELECT p.other AS symbol, s.name, p.sim, p.dist, b.fhsl "
        "FROM shape_pairs_view p "
        "LEFT JOIN stocks_view s ON s.symbol=p.other "
        "LEFT JOIN daily_bw_view b ON b.symbol=p.other AND b.dt=CAST(p.dt AS DATE) "
        "WHERE p.dt=? AND p.symbol=? ORDER BY p.sim DESC, p.other",
        [dt, symbol],
    )


# 单股日线数据包缓存：把同一股票的 bw/fw/indicator/name/pct 收盘/锚点合并为一次加载，
# 避免每次切换周期/复权/刷新时重复全表扫描多个 Parquet。以连接对象身份失效（重建自动清空）。
_SYMBOL_CACHE: dict = {"con": None, "cap": 16, "data": OrderedDict()}
# 完整 JSON 响应缓存：切换周期/复权与刷新重载时省去重算 bars 与大 JSON 序列化（~1.5MB）
_STOCK_RESP_CACHE: dict = {"con": None, "cap": 24, "data": OrderedDict()}
_SYM_LOCK = threading.RLock()


def _fill_null_ohlc(raw: list[dict]) -> list[dict]:
    """前复权少量 null OHLC 按前值回填，口径与原 api_stock 内循环一致。"""
    out = []
    for src in raw:
        r = dict(src)
        for k in ("open", "high", "low", "close"):
            if r[k] is None:
                r[k] = r.get("_prev_" + k, r["close"] or 0)
        for k in ("open", "high", "low", "close"):
            r["_prev_" + k] = r[k]
        out.append(r)
    return out


def _ua_close_map(symbol: str) -> dict[str, float]:
    """未复权收盘价 {YYYY-MM-DD: close}；与自由换手率同源 quantdb（build.duckdb::ua）。

    短连接只读打开，避免长期占用 build.duckdb 写锁（构建脚本可随时重跑）；失败时返回空字典，
    前端对应日期显示为空而不伪造 0。
    """
    p = DATA / "build.duckdb"
    if not p.exists():
        return {}
    c = None
    try:
        c = duckdb.connect(str(p), read_only=True)
        return {r[0]: r[1] for r in c.execute(
            "SELECT strftime(dt, '%Y-%m-%d'), c FROM ua WHERE symbol = ?", [symbol]
        ).fetchall()}
    except Exception:
        return {}
    finally:
        if c is not None:
            try:
                c.close()
            except Exception:
                pass


def _symbol_bundle(symbol: str) -> dict:
    """按股票缓存原始 bw/fw/indicator 行及派生索引，连接更换或超容量时失效。"""
    c = con()
    with _SYM_LOCK:
        cache = _SYMBOL_CACHE
        if cache["con"] is not c:
            cache["data"].clear()
            cache["con"] = c
        b = cache["data"].get(symbol)
        if b is not None:
            cache["data"].move_to_end(symbol)
            return b

    ma_cols = ", ".join(f"ma{n}" for n in MA_LIST)
    with DB_LOCK:
        bw = rows(
            f"""SELECT strftime(dt, '%Y-%m-%d') AS dt, open, high, low, close, volume, {ma_cols}
                FROM daily_bw_view WHERE symbol = ? ORDER BY dt""",
            [symbol],
        )
        fw = rows(
            f"""SELECT strftime(dt, '%Y-%m-%d') AS dt, open, high, low, close, volume, {ma_cols}
                FROM daily_fw_view WHERE symbol = ? ORDER BY dt""",
            [symbol],
        )
        ind = rows(
            """SELECT strftime(dt, '%Y-%m-%d') AS dt, pos, fhsl, fhsl_ma5, rank_n, rank_total,
                      max20_gt50, cover, zone,
                      free_float_mv, limup_m1, c70, c90, profit_pct, fhsl_pct,
                      limup_y2, limup_m6, lhb_y2
               FROM daily_bw_view WHERE symbol = ? ORDER BY dt""",
            [symbol],
        )
        st = rows("SELECT name, free_shares FROM stocks_view WHERE symbol = ?", [symbol])
        limitup_dates = {r["dt"] for r in rows(
            "SELECT strftime(dt, '%Y-%m-%d') AS dt FROM limitup_view WHERE symbol = ? AND is_limitup IS TRUE",
            [symbol],
        )}
    if not bw:
        raise HTTPException(404, "股票不存在或无数据")
    name = st[0]["name"] if st else None
    free_shares = st[0]["free_shares"] if st else None
    bw_filled = _fill_null_ohlc(bw)
    common_by_dt = {r["dt"]: common_gene_value(b, r, limitup_dates) for b, r in zip(bw_filled, ind)}
    lhb_idx = _lhb_index()
    lhb_dates = set(lhb_idx["by_code_days"].get(symbol.split(".")[0][:6], [])) if lhb_idx["has"] else set()
    cycle_left = 0
    after_red = False
    common_rows_by_dt = {}
    for b, r in zip(bw_filled, ind):
        d = r["dt"]
        if d in limitup_dates:
            cycle_left = COMMON_CYCLE_DAYS
        elif cycle_left > 0:
            cycle_left -= 1
        r1, r2, r3, after_red = common_row_flags(b, r, limitup_dates, lhb_dates, cycle_left, after_red)
        common_rows_by_dt[d] = {"time": d, "cycle": r1, "state": r2, "rise": r3}
    bundle = {
        "bw": bw_filled,   # 后复权几乎无 null，直接作为常用默认
        "fw_raw": fw,
        "fw": None,
        "ind": ind,
        "indicator_by_dt": {r["dt"]: r for r in ind},
        # 共性基因 20 条条件逐日判定（全满足=1，否则=0），与复权/周期无关
        "common_by_dt": common_by_dt,
        # 第86轮：共性基因副图 3 行标志（周期/状态/上升）
        "common_rows_by_dt": common_rows_by_dt,
        # 第76轮：R12 score 逐日值（按 backtest_r12_overnight.py 口径，仅合格日有值）
        "score_by_dt": symbol_score_by_dt(bw_filled, common_by_dt),
        # pct 始终按后复权原始收盘价计算（用户口径：日/周/月 pct 均由后复权数据得出）
        "bw_close": {r["dt"]: r["close"] for r in bw},
        # 自由流通市值（亿）= 自由流通股本（自由换手率分母）× 未复权收盘价 / 1e8
        "free_shares": free_shares,
        "ua_close": _ua_close_map(symbol),
        "name": name,
    }
    with _SYM_LOCK:
        cache = _SYMBOL_CACHE
        if cache["con"] is not c:
            cache["data"].clear()
            cache["con"] = c
        cache["data"][symbol] = bundle
        while len(cache["data"]) > cache["cap"]:
            cache["data"].popitem(last=False)
    return bundle


@app.get("/api/stock")
def api_stock(
    symbol: str = Query(...),
    anchor: str = Query(..., description="D日 YYYY-MM-DD"),
    adj: str = Query("backward", pattern="^(backward|forward)$"),
    period: str = Query("day", pattern="^(day|week|month)$"),
):
    """K线 + 三副图（含共性基因） + 三层次亮暗分区。

    日线返回全部日期（前端自行拖动窗口）；周/月线由日线按自然周/月聚合。
    分区全历史有效：zone=2 亮区(cover)，zone=1 中亮(主升段首至段内最高价首次出现日)，zone=0 暗区。
    该D日与鼠标位置只决定默认显示窗口与读数，不再截断分区。
    """
    check_ready()
    c = con()
    rkey = (symbol, anchor, adj, period)
    with _SYM_LOCK:
        rcache = _STOCK_RESP_CACHE
        if rcache["con"] is not c:
            rcache["data"].clear()
            rcache["con"] = c
        body = rcache["data"].get(rkey)
        if body is not None:
            rcache["data"].move_to_end(rkey)
            return Response(content=body, media_type="application/json")
    bundle = _symbol_bundle(symbol)
    ind = bundle["ind"]
    indicator_by_dt = bundle["indicator_by_dt"]
    bw_close = bundle["bw_close"]
    free_shares = bundle["free_shares"]
    ua_close = bundle["ua_close"]

    def free_float_mv(ds: str) -> float | None:
        """自由流通市值（亿）：自由换手率分母 free_shares × 当日未复权收盘价 / 1e8。"""
        if free_shares is None or ds not in ua_close:
            return None
        return round(float(free_shares) * float(ua_close[ds]) / 1e8, 2)

    anchor_pos = indicator_by_dt.get(anchor, {}).get("pos")
    if anchor_pos is None:
        raise HTTPException(404, "该日无该股票数据")
    if adj == "backward":
        daily = bundle["bw"]
    else:
        with _SYM_LOCK:
            if bundle["fw"] is None:
                bundle["fw"] = _fill_null_ohlc(bundle["fw_raw"])
                bundle["fw_raw"] = []
            daily = bundle["fw"]

    def agg(period_key: str, d: str) -> str:
        """自然周/月分组键；用组内最后交易日作为聚合K线的 time，确保是有效交易日。"""
        if period_key == "day":
            return d
        dt = date.fromisoformat(d)
        if period_key == "week":
            monday = dt - timedelta(days=dt.weekday())
            return monday.isoformat()
        return f"{dt.year:04d}-{dt.month:02d}"

    if period == "day":
        bars = []
        prev_bw: float | None = None
        for r in daily:
            ds = r["dt"]
            bw_c = bw_close.get(ds)
            pct = (bw_c / prev_bw - 1) * 100 if (bw_c and prev_bw) else None
            prev_bw = bw_c or prev_bw
            bar = {
                "time": ds, "open": r["open"], "high": r["high"], "low": r["low"],
                "close": r["close"], "volume": r["volume"],
                "lit": bool(indicator_by_dt.get(ds, {}).get("cover")),
                "zone": int(indicator_by_dt.get(ds, {}).get("zone") or 0),
                "hit": bool(indicator_by_dt.get(ds, {}).get("max20_gt50")),
                "pct": pct,
                "free_float_mv": free_float_mv(ds),
            }
            for n in MA_LIST:
                bar[f"ma{n}"] = r[f"ma{n}"]
            bars.append(bar)
        secondary = [
            {
                "time": r["dt"], "fhsl": r["fhsl"], "fhsl_ma5": r["fhsl_ma5"],
                "rank_n": r["rank_n"], "rank_total": r["rank_total"],
            }
            for r in ind
        ]
    else:
        groups: dict[str, list[tuple[dict, dict]]] = {}
        for d, i in zip(daily, ind):
            key = agg(period, d["dt"])
            groups.setdefault(key, []).append((d, i))
        bars = []
        prev_bw: float | None = None
        for key in sorted(groups):
            g = groups[key]
            ds = [x[0] for x in g]
            # 分区优先级：亮区(2) > 中亮(1) > 暗(0)；周/月内任一日达到即取最高级
            zone = max(int(x[1].get("zone") or 0) for x in g)
            # 周/月 pct 同样基于后复权收盘价（组内最后交易日）
            bw_c = bw_close.get(ds[-1]["dt"])
            pct = (bw_c / prev_bw - 1) * 100 if (bw_c and prev_bw) else None
            prev_bw = bw_c or prev_bw
            # 用组内最后交易日作 K 线 time，避免周一/月初非交易日被图表判为非法时间
            bar = {
                "time": ds[-1]["dt"], "group": key,
                "open": ds[0]["open"], "high": max(x["high"] for x in ds),
                "low": min(x["low"] for x in ds), "close": ds[-1]["close"],
                "volume": sum(x["volume"] for x in ds),
                "zone": zone,
                "lit": zone == 2,
                "hit": any(bool(x[1].get("max20_gt50")) for x in g),
                "days": len(g),
                "pct": pct,
                "free_float_mv": free_float_mv(ds[-1]["dt"]),
            }
            bars.append(bar)
        # 周/月均线按「聚合后的周期K线收盘序列」计算，不再抄组内最后交易日的日线均线。
        # 口径与日线一致：avg(close) OVER (ROWS BETWEEN n-1 PRECEDING AND CURRENT ROW)，
        # 起始不足 n 根时用已有根求均值（build_data.py 的日线 MA 同样不产生 null）。
        for n in MA_LIST:
            for i, b in enumerate(bars):
                win = [x["close"] for x in bars[max(0, i - n + 1): i + 1]]
                b[f"ma{n}"] = sum(win) / len(win)
        # 副图换手率/分位数：周/月每根 bar 的换手率=当周/月全部日换手率之和；
        # 分位数=该聚合值在同期全市场横截面中的排名分位（rank_n/rank_total 取全市场口径），
        # 不再沿用日线末根或组内均值。聚合值与排名由 _period_sec_ranks 缓存提供。
        rank_map = _period_sec_ranks(period)
        secondary = []
        for key, g in sorted(groups.items()):
            sf, rn, rt = rank_map.get((key, symbol), (None, None, None))
            gi = [x[1] for x in g]
            # fhsl_ma5 沿用「组内日线5日均换手率的均值」作为周期均线，保持原有口径不变。
            secondary.append({
                "time": g[-1][0]["dt"], "group": key,
                "fhsl": sf,
                "fhsl_ma5": None,  # 下方按周期序列滚动计算（当前周期及前4个周期）
                "rank_n": rn, "rank_total": rt,
            })
        # 第53轮：周/月 fhsl_ma5 = 按时间顺序取当前周/月及前4周/前4月的聚合 fhsl 求均值
        # （5周/5月均线）；不足5根按现有窗口均值处理，与日线 avg() OVER (ROWS 4 PRECEDING)
        # 及本文件周期均线口径一致。仅改 fhsl_ma5，其余副图数据不变。
        for i, s in enumerate(secondary):
            win = [x["fhsl"] for x in secondary[max(0, i - 4): i + 1] if x["fhsl"] is not None]
            s["fhsl_ma5"] = sum(win) / len(win) if win else None

    # 第90轮：自定义副图指标参数（与 bars 逐根对齐，口径全部复用既有 bundle/secondary）
    indicator_by_dt = bundle["indicator_by_dt"]
    _PARAM_IND_KEYS = (
        "fhsl", "fhsl_ma5", "rank_n", "rank_total", "max20_gt50", "cover", "zone",
        "c70", "c90", "profit_pct", "fhsl_pct", "limup_m1", "limup_m6", "limup_y2", "lhb_y2",
    )
    params = []
    for b, s in zip(bars, secondary):
        p = {k: v for k, v in b.items() if k != "group"}
        for k in _PARAM_IND_KEYS:
            p[k] = s.get(k) if (k in ("fhsl", "fhsl_ma5", "rank_n", "rank_total")) else indicator_by_dt.get(b["time"], {}).get(k)
        rn, rt = _num(s, "rank_n"), _num(s, "rank_total")
        p["rank_pct"] = (rn / rt * 100.0) if (rn is not None and rt) else None
        params.append(p)

    payload = {
        "symbol": symbol, "anchor": anchor, "anchor_pos": anchor_pos,
        "name": bundle["name"],
        "period": period, "adj": adj,
        "ma_list": list(MA_LIST),
        "bars": bars, "secondary": secondary,
        "params": params,
        # 共性基因副图：与 bars 逐根对齐（周/月取该组最后交易日）
        "common": [{"time": b["time"], "value": bundle["common_by_dt"].get(b["time"], 0)} for b in bars],
        # 第86轮：3 行圆标志（周期 / 状态[灰>红>绿] / 上升），与 bars 逐根对齐
        "common_rows": [bundle["common_rows_by_dt"].get(b["time"], {"time": b["time"], "cycle": 0, "state": 0, "rise": 0})
                        for b in bars],
        # 第76轮：R12 score 副图：与 bars 逐根对齐（仅合格交易日有 value）
        "score_daily": [{"time": b["time"], "value": bundle["score_by_dt"].get(b["time"])} for b in bars],
        "common_conditions": [c[0] for c in COMMON_GENE_CONDITIONS],
        "indicator": [
            {"time": r["dt"], "rank_n": r["rank_n"], "rank_total": r["rank_total"],
             "fhsl_ma5": r["fhsl_ma5"]}
            for r in ind
        ],
        "meta": {
            "total_days": len(daily),
            "lit_days": sum(1 for r in ind if r["cover"]),
            "mid_days": sum(1 for r in ind if r["zone"] == 1),
            "hit_days": sum(1 for r in ind if r["max20_gt50"]),
        },
    }
    body = JSONResponse(content=payload).body
    with _SYM_LOCK:
        if _STOCK_RESP_CACHE["con"] is c:
            _STOCK_RESP_CACHE["data"][rkey] = body
            while len(_STOCK_RESP_CACHE["data"]) > _STOCK_RESP_CACHE["cap"]:
                _STOCK_RESP_CACHE["data"].popitem(last=False)
    return Response(content=body, media_type="application/json")


# 涨停窗口计数：一次条件聚合替代 6 次独立扫描，并按 (con, symbol, dt) LRU 缓存。
_LIMITUP_WINDOWS = [("1m", 30), ("3m", 90), ("6m", 180), ("1y", 365), ("2y", 730), ("3y", 1095)]
_LIMITUP_CACHE: dict = {"con": None, "cap": 256, "data": OrderedDict()}


def _limitup_counts(symbol: str, dt: str) -> dict[str, int]:
    c = con()
    with _SYM_LOCK:
        cache = _LIMITUP_CACHE
        if cache["con"] is not c:
            cache["data"].clear()
            cache["con"] = c
        key = (symbol, dt)
        hit = cache["data"].get(key)
        if hit is not None:
            cache["data"].move_to_end(key)
            return hit
    end = date.fromisoformat(dt)
    starts = [(end - timedelta(days=days - 1)).isoformat() for _, days in _LIMITUP_WINDOWS]
    exprs = ", ".join(
        f"count(CASE WHEN dt BETWEEN CAST(? AS DATE) AND CAST(? AS DATE) THEN 1 END) AS c{i}"
        for i in range(len(starts))
    )
    params: list = []
    for s in starts:
        params.extend([s, dt])
    sql = f"SELECT {exprs} FROM limitup_view WHERE symbol=? AND is_limitup AND dt <= CAST(? AS DATE)"
    params.extend([symbol, dt])
    with DB_LOCK:
        r = c.execute(sql, params).fetchone()
    out = {name: int(r[i] or 0) for i, (name, _) in enumerate(_LIMITUP_WINDOWS)}
    with _SYM_LOCK:
        cache = _LIMITUP_CACHE
        if cache["con"] is c:
            cache["data"][key] = out
            while len(cache["data"]) > cache["cap"]:
                cache["data"].popitem(last=False)
    return out


@app.get("/api/limitups")
def api_limitups(symbol: str = Query(...), dt: str = Query(..., description="鼠标日期 YYYY-MM-DD")):
    """近1/3/6月、1/2/3年涨停次数（涨停口径：前收×1.098，自然日窗口含当日）。"""
    check_ready()
    return {"symbol": symbol, "dt": dt, "counts": _limitup_counts(symbol, dt)}


@app.get("/api/build/status")
def api_build_status():
    st = dict(BUILD_STATE)
    st["has_increment"] = quantdb_has_increment()
    return st


@app.post("/api/build/refresh")
def api_build_refresh():
    """quantdb 增量更新：源分区无新/变文件时短路跳过；有变化才跑 build_data.py 重建。"""
    if BUILD_STATE["running"]:
        return JSONResponse({"ok": False, "message": "数据更新正在进行中"}, status_code=409)
    # 增量短路：输出 Parquet 已存在且源目录无新/变文件 → 直接返回，不空跑全量重建
    if (DATA / "daily_bw.parquet").exists() and not quantdb_has_increment(force=True):
        return {"ok": True, "skipped": True, "message": "quantdb 数据已是最新（源分区无新增/变更），无需重建"}
    BUILD_STATE.update({"running": True, "last_error": None, "started_at": date.today().isoformat(), "log": []})
    script = str(PROJ / "build_data.py")

    def run() -> None:
        try:
            cur = quantdb_scan(force=True)
            env = dict(os.environ, GFX_SRC_QUANTDB=str(source_path("quantdb")))
            p = subprocess.run(
                [python_exe(), script], cwd=str(PROJ), env=env, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=3600,
            )
            tail = (p.stdout + p.stderr).splitlines()[-80:]
            BUILD_STATE["log"] = tail
            if p.returncode != 0:
                BUILD_STATE["last_ok"] = False
                BUILD_STATE["last_error"] = "\n".join(tail[-8:])
            else:
                BUILD_STATE["last_ok"] = True
                QUANTDB_STATE_FILE.write_text(json.dumps({
                    **cur, "built_at": date.today().isoformat(),
                }, ensure_ascii=False), encoding="utf-8")
                global _con, _STOCK_CACHE
                with BUILD_LOCK:
                    if _con is not None:
                        _con.close()
                    _con = None
                    _STOCK_CACHE = None
                    _SCAN_CACHE.clear()
                    _LATEST_DAY_CACHE.clear()
                    _LHB_META_CACHE.clear()
                    _STOCK_RESP_CACHE.clear()
                    _LIMITUP_CACHE.clear()
                    _LHB_INDEX_CACHE.clear()
                    _MAINLINE_CACHE.clear()
                    _SCORE_RANK_CACHE.clear()
                    _POOL_METRICS_CACHE.clear()
        except Exception as exc:
            BUILD_STATE["last_ok"] = False
            BUILD_STATE["last_error"] = repr(exc)
            BUILD_STATE["log"] = [repr(exc)]
        finally:
            BUILD_STATE["running"] = False
            BUILD_STATE["finished_at"] = date.today().isoformat()

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "message": "数据更新已启动"}


# ---------------- eltdx 多源增量更新与完整性检查 ----------------
ELTDX_STATE = {"running": False, "last_ok": True, "last_error": None, "log": [], "last_result": None}
ELTDX_PLAN_CACHE: dict = {}


@app.get("/api/eltdx/meta")
def api_eltdx_meta():
    em = ES.eltdx_meta()
    d = ES.source_dir()
    inc = d / "daily_bw.parquet"
    return {
        "built": inc.exists(),
        "last_date": em.get("last_date"),
        "base_max_date": em.get("base_max_date") or ES.base_max_date(),
        "dates": em.get("dates", []),
        "rows": em.get("rows"),
        "updated_at": em.get("updated_at"),
        "source_dir": str(d),
        "exists": d.exists(),
        "skipped": True if (inc.exists() and not em.get("dates")) else None,
    }


@app.get("/api/eltdx/plan")
def api_eltdx_plan():
    """只读探查待补日期/标的/数据项，供设置页展示并等待用户确认。"""
    if ELTDX_STATE["running"]:
        return JSONResponse({"ok": False, "message": "eltdx 更新正在进行中"}, status_code=409)
    try:
        pl = ES.plan()
        with BUILD_LOCK:
            ELTDX_PLAN_CACHE.clear()
            ELTDX_PLAN_CACHE.update(pl)
        return pl
    except Exception as exc:
        return JSONResponse({"ok": False, "message": repr(exc)}, status_code=500)


@app.get("/api/eltdx/status")
def api_eltdx_status():
    return {**ELTDX_STATE, "meta": api_eltdx_meta()}


@app.post("/api/eltdx/apply")
def api_eltdx_apply(payload: dict | None = None):
    """用户确认后才执行增量更新；已存在的标的/日期/数据项一律跳过。"""
    if ELTDX_STATE["running"]:
        return JSONResponse({"ok": False, "message": "eltdx 更新正在进行中"}, status_code=409)
    confirmed = bool((payload or {}).get("confirm"))
    if not confirmed:
        return JSONResponse({"ok": False, "message": "请先确认更新信息"}, status_code=400)
    ELTDX_STATE.update({"running": True, "last_error": None, "log": []})

    def run() -> None:
        try:
            pl = dict(ELTDX_PLAN_CACHE) if ELTDX_PLAN_CACHE.get("dates") else ES.plan()
            res = ES.apply(pl, log_fn=lambda m: ELTDX_STATE["log"].append(str(m)))
            ELTDX_STATE["last_result"] = res
            ELTDX_STATE["last_ok"] = bool(res.get("ok"))
            if res.get("ok"):
                ES.reset_connections()
        except Exception as exc:
            ELTDX_STATE["last_ok"] = False
            ELTDX_STATE["last_error"] = repr(exc)
            ELTDX_STATE["log"].append(repr(exc))
        finally:
            ELTDX_STATE["running"] = False
            with BUILD_LOCK:
                ELTDX_PLAN_CACHE.clear()

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "started": True, "message": "eltdx 增量更新已启动"}


@app.post("/api/eltdx/integrity")
@app.get("/api/eltdx/integrity")
def api_eltdx_integrity():
    """检查 K 线/副图/筹码/股票池依赖数据的日期连续性、缺失、重复与源数据一致性。"""
    try:
        return ES.integrity_check()
    except Exception as exc:
        return JSONResponse({"ok": False, "error": repr(exc), "issues": [
            {"level": "error", "type": "exception", "detail": repr(exc)}]}, status_code=500)


# ---------------- 数据源路径选择（设置页读写） ----------------
@app.get("/api/sources")
def api_sources_get():
    cfg = load_sources()
    return {k: {"current": v["current"], "options": v["options"], "exists": Path(v["current"]).exists()}
            for k, v in cfg.items()}


@app.post("/api/sources")
def api_sources_set(payload: dict):
    key = str(payload.get("key") or "")
    path = str(payload.get("path") or "").strip()
    if key not in _DEFAULT_SOURCES:
        return JSONResponse({"ok": False, "message": "未知数据源项：" + key}, status_code=400)
    if not path:
        return JSONResponse({"ok": False, "message": "路径不能为空"}, status_code=400)
    p = Path(path)
    if not p.is_absolute():
        return JSONResponse({"ok": False, "message": "请填写绝对路径"}, status_code=400)
    cfg = load_sources()
    cfg[key]["current"] = path
    if path not in cfg[key]["options"]:
        cfg[key]["options"].insert(0, path)
    save_sources(cfg)
    return {"ok": True, "key": key, "current": path, "exists": p.exists(),
            "message": ("数据源已切换" + ("（路径有效）" if p.exists() else "（注意：路径不存在）"))}


# ---------------- 龙虎榜 ----------------
@app.get("/api/lhb/meta")
def api_lhb_meta():
    """龙虎榜数据状态：是否已构建、源文件数、是否有增量、日期范围。"""
    return lhb_meta()


@app.post("/api/lhb/refresh")
def api_lhb_refresh():
    """龙虎榜增量更新：仅当 lhb_data 有新/变文件时重建 parquet（不调用过时爬虫）。"""
    with LHB_LOCK:
        if LHB_STATE["running"]:
            return JSONResponse({"ok": False, "message": "龙虎榜更新正在进行中"}, status_code=409)
        # 增量短路：源目录无新/变文件且 parquet 已构建时，直接返回，不空跑全量重建
        if LHB_PARQUET.exists() and not lhb_has_increment():
            return {"ok": True, "skipped": True, "message": "龙虎榜数据已是最新，无新增文件，无需重建"}
        LHB_STATE.update({"running": True, "last_error": None, "log": [], "finished_at": None})

    def run() -> None:
        try:
            cur = lhb_scan()
            if cur["files"] == 0:
                raise RuntimeError("龙虎榜源目录无按日 JSON")
            env = dict(os.environ, GFX_SRC_LHB=str(source_path("lhb")))
            p = subprocess.run(
                [python_exe(), str(PROJ / "build_lhb.py")], cwd=str(PROJ), env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600,
            )
            tail = (p.stdout + p.stderr).splitlines()[-40:]
            LHB_STATE["log"] = tail
            if p.returncode != 0:
                LHB_STATE["last_ok"] = False
                LHB_STATE["last_error"] = "\n".join(tail[-8:])
            else:
                LHB_STATE["last_ok"] = True
                # 记录本次构建时的目录指纹，作为下次增量判断基线
                LHB_STATE_FILE.write_text(json.dumps({
                    **cur, "built_at": date.today().isoformat(),
                }, ensure_ascii=False), encoding="utf-8")
                global _con
                with BUILD_LOCK:
                    if _con is not None:
                        _con.close()
                    _con = None
        except Exception as exc:
            LHB_STATE["last_ok"] = False
            LHB_STATE["last_error"] = repr(exc)
            LHB_STATE["log"] = [repr(exc)]
        finally:
            LHB_STATE["running"] = False
            LHB_STATE["finished_at"] = date.today().isoformat()

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "message": "龙虎榜增量更新已启动"}


@app.get("/api/lhb/status")
def api_lhb_status():
    """龙虎榜增量更新进度（供设置弹窗轮询）。"""
    cur = lhb_scan()
    prev = lhb_load_state()
    with LHB_LOCK:
        st = dict(LHB_STATE)
    st["log"] = list(st.get("log") or [])[-3:]
    st["built"] = LHB_PARQUET.exists()
    st["source_files"] = cur["files"]
    st["has_increment"] = lhb_has_increment()
    st["last_build"] = prev.get("built_at")
    return st


_LHB_INDEX_CACHE: dict = {}


def _lhb_index() -> dict:
    """按连接身份缓存 lhb_view 三张查找表：按日代码列表、按代码上榜日、按(日,代码)详情。"""
    c = con()
    cache = _LHB_INDEX_CACHE
    if cache.get("con") is c:
        return cache
    with DB_LOCK:
        has = c.execute("SELECT count(*) FROM information_schema.views WHERE table_name='lhb_view'").fetchone()[0]
        if not has:
            out = {"con": c, "has": False, "by_day": {}, "by_code_days": {}, "by_day_code": {}}
            cache.clear(); cache.update(out)
            return cache
        raw = c.execute(
            """SELECT strftime(day,'%Y-%m-%d') AS d, code, name, chg, net, buy, sell, turn, reason, span, buy_seats, sell_seats
               FROM lhb_view"""
        ).fetchall()
    by_day: dict = {}
    by_code_days: dict = {}
    by_day_code: dict = {}
    for r in raw:
        d, code = r[0], r[1]
        by_day.setdefault(d, []).append(code)
        by_code_days.setdefault(code, set()).add(d)
        by_day_code.setdefault((d, code), r[1:])
    out = {"con": c, "has": True, "by_day": by_day,
           "by_code_days": {k: sorted(v) for k, v in by_code_days.items()},
           "by_day_code": by_day_code}
    cache.clear(); cache.update(out)
    return cache


@app.get("/api/lhb/day")
def api_lhb_day(dt: str = Query(...)):
    """某交易日全部龙虎榜记录的精简版（code/name/chg/net），用于股票池圈字标注。"""
    idx = _lhb_index()
    return {"dt": dt, "codes": list(idx["by_day"].get(dt, [])) if idx["has"] else []}


@app.get("/api/lhb/days")
def api_lhb_days(symbol: str = Query(...)):
    """某股票全部上榜日期（YYYY-MM-DD），用于 K 线龙虎榜标注。"""
    code = (symbol or "").split(".")[0][:6]
    idx = _lhb_index()
    return {"symbol": symbol, "days": list(idx["by_code_days"].get(code, [])) if idx["has"] else []}


@app.get("/api/lhb/stock")
def api_lhb_stock(symbol: str = Query(...), dt: str = Query(...)):
    """某股某日龙虎榜交易详情；symbol 形如 002194.SZ，按 6 位代码匹配。"""
    code = (symbol or "").split(".")[0][:6]
    idx = _lhb_index()
    row = idx["by_day_code"].get((dt, code)) if idx["has"] else None
    if not row:
        return {"symbol": symbol, "dt": dt, "hit": False}
    keys = ["code", "name", "chg", "net", "buy", "sell", "turn", "reason", "span", "buy_seats", "sell_seats"]
    d = dict(zip(keys, row))
    # 席位游资名归一化：兼容新旧库。每条席位保证返回 yz_name（以 g 非空为准，其次取已有 yz_name）。
    for k in ("buy_seats", "sell_seats"):
        try:
            arr = json.loads(d.get(k) or "[]")
        except Exception:
            arr = []
        if isinstance(arr, list):
            for s in arr:
                if not isinstance(s, dict):
                    continue
                g = s.get("g")
                yz_name = str(g).strip() if g is not None and str(g).strip() else str(s.get("yz_name") or "").strip()
                s["yz_name"] = yz_name
            d[k] = arr
    d["hit"] = True
    d["symbol"] = symbol
    d["dt"] = dt
    return d


# ---------------- 总龙头（mainline）----------------
# 增量判断口径：mainline_data 按月聚合，只有「最后一个月文件」会被逐日追加重写。
# 因此只依据最后一个月文件的 mtime/size 是否变化（或出现更晚月份）决定是否需要重建。
MAINLINE_SRC = PROJ.parent / "mainline-scraper" / "mainline_data"
MAINLINE_PARQUET = DATA / "mainline.parquet"
MAINLINE_STATE_FILE = DATA / "mainline_state.json"
MAINLINE_LOCK = threading.Lock()
MAINLINE_STATE: dict = {"running": False, "last_ok": None, "last_error": None, "log": [], "finished_at": None}


def mainline_scan() -> dict:
    """扫描按月 JSON，返回月份指纹与最后一个月文件的 mtime/size。"""
    src = source_path("mainline")
    if not src.exists():
        return {"months": 0, "last_month": None, "last_mtime": 0.0, "last_size": 0, "path": str(src)}
    files = {}
    for fp in src.glob("????-??.json"):
        try:
            st = fp.stat()
            files[fp.stem] = {"mtime": st.st_mtime, "size": st.st_size}
        except OSError:
            pass
    last_month = max(files) if files else None
    last = files.get(last_month, {}) if last_month else {}
    return {"months": len(files), "last_month": last_month,
            "last_mtime": last.get("mtime", 0.0), "last_size": last.get("size", 0),
            "path": str(src)}


def mainline_load_state() -> dict:
    try:
        return json.loads(MAINLINE_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def mainline_has_increment() -> bool:
    """仅当最后一个月文件有增量（mtime/size 变化或出现更晚月份）时返回 True。"""
    cur = mainline_scan()
    prev = mainline_load_state()
    if not MAINLINE_PARQUET.exists():
        return cur["months"] > 0
    if not prev:
        return cur["months"] > 0
    # 路径切换视为新源，强制重建
    if prev.get("path") and cur.get("path") and prev["path"] != cur["path"]:
        return True
    # 出现更晚月份，或最后一个月的文件指纹变化 → 有增量
    if cur["last_month"] != prev.get("last_month"):
        return True
    return (abs(cur["last_mtime"] - prev.get("last_mtime", 0)) > 1e-6 or
            cur["last_size"] != prev.get("last_size"))


def mainline_meta() -> dict:
    prev = mainline_load_state()
    cur = mainline_scan()
    built = MAINLINE_PARQUET.exists()
    info = {"built": built, "months": cur["months"], "last_source_month": cur["last_month"],
            "last_build": prev.get("built_at"), "has_increment": mainline_has_increment()}
    if built:
        try:
            with DB_LOCK:
                c = con()
                info["rows"] = c.execute("SELECT count(*) FROM mainline_view").fetchone()[0]
                rng = c.execute("SELECT min(day), max(day) FROM mainline_view").fetchone()
                info["date_min"] = str(rng[0]) if rng[0] else None
                info["date_max"] = str(rng[1]) if rng[1] else None
        except Exception:
            pass
    return info


@app.get("/api/mainline/meta")
def api_mainline_meta():
    """总龙头数据状态：是否已构建、月份、是否有增量、日期范围。"""
    return mainline_meta()


@app.post("/api/mainline/refresh")
def api_mainline_refresh():
    """总龙头增量更新：仅当最后一个月文件有新/变时重建 parquet。"""
    with MAINLINE_LOCK:
        if MAINLINE_STATE["running"]:
            return JSONResponse({"ok": False, "message": "总龙头更新正在进行中"}, status_code=409)
        if MAINLINE_PARQUET.exists() and not mainline_has_increment():
            return {"ok": True, "skipped": True, "message": "总龙头数据已是最新（最后一个月无增量），无需重建"}
        MAINLINE_STATE.update({"running": True, "last_error": None, "log": [], "finished_at": None})

    def run() -> None:
        try:
            cur = mainline_scan()
            if cur["months"] == 0:
                raise RuntimeError("总龙头源目录无按月 JSON")
            env = dict(os.environ, GFX_SRC_MAINLINE=str(source_path("mainline")))
            p = subprocess.run(
                [python_exe(), str(PROJ / "build_mainline.py")], cwd=str(PROJ), env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600,
            )
            tail = (p.stdout + p.stderr).splitlines()[-40:]
            MAINLINE_STATE["log"] = tail
            if p.returncode != 0:
                MAINLINE_STATE["last_ok"] = False
                MAINLINE_STATE["last_error"] = "\n".join(tail[-8:])
            else:
                MAINLINE_STATE["last_ok"] = True
                global _con
                with BUILD_LOCK:
                    if _con is not None:
                        _con.close()
                    _con = None
        except Exception as exc:
            MAINLINE_STATE["last_ok"] = False
            MAINLINE_STATE["last_error"] = repr(exc)
            MAINLINE_STATE["log"] = [repr(exc)]
        finally:
            MAINLINE_STATE["running"] = False
            MAINLINE_STATE["finished_at"] = date.today().isoformat()

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "message": "总龙头增量更新已启动"}


@app.get("/api/mainline/status")
def api_mainline_status():
    cur = mainline_scan()
    prev = mainline_load_state()
    with MAINLINE_LOCK:
        st = dict(MAINLINE_STATE)
    st["log"] = list(st.get("log") or [])[-3:]
    st["built"] = MAINLINE_PARQUET.exists()
    st["months"] = cur["months"]
    st["last_source_month"] = cur["last_month"]
    st["has_increment"] = mainline_has_increment()
    st["last_build"] = prev.get("built_at")
    return st


_MAINLINE_CACHE: dict = {}


def _mainline_index() -> dict:
    """按连接身份缓存 mainline_view 全部按日记录，避免逐日请求重复读 parquet。"""
    c = con()
    cache = _MAINLINE_CACHE
    if cache.get("con") is c:
        return cache
    with DB_LOCK:
        has = c.execute("SELECT count(*) FROM information_schema.views WHERE table_name='mainline_view'").fetchone()[0]
        raw = c.execute(
            """SELECT strftime(day,'%Y-%m-%d') AS d, emotion, temperature, leader_name, leader_code, leader_raw, leader_boards
               FROM mainline_view"""
        ).fetchall() if has else []
    by_day = {}
    for r in raw:
        by_day.setdefault(r[0], r[1:])
    cache.clear(); cache.update({"con": c, "has": bool(has), "by_day": by_day})
    return cache


@app.get("/api/mainline/days")
def api_mainline_days():
    """按日返回情绪周期/温度索引：与 /api/mainline/day 同源（mainline_view），不新增口径。"""
    idx = _mainline_index()
    if not idx["has"]:
        return {"days": {}}
    return {"days": {d: {"emotion": r[0], "temperature": r[1]}
                     for d, r in idx["by_day"].items()}}


@app.get("/api/mainline/day")
def api_mainline_day(dt: str = Query(...)):
    """某日总龙头/情绪数据：emotion/temperature + 总龙头名称（用于页面标注）。"""
    idx = _mainline_index()
    row = idx["by_day"].get(dt) if idx["has"] else None
    if not row:
        return {"dt": dt, "hit": False}
    leader_name = row[2] or ""
    # 源数据的 overall_leader.code 恒为 null；按名称归一化匹配股票代码，供前端置顶/点击。
    symbol = _catalog_index()["name_key"].get(normalize_search(leader_name), {}).get("symbol") if leader_name else None
    return {"dt": dt, "hit": True, "emotion": row[0], "temperature": row[1],
            "leader_name": leader_name, "leader_code": row[3], "leader_raw": row[4],
            "leader_boards": row[5], "leader_symbol": symbol}


@app.get("/api/limitup")
def api_limitup(symbol: str = Query(...), dt: str = Query(..., description="鼠标日期 YYYY-MM-DD")):
    """涨停基因：以 dt 为截止日，统计近1/3/6月、1/2/3年涨停次数（涨停口径：前收×1.098，自然日含当日）。"""
    check_ready()
    counts = _limitup_counts(symbol, dt)
    return {
        "symbol": symbol, "dt": dt,
        "m1": counts["1m"], "m3": counts["3m"], "m6": counts["6m"],
        "y1": counts["1y"], "y2": counts["2y"], "y3": counts["3y"],
    }


@app.get("/health")
def health():
    return {"ok": True, "data_ready": (DATA / "daily_bw.parquet").exists()}

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
