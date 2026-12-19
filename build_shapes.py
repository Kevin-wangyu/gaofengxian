# -*- coding: utf-8 -*-
"""形态相似股预计算（后复权口径，numpy 向量化）。

特征：short=mean(pct5,pct10,pct20,pct30,pct60), atr14=14日TR均值/收盘价*100,
      mid=pct120, long=pct250。
相似度：sim = exp(-0.5 * Σ((a-b)/scale)^2)，scale = 全样本 std（下限1）。
落池：sim >= SIM_THRESHOLD(=0.80)，每个(dt, source)最多 TOP_N(=50) 只，按 sim 降序。
来源仅当日股票池日（day_hits），目标为当日全市场；输出按 (dt,symbol) 查询。
"""
from __future__ import annotations

import json, time
from pathlib import Path
import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

T0 = time.time()
PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
BW = str(DATA / "daily_bw.parquet")
HITS = str(DATA / "day_hits.parquet")
SIM_THRESHOLD = 0.80
TOP_N = 50

def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def main():
    con = duckdb.connect(str(DATA / "build_shapes.duckdb"))
    con.execute("SET threads=8")
    con.execute("SET memory_limit='12GB'")
    con.execute("SET preserve_insertion_order=false")

    log("DuckDB 计算形态特征（后复权）")
    con.execute(f"""
    CREATE OR REPLACE TABLE feat AS
    WITH src AS (
      SELECT symbol, CAST(dt AS DATE) AS dt, CAST(close AS DOUBLE) AS c,
             CAST(high AS DOUBLE) AS h, CAST(low AS DOUBLE) AS l,
             lag(close,5) OVER w AS c5, lag(close,10) OVER w AS c10,
             lag(close,20) OVER w AS c20, lag(close,30) OVER w AS c30,
             lag(close,60) OVER w AS c60, lag(close,120) OVER w AS c120, lag(close,250) OVER w AS c250,
             CASE WHEN lag(close,1) OVER w IS NULL THEN high-low ELSE
               greatest(high-low, abs(high-lag(close,1) OVER w), abs(low-lag(close,1) OVER w)) END AS tr
      FROM read_parquet('{BW}')
      WINDOW w AS (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 250 PRECEDING AND CURRENT ROW)
    ), base AS (
      SELECT *, (c/NULLIF(c5,0)-1)*100 AS p5, (c/NULLIF(c10,0)-1)*100 AS p10,
        (c/NULLIF(c20,0)-1)*100 AS p20, (c/NULLIF(c30,0)-1)*100 AS p30,
        (c/NULLIF(c60,0)-1)*100 AS p60, (c/NULLIF(c120,0)-1)*100 AS p120,
        (c/NULLIF(c250,0)-1)*100 AS p250,
        avg(tr) OVER (PARTITION BY symbol ORDER BY dt ROWS BETWEEN 13 PRECEDING AND CURRENT ROW) AS atr14raw
      FROM src
    )
    SELECT symbol, strftime(dt,'%Y-%m-%d') AS dt,
      (p5+p10+p20+p30+p60)/5.0 AS short_pct,
      CASE WHEN c>0 THEN atr14raw/c*100 END AS atr14,
      p120 AS mid_pct, p250 AS long_pct
    FROM base
    WHERE c5 IS NOT NULL AND c250 IS NOT NULL AND atr14raw IS NOT NULL
    """)
    log(f"特征行数={con.execute('SELECT count(*) FROM feat').fetchone()[0]}")

    con.execute("""
    CREATE OR REPLACE TABLE scale AS
    SELECT greatest(1.0,ss) ss, greatest(1.0,sa) sa, greatest(1.0,sm) sm, greatest(1.0,sl) sl
    FROM (SELECT stddev_samp(short_pct) ss, stddev_samp(atr14) sa,
                 stddev_samp(mid_pct) sm, stddev_samp(long_pct) sl FROM feat)
    """)
    sc = con.execute("SELECT * FROM scale").fetchone()
    scales = np.array(sc, dtype=np.float64)
    log(f"scale short={sc[0]:.2f} atr={sc[1]:.2f} mid={sc[2]:.2f} long={sc[3]:.2f}")

    log("导出 shape_feats.parquet")
    con.execute(f"""
    COPY (SELECT symbol, dt, short_pct AS short, atr14, mid_pct AS mid, long_pct AS long FROM feat)
    TO '{DATA}/shape_feats.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    # numpy 分日向量化：每日候选来源 = 当日股票池 ∩ 有特征股票，目标 = 当日全市场特征
    log("读取特征到内存并分日向量化计算相似股")
    feat_rows = con.execute("SELECT dt, symbol, short_pct, atr14, mid_pct, long_pct FROM feat").fetchall()
    by_day: dict[str, list] = {}
    for dt, sym, s, a, m, l in feat_rows:
        if any(v is None or not np.isfinite(v) for v in (s, a, m, l)):
            continue
        by_day.setdefault(dt, []).append((sym, s, a, m, l))
    log(f"有效交易日数={len(by_day)}")

    hit_days = {r[0] for r in con.execute(
        f"SELECT DISTINCT strftime(CAST(dt AS DATE),'%Y-%m-%d') FROM read_parquet('{HITS}')").fetchall()}
    log(f"股票池日数={len(hit_days)}")

    out_dts, out_srcs, out_others, out_dists, out_sims = [], [], [], [], []
    done = 0
    for dt in sorted(hit_days):
        rows = by_day.get(dt)
        if not rows:
            continue
        syms = [r[0] for r in rows]
        X = np.asarray([[r[1], r[2], r[3], r[4]] for r in rows], dtype=np.float64) / scales
        idx = {s:i for i,s in enumerate(syms)}
        # 当日股票池 ∩ 有特征
        srcs = con.execute(
            f"SELECT DISTINCT symbol FROM read_parquet('{HITS}') WHERE CAST(dt AS DATE)=CAST(? AS DATE)", [dt]
        ).fetchall()
        src_idx = [idx[s[0]] for s in srcs if s[0] in idx]
        for si in src_idx:
            d2 = np.sum((X - X[si])**2, axis=1)
            d2[si] = np.inf
            sims = np.exp(-0.5*d2)
            cand = np.where(sims >= SIM_THRESHOLD)[0]
            if cand.size == 0:
                continue
            # topN by d2 then symbol (用符号二级排序保证稳定)
            order = sorted(cand.tolist(), key=lambda j: (d2[j], syms[j]))[:TOP_N]
            for j in order:
                out_dts.append(dt); out_srcs.append(syms[si]); out_others.append(syms[j])
                out_dists.append(float(np.sqrt(d2[j]))); out_sims.append(float(sims[j]))
        done += 1
        if done % 500 == 0:
            log(f"处理日 {done}/{len(hit_days)}，累计对数={len(out_sims)}")

    log(f"写出 shape_pairs.parquet，总对数={len(out_sims)}")
    table = pa.table({
        "dt": pa.array(out_dts, pa.string()),
        "symbol": pa.array(out_srcs, pa.string()),
        "other": pa.array(out_others, pa.string()),
        "dist": pa.array(out_dists, pa.float64()),
        "sim": pa.array(out_sims, pa.float64()),
    })
    pq.write_table(table, str(DATA / "shape_pairs.parquet"), compression="zstd")
    meta = {"sim_threshold": SIM_THRESHOLD, "top_n": TOP_N,
            "scale": {"short": float(sc[0]), "atr14": float(sc[1]), "mid": float(sc[2]), "long": float(sc[3])},
            "definition": "short=mean(pct5,pct10,pct20,pct30,pct60); atr14=mean(TR14)/close*100; mid=pct120; long=pct250; sim=exp(-0.5*sum(((a-b)/scale)^2))"}
    (DATA / "shape_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log("完成")


if __name__ == "__main__":
    main()
