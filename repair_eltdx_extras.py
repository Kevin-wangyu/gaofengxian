# -*- coding: utf-8 -*-
"""用两源合并数据重算 eltdx 增量日期的 17 列派生字段，只修补 data/eltdx/daily_bw.parquet。

根因：filter_fields._stream_tasks 原硬编码 build.duckdb，增量构建在 _work.duckdb 中算
bw_extras 时读不到新增日期行，导致 12-21~25 的 17 列全 NULL。本脚本从两源 Parquet
重建最小工作库后调用同一套 build_extras_table，口径与 build_data.py / eltdx_source.apply
完全一致；quantdb 基线 data/*.parquet 只读不写。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eltdx_source as ES
from filter_fields import EXTRA_COLUMNS, build_extras_table

DATA = ES.DATA
INC = ES.source_dir()
EXTRA_COLS = list(EXTRA_COLUMNS[2:])


def main() -> None:
    bm = ES.plan()["base_max_date"]
    c0 = duckdb.connect()
    try:
        factors = ES._overlap_factors(c0, bm)
        bw_list = ES.parquet_list("daily_bw.parquet", "daily_bw.parquet")
        lu_list = ES.parquet_list("limitup_days.parquet", "limitup_days.parquet")
        inc_bw = str(INC / "daily_bw.parquet").replace("'", "''")
        inc_lu = str(INC / "limitup_days.parquet").replace("'", "''")
        stocks_p = str(DATA / "stocks.parquet").replace("'", "''")
        ua_glob = str(ES.quantdb_root() / r"1_kline_data\daily_unadjusted\dt=*\data.parquet").replace("'", "''")
        inc_dates = sorted({r[0] for r in c0.execute(
            f"SELECT DISTINCT strftime(dt,'%Y-%m-%d') FROM read_parquet('{inc_bw}') WHERE dt > DATE '{bm}'"
        ).fetchall()})
        assert inc_dates, "增量无新增日期"

        work = INC / "_repair.duckdb"
        if work.exists():
            work.unlink()
        con = duckdb.connect(str(work))
        try:
            con.execute("SET threads=10")
            con.execute("SET memory_limit='14GB'")
            con.execute("SET preserve_insertion_order=false")
            con.execute(f"""CREATE TABLE bw_final AS
                SELECT symbol, CAST(dt AS DATE) AS dt, low, high, close, fhsl, rank_n, rank_total
                FROM read_parquet({bw_list})""")
            con.execute(f"""CREATE TABLE stocks AS
                SELECT symbol, CAST(free_shares AS BIGINT) AS free_shares
                FROM read_parquet('{stocks_p}')""")
            con.execute(f"""CREATE TABLE limitup_days AS
                SELECT symbol, CAST(dt AS DATE) AS dt, CAST(is_limitup AS BOOLEAN) AS is_limitup
                FROM read_parquet({lu_list}) WHERE is_limitup IS TRUE""")
            # 不复权收盘价：基线取 quantdb ua；增量由 bw.close / hfq 逆推（apply() 中 new_bw = new_ua * hfq）
            con.execute(f"""CREATE TABLE ua AS
                SELECT symbol, CAST(time AS DATE) AS dt, close AS c FROM read_parquet('{ua_glob}')
                WHERE CAST(time AS DATE) >= DATE '{bm}' - INTERVAL 10 DAY
                UNION ALL
                SELECT b.symbol, CAST(b.dt AS DATE) AS dt, b.close / f.hfq AS c
                FROM read_parquet('{inc_bw}') b
                JOIN (SELECT * FROM (VALUES {','.join(f"('{s}', {v[0]})" for s, v in factors.items())})) f(symbol, hfq)
                  ON f.symbol = b.symbol
                WHERE CAST(b.dt AS DATE) > DATE '{bm}'""")
            print(f"修复库就绪：bw_final={con.execute('SELECT count(*) FROM bw_final').fetchone()[0]:,}, "
                  f"ua={con.execute('SELECT count(*) FROM ua').fetchone()[0]:,}, 增量日期={inc_dates}", flush=True)
            build_extras_table(con)
            extras = con.execute(
                f"SELECT * FROM bw_extras WHERE strftime(dt,'%Y-%m-%d') >= '{inc_dates[0]}'"
            ).df()
            need = con.execute(
                f"SELECT count(*) FROM bw_final WHERE strftime(dt,'%Y-%m-%d') >= '{inc_dates[0]}'"
            ).fetchone()[0]
            assert len(extras) == need, f"派生字段行数不足：{len(extras)} != {need}"
            assert not extras[EXTRA_COLS].isna().any().any(), "派生字段仍有 NULL"

            # 只替换增量 Parquet 的 17 列，所有其它列与 quantdb 基线保持原样
            inc_df = pd.read_parquet(INC / "daily_bw.parquet")
            inc_df["_dt"] = pd.to_datetime(inc_df["dt"]).dt.strftime("%Y-%m-%d")
            keys = inc_df[["symbol", "_dt"]].copy()
            ex = extras[["symbol", "dt"] + EXTRA_COLS].copy()
            ex["_dt"] = pd.to_datetime(ex["dt"]).dt.strftime("%Y-%m-%d")
            assert len(keys) == len(keys.drop_duplicates()), "增量键重复"
            for col in EXTRA_COLS:
                inc_df[col] = keys.merge(ex[["symbol", "_dt", col]], on=["symbol", "_dt"], how="left")[col].values
            inc_df = inc_df.drop(columns=["_dt"])
            assert not inc_df[EXTRA_COLS].isna().any().any(), "增量 Parquet 修补后仍有 NULL"
            tmp = INC / "daily_bw.parquet.tmp"
            inc_df.to_parquet(tmp, index=False)
            os.replace(tmp, INC / "daily_bw.parquet")
            print(f"增量修补完成：{len(inc_df):,} 行 × {len(EXTRA_COLS)} 列，日期={inc_dates}", flush=True)
        finally:
            con.close()
            if work.exists():
                work.unlink()
    finally:
        c0.close()


if __name__ == "__main__":
    main()
