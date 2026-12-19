# -*- coding: utf-8 -*-
"""龙虎榜数据构建：扫描 lhb-scraper/lhb_data 的按日 JSON，幂等重建 data/lhb.parquet。

与 build_data.py（quantdb）完全同构：读原始 JSON → 列式 parquet → app.py 建 VIEW。
抓取端（lhb_scraper.py）用 manifest.jsonl 做断点续传增量抓取；
本脚本只做幂等重建，重复运行结果一致，可安全地挂在"龙虎榜增量更新"按钮后。

字段：day(日期) / code(6位) / name / chg(涨跌%) / net(净额) / buy / sell /
      turn(换手%) / reason(上榜原因) / span(统计跨度) / buy_seats / sell_seats(JSON)。
席位对象字段：n(席位名)/b(买入)/s(卖出)/yz(是否游资标志)/g(游资名)/yz_name(归一化的游资名)。
yz_name 以源数据 g 字段是否非空为准（yz 标志与游资名并不完全对应，如北向资金/拉萨天团 yz=0 但有游资名）。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import duckdb

PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
# 龙虎榜原始数据源（与投研系统平级的 lhb-scraper 项目）；支持设置页切换路径（环境变量注入）
SRC = Path(os.environ.get("GFX_SRC_LHB") or (PROJ.parent / "lhb-scraper" / "lhb_data"))
OUT = DATA / "lhb.parquet"


def build() -> dict:
    if not SRC.exists():
        raise SystemExit(f"龙虎榜数据目录不存在：{SRC}")
    files = sorted(SRC.glob("????-??-??.json"))
    if not files:
        raise SystemExit(f"目录下无按日 JSON：{SRC}")

    rows: list[tuple] = []
    bad = 0
    for fp in files:
        day = fp.stem
        try:
            with fp.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            bad += 1
            continue
        if not isinstance(data, list):
            continue
        for rec in data:
            if not isinstance(rec, dict):
                continue
            code = str(rec.get("code") or "").strip()
            if not code:
                continue
            seats = rec.get("seats") or {}
            rows.append((
                day, code, str(rec.get("name") or ""),
                _num(rec.get("chg")), _num(rec.get("net")),
                _num(rec.get("buy")), _num(rec.get("sell")),
                _num(rec.get("turn")), str(rec.get("reason") or ""),
                _int(rec.get("span")),
                json.dumps(_norm_seats(seats.get("buy") or []), ensure_ascii=False),
                json.dumps(_norm_seats(seats.get("sell") or []), ensure_ascii=False),
            ))

    if not rows:
        raise SystemExit("未解析出任何龙虎榜记录")

    DATA.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".parquet.tmp")
    if tmp.exists():
        tmp.unlink()
    con = duckdb.connect(":memory:")
    con.execute("SET threads=4")
    con.execute("""CREATE TABLE lhb (
        day DATE, code VARCHAR, name VARCHAR, chg DOUBLE, net DOUBLE,
        buy DOUBLE, sell DOUBLE, turn DOUBLE, reason VARCHAR, span INTEGER,
        buy_seats VARCHAR, sell_seats VARCHAR)""")
    con.executemany("INSERT INTO lhb VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.execute(f"COPY lhb TO '{str(tmp).replace(chr(39), chr(39)*2)}' (FORMAT PARQUET)")
    con.close()
    tmp.replace(OUT)

    days = len({r[0] for r in rows})
    codes = len({r[1] for r in rows})
    return {"files": len(files), "rows": len(rows), "days": days, "codes": codes, "bad": bad}


def _norm_seats(arr):
    """席位对象归一化：为每条席位补 yz_name（游资名，以 g 非空为准），保留原有全部字段。"""
    out = []
    for s in arr or []:
        if not isinstance(s, dict):
            out.append(s)
            continue
        d = dict(s)
        g = d.get("g")
        d["yz_name"] = str(g).strip() if g is not None and str(g).strip() else ""
        out.append(d)
    return out


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _int(v):
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    r = build()
    print(f"[LHB] 解析 {r['files']} 个 JSON → {r['rows']} 行 / {r['days']} 交易日 / {r['codes']} 只股票（坏文件 {r['bad']}）")
    print(f"[LHB] 输出 {OUT}")
    sys.exit(0)
