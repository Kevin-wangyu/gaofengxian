# -*- coding: utf-8 -*-
"""投研可视化系统 — 数据整理脚本（DuckDB → Parquet）。

口径见 README.md / docs/CALIBER.md 与用户拍板记录。

运行： conda activate stock && python build_data.py
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import duckdb

T0 = time.time()
# 源路径可由设置页切换（环境变量注入），缺省沿用原 quantdb 目录
ROOT = Path(os.environ.get("GFX_SRC_QUANTDB") or r"D:\Users\KFish\Documents\Data\quantdb")
PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
DATA.mkdir(parents=True, exist_ok=True)

BW_GLOB = str(ROOT / r"1_kline_data\daily_backward\dt=*\data.parquet")
FW_GLOB = str(ROOT / r"1_kline_data\daily_forward\dt=*\data.parquet")
UA_GLOB = str(ROOT / r"1_kline_data\daily_unadjusted\dt=*\data.parquet")
CAL_FILE = str(ROOT / r"2_base_sector\trading_calendar\trading_days.parquet")
INST_FILE = str(ROOT / r"2_base_sector\instrument_detail\instrument_list.parquet")
CAP_GLOB = str(ROOT / r"3_financial_data\capital\*.parquet")
LHB_FILE = DATA / "lhb.parquet"
NAME_FALLBACK_FILE = DATA / "stock_name_fallback.json"

MAIN_PREFIX = r"^(000|001|002|003|600|601|603|605)"
DB_FILE = str(DATA / "build.duckdb")


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def main() -> None:
    con = duckdb.connect(DB_FILE)
    con.execute("SET threads=10")
    con.execute("SET memory_limit='14GB'")
    con.execute("SET preserve_insertion_order=false")

    # ---------- 1. 主板股票清单（保留 ST / 退市；退市股用 capital 补 free_shares） ----------
    log("构建主板股票清单")
    con.execute(f"""
    CREATE OR REPLACE TABLE snap AS
    SELECT Symbol, Name, CAST(J_start AS VARCHAR) AS J_start,
           CAST(FreeLtgb AS BIGINT) AS FreeLtgb,
           IsSTGP, IsQuitGP
    FROM read_parquet('{INST_FILE}')
    WHERE regexp_matches(Symbol, '{MAIN_PREFIX}')
    """)
    con.execute(f"""
    CREATE OR REPLACE TABLE hist AS
    SELECT DISTINCT symbol
    FROM read_parquet('{BW_GLOB}')
    WHERE regexp_matches(symbol, '{MAIN_PREFIX}')
    """)
    missing = [r[0] for r in con.execute("""
        SELECT h.symbol FROM hist h LEFT JOIN snap s ON s.Symbol = h.symbol
        WHERE s.Symbol IS NULL
    """).fetchall()]
    log(f"快照缺失历史主板股票数={len(missing)} -> {missing}")
    if missing:
        syms = ",".join("'" + s + "'" for s in missing)
        con.execute(f"""
        CREATE OR REPLACE TABLE cap_fill AS
        SELECT Symbol, arg_max(free_float_shares, m_timetag) AS ff
        FROM read_parquet('{CAP_GLOB}')
        WHERE Symbol IN ({syms}) AND free_float_shares > 0
        GROUP BY Symbol
        """)
    else:
        con.execute("CREATE OR REPLACE TABLE cap_fill AS SELECT '' AS Symbol, 0::BIGINT AS ff WHERE false")

    # 退市老股不在 instrument_list 快照中：用龙虎榜历史简称 + 静态兜底表补简洁名称。
    # 只补 name，不改自由股本/行情/信号等任何口径。
    name_pairs: dict[str, str] = {}
    if LHB_FILE.exists():
        for code, nm in con.execute(
            f"SELECT code, arg_max(name, day) FROM read_parquet('{LHB_FILE}') "
            "WHERE name IS NOT NULL AND trim(name) <> '' GROUP BY code"
        ).fetchall():
            if code and nm:
                name_pairs[str(code)] = str(nm).strip()
    if NAME_FALLBACK_FILE.exists():
        for code, nm in json.loads(NAME_FALLBACK_FILE.read_text(encoding="utf-8")).items():
            if code and nm and str(code) not in name_pairs:
                name_pairs[str(code)] = str(nm).strip()
    log(f"简称补齐候选={len(name_pairs)}")
    con.execute("CREATE OR REPLACE TABLE name_fill (code VARCHAR, name VARCHAR)")
    if name_pairs:
        con.executemany("INSERT INTO name_fill VALUES (?, ?)", list(name_pairs.items()))

    con.execute(f"""
    CREATE OR REPLACE TABLE stocks AS
    SELECT h.symbol,
           COALESCE(NULLIF(s.Name, ''), nf.name, h.symbol) AS name,
           s.J_start AS list_date,
           COALESCE(s.FreeLtgb, c.ff) AS free_shares,
           COALESCE(s.IsSTGP, '0') AS is_st,
           COALESCE(s.IsQuitGP, '0') AS is_delisted
    FROM hist h
    LEFT JOIN snap s ON s.Symbol = h.symbol
    LEFT JOIN cap_fill c ON c.Symbol = h.symbol
    LEFT JOIN name_fill nf ON nf.code = split_part(h.symbol, '.', 1)
    """)
    n_stock = con.execute("SELECT count(*) FROM stocks").fetchone()[0]
    log(f"主板股票数={n_stock}")

    # ---------- 2. 交易日历位置 ----------
    log("构建交易日历位置表")
    con.execute(f"""
    CREATE OR REPLACE TABLE cal AS
    SELECT row_number() OVER (ORDER BY d) AS pos, d AS dt
    FROM (SELECT DISTINCT CAST(strptime(CAST(TradingDate AS VARCHAR), '%Y%m%d') AS DATE) AS d
          FROM read_parquet('{CAL_FILE}') WHERE IsTradingDay = 1)
    """)

    # ---------- 3. 后复权 / 前复权日线（仅主板） ----------
    log("载入后复权日线")
    con.execute(f"""
    CREATE OR REPLACE TABLE bw AS
    SELECT symbol, CAST(time AS DATE) AS dt,
           "open" AS o, high AS h, low AS l, close AS c, volume AS vol, amount AS amt
    FROM read_parquet('{BW_GLOB}')
    WHERE regexp_matches(symbol, '{MAIN_PREFIX}')
    """)
    log(f"后复权行数={con.execute('SELECT count(*) FROM bw').fetchone()[0]}")

    log("载入前复权日线")
    con.execute(f"""
    CREATE OR REPLACE TABLE fw AS
    SELECT symbol, CAST(time AS DATE) AS dt,
           "open" AS o, high AS h, low AS l, close AS c, volume AS vol, amount AS amt
    FROM read_parquet('{FW_GLOB}')
    WHERE regexp_matches(symbol, '{MAIN_PREFIX}')
    """)

    # ---------- 3b. 涨停历史（未复权自算；ST历史状态不可得，统一主板10%） ----------
    log("载入未复权日线并计算逐日涨停标记")
    con.execute(f"""
    CREATE OR REPLACE TABLE ua AS
    SELECT symbol, CAST(time AS DATE) AS dt, close AS c, volume AS vol
    FROM read_parquet('{UA_GLOB}')
    WHERE regexp_matches(symbol, '{MAIN_PREFIX}')
    """)
    con.execute("""
    CREATE OR REPLACE TABLE ua_lag AS
    SELECT *, lag(c) OVER (PARTITION BY symbol ORDER BY dt) AS prev_c
    FROM ua
    """)
    con.execute("""
    CREATE OR REPLACE TABLE limitup_days AS
    SELECT symbol, dt,
           CASE WHEN vol > 0 AND prev_c IS NOT NULL
                     AND c >= round(prev_c * 1.098, 2) - 0.01
                THEN TRUE ELSE FALSE END AS is_limitup
    FROM ua_lag
    """)

    # ---------- 4. 均线（前后复权按各自收盘价计算） ----------
    MA_N = (5, 10, 20, 30, 60, 120, 250)
    log(f"计算前后复权均线 {MA_N}")
    ma_expr = ", ".join(
        f"avg(c) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN {n-1} PRECEDING AND CURRENT ROW) AS ma{n}"
        for n in MA_N
    )
    con.execute(f"CREATE OR REPLACE TABLE bw_ma AS SELECT *, {ma_expr} FROM bw")
    con.execute(f"CREATE OR REPLACE TABLE fw_ma AS SELECT *, {ma_expr} FROM fw")

    # ---------- 5. max20_gt50 信号（后复权，纯未来20日最高价） ----------
    log("计算 max20_gt50 信号")
    lead_expr = ", ".join(f"lead(h, {i}) OVER w AS lh{i}" for i in range(1, 21))
    max_expr = "greatest(" + ",".join(f"lh{i}" for i in range(1, 21)) + ")"
    con.execute(f"""
    CREATE OR REPLACE TABLE bw_sig AS
    SELECT symbol, dt, o, h, l, c, vol, amt,
           ma5, ma10, ma20, ma30, ma60, ma120, ma250,
           {lead_expr},
           count(h) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 1 FOLLOWING AND 20 FOLLOWING) AS fut_n
    FROM bw_ma
    WINDOW w AS (PARTITION BY symbol ORDER BY dt ROWS BETWEEN UNBOUNDED PRECEDING AND 20 FOLLOWING)
    """)
    con.execute(f"""
    CREATE OR REPLACE TABLE bw_sig2 AS
    SELECT *, CAST(CASE WHEN fut_n = 20 AND {max_expr} / NULLIF(c, 0) > 1.5 THEN 1 ELSE 0 END AS BOOLEAN) AS max20_gt50
    FROM bw_sig
    """)

    # ---------- 6. 自由换手率、5日均、市场排名 ----------
    log("计算自由换手率与排名")
    con.execute(f"""
    CREATE OR REPLACE TABLE bw_turn AS
    SELECT b.*,
           p.pos,
           b.vol / NULLIF(s.free_shares, 0) * 100.0 AS fhsl,
           row_number() OVER (PARTITION BY b.symbol ORDER BY b.dt) AS seq
    FROM bw_sig2 b
    JOIN stocks s ON s.symbol = b.symbol
    JOIN cal p ON p.dt = b.dt
    """)
    con.execute(f"""
    CREATE OR REPLACE TABLE bw_turn2 AS
    SELECT *,
       avg(fhsl) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS fhsl_ma5
    FROM bw_turn
    """)
    con.execute("""
    CREATE OR REPLACE TABLE bw_valid AS
    SELECT *, CASE WHEN seq >= 5 AND fhsl_ma5 IS NOT NULL THEN fhsl_ma5 END AS fhsl_ma5_valid
    FROM bw_turn2
    """)
    con.execute("""
    CREATE OR REPLACE TABLE bw_rank AS
    SELECT *,
      rank_n_raw AS rank_n,
      CAST(CASE WHEN fhsl_ma5_valid IS NULL THEN 0 ELSE rank_total END AS INTEGER) AS rank_total
    FROM (
      SELECT *,
        rank() OVER (PARTITION BY dt ORDER BY fhsl_ma5_valid DESC NULLS LAST) AS rank_n_raw,
        count(fhsl_ma5_valid) OVER (PARTITION BY dt) AS rank_total
      FROM bw_valid
    )
    """)
    con.execute("""
    CREATE OR REPLACE TABLE bw_rank2 AS
    SELECT *, CAST(CASE WHEN fhsl_ma5_valid IS NULL THEN NULL ELSE rank_n END AS INTEGER) AS rank_n_final
    FROM bw_rank
    """)

    # ---------- 7. 亮暗覆盖区间（命中日按<=10交易日合并） ----------
    log("计算亮暗覆盖区间")
    con.execute("""
    CREATE OR REPLACE TABLE hits AS
    SELECT symbol, dt, pos FROM bw_rank2 WHERE max20_gt50
    """)
    con.execute("""
    CREATE OR REPLACE TABLE hits2 AS
    SELECT *, lag(pos) OVER (PARTITION BY symbol ORDER BY pos) AS prev_pos FROM hits
    """)
    con.execute("""
    CREATE OR REPLACE TABLE hits3 AS
    SELECT *,
      sum(CASE WHEN prev_pos IS NULL OR pos - prev_pos > 10 THEN 1 ELSE 0 END)
        OVER (PARTITION BY symbol ORDER BY pos ROWS UNBOUNDED PRECEDING) AS seg
    FROM hits2
    """)
    con.execute("""
    CREATE OR REPLACE TABLE seg_range AS
    SELECT symbol, seg, min(pos) AS lo, max(pos) AS hi
    FROM hits3 GROUP BY symbol, seg
    """)
    con.execute("""
    CREATE OR REPLACE TABLE cover_map AS
    SELECT DISTINCT b.symbol, b.pos
    FROM bw_rank2 b
    JOIN seg_range r ON b.symbol = r.symbol AND b.pos BETWEEN r.lo AND r.hi
    """)
    # 中亮：每个主升段从段首持续到该段最高 high 首次出现的日期（含末次命中后最多20日窗口）。
    # 亮区（cover）优先级更高，写入 zone=2；中亮 zone=1；其余 zone=0。
    log("计算三层次亮暗分区")
    con.execute("""
    CREATE OR REPLACE TABLE seg_window AS
    SELECT r.symbol, r.seg, r.lo, r.hi, b.pos, b.h
    FROM seg_range r
    JOIN bw_rank2 b ON b.symbol = r.symbol AND b.pos BETWEEN r.lo AND r.hi + 20
    """)
    con.execute("""
    CREATE OR REPLACE TABLE seg_peak AS
    SELECT symbol, seg, lo, min(pos) AS peak_pos
    FROM (
      SELECT *, max(h) OVER (PARTITION BY symbol, seg) AS seg_maxh FROM seg_window
    ) t
    WHERE h = seg_maxh
    GROUP BY symbol, seg, lo
    """)
    con.execute("""
    CREATE OR REPLACE TABLE zone_map AS
    SELECT DISTINCT b.symbol, b.pos,
      CASE WHEN m.pos IS NOT NULL THEN 2
           WHEN p.peak_pos IS NOT NULL AND b.pos BETWEEN p.lo AND p.peak_pos THEN 1
           ELSE 0 END AS zone
    FROM bw_rank2 b
    LEFT JOIN cover_map m ON m.symbol = b.symbol AND m.pos = b.pos
    LEFT JOIN seg_peak p ON p.symbol = b.symbol AND b.pos BETWEEN p.lo AND p.peak_pos
    """)
    con.execute("""
    CREATE OR REPLACE TABLE bw_final AS
    SELECT b.symbol, b.dt, b.o AS open, b.h AS high, b.l AS low, b.c AS close,
           b.vol AS volume, b.amt AS amount,
           b.ma5, b.ma10, b.ma20, b.ma30, b.ma60, b.ma120, b.ma250,
           round(b.fhsl, 6) AS fhsl,
           round(b.fhsl_ma5, 6) AS fhsl_ma5,
           b.rank_n_final AS rank_n, b.rank_total,
           b.max20_gt50,
           CASE WHEN m.pos IS NULL THEN FALSE ELSE TRUE END AS cover,
           COALESCE(z.zone, 0) AS zone,
           b.pos
    FROM bw_rank2 b
    LEFT JOIN cover_map m ON m.symbol = b.symbol AND m.pos = b.pos
    LEFT JOIN zone_map z ON z.symbol = b.symbol AND z.pos = b.pos
    """)

    # ---------- 7.1 条件选股派生字段（12 个涨停/龙虎窗口次数 + free_float_mv / fhsl_pct / c70 / c90） ----------
    from filter_fields import build_extras_table, merge_into_bw_final
    build_extras_table(con, log=log)
    merge_into_bw_final(con, write_parquet=False, log=log)

    # ---------- 8. 输出 Parquet 后端数据库 ----------
    log("写出 Parquet")
    con.execute(f"""
    COPY (SELECT * FROM bw_final ORDER BY symbol, dt)
    TO '{DATA / 'daily_bw.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
    COPY (
      SELECT symbol, dt, o AS open, h AS high, l AS low, c AS close,
             vol AS volume, amt AS amount,
             ma5, ma10, ma20, ma30, ma60, ma120, ma250
      FROM fw_ma ORDER BY symbol, dt
    ) TO '{DATA / 'daily_fw.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
    COPY (SELECT * FROM stocks ORDER BY symbol)
    TO '{DATA / 'stocks.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
    COPY (
      SELECT dt, count(*) AS cnt FROM bw_final WHERE max20_gt50 GROUP BY dt ORDER BY dt
    ) TO '{DATA / 'daily_counts.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
    COPY (
      SELECT dt, symbol FROM bw_final WHERE max20_gt50 ORDER BY dt, symbol
    ) TO '{DATA / 'day_hits.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)
    con.execute(f"""
    COPY (SELECT * FROM limitup_days ORDER BY symbol, dt)
    TO '{DATA / 'limitup_days.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    meta = {
        "rows_bw": con.execute("SELECT count(*) FROM bw_final").fetchone()[0],
        "stocks": n_stock,
        "days": con.execute("SELECT count(*) FROM cal").fetchone()[0],
        "hit_days": con.execute("SELECT count(DISTINCT dt) FROM bw_final WHERE max20_gt50").fetchone()[0],
        "hit_pairs": con.execute("SELECT count(*) FROM hits").fetchone()[0],
        "date_min": str(con.execute("SELECT min(dt) FROM bw_final").fetchone()[0]),
        "date_max": str(con.execute("SELECT max(dt) FROM bw_final").fetchone()[0]),
        "caliber": {
            "universe": "主板股票（代码前缀 000/001/002/003/600/601/603/605，含ST/退市）",
            "price": "后复权研究展示；前复权仅用于切换展示；均线(5/10/20/30/60/120/250)按各自收盘价计算",
            "max20_gt50": "max(high[t+1..t+20])/close[t]-1 > 50%，需满20个未来交易日",
            "fhsl": "volume / 自由流通股本(FreeLtgb) * 100，逐日重算；退市股用capital.free_float_shares补齐",
            "fhsl_ma5": "含当日过去5个交易日均值",
            "rank_total": "当日主板有效样本（上市满5日且有5日均换手率）数量",
            "lit": "命中日按交易日间隔<=10合并成区间，区间内所有交易日覆盖(zone=2亮区)；每主升段从段首到段内最高high首次出现日为中亮(zone=1)；其余zone=0暗区。全历史显示，不按D日截断",
            "limitup": "逐日涨停由未复权日线自算：主板统一10%，收盘价>=round(前收*1.098,2)-0.01且成交量>0；ST历史状态不可得按10%处理；窗口按自然日含当日：1月30天/3月90天/6月180天/1年365天/2年730天/3年1095天",
        },
    }
    (DATA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log("完成 meta=" + json.dumps(meta, ensure_ascii=False))
    con.close()


if __name__ == "__main__":
    main()
