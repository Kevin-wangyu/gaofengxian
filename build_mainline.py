# -*- coding: utf-8 -*-
"""总龙头（mainline）数据构建：扫描 mainline-scraper/mainline_data 的按月 JSON，
幂等重建 data/mainline.parquet；与 build_lhb.py / build_data.py 同构。

只取 timeline（date/emotion/temperature/overall_leader），matrix（题材涨停家数）
按要求不接入。overall_leader.code 在源数据里恒为 null，置顶靠 name 匹配股票池，
故这里同时保留 leader_name / leader_raw / leader_boards。

增量判断依赖 mainline_state.json 记录「最后一个月文件」的 mtime/size：
月度文件会被逐日重写，只有持久化指纹才能判断当月是否追加了新数据。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb

PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
# 总龙头源目录：支持设置页切换路径（环境变量注入），缺省沿用 mainline-scraper/mainline_data
SRC = Path(os.environ.get("GFX_SRC_MAINLINE") or (PROJ.parent / "mainline-scraper" / "mainline_data"))
OUT = DATA / "mainline.parquet"
STATE = DATA / "mainline_state.json"


def scan_source() -> dict:
    """扫描源目录的按月 JSON，返回月份指纹。"""
    if not SRC.exists():
        return {"files": {}, "last_month": None, "last_mtime": 0.0, "last_size": 0}
    files = {}
    for fp in sorted(SRC.glob("????-??.json")):
        try:
            st = fp.stat()
            files[fp.stem] = {"mtime": st.st_mtime, "size": st.st_size}
        except OSError:
            pass
    last_month = max(files) if files else None
    last = files.get(last_month, {}) if last_month else {}
    return {
        "files": files,
        "last_month": last_month,
        "last_mtime": last.get("mtime", 0.0),
        "last_size": last.get("size", 0),
        "path": str(SRC),
    }


def _int(v):
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def build() -> dict:
    cur = scan_source()
    if not cur["files"]:
        raise SystemExit(f"目录下无按月 JSON：{SRC}")

    rows: list[tuple] = []
    bad = 0
    months = sorted(cur["files"])
    for month in months:
        fp = SRC / f"{month}.json"
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            bad += 1
            continue
        for item in (data.get("timeline") or []):
            if not isinstance(item, dict):
                continue
            dt = item.get("date")
            if not dt:
                continue
            ol = item.get("overall_leader") or {}
            rows.append((
                str(dt), month,
                str(item.get("emotion") or ""),
                _int(item.get("temperature")),
                str(ol.get("name") or ""),
                str(ol.get("code") or "") or None,
                str(ol.get("raw") or ""),
                _int(ol.get("boards")),
            ))

    if not rows:
        raise SystemExit("未解析出任何总龙头 timeline 记录")

    DATA.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".parquet.tmp")
    if tmp.exists():
        tmp.unlink()
    con = duckdb.connect(":memory:")
    con.execute("SET threads=4")
    con.execute("""CREATE TABLE mainline (
        day DATE, month VARCHAR, emotion VARCHAR, temperature INTEGER,
        leader_name VARCHAR, leader_code VARCHAR, leader_raw VARCHAR, leader_boards INTEGER)""")
    con.executemany("INSERT INTO mainline VALUES (?,?,?,?,?,?,?,?)", rows)
    p = str(tmp).replace("'", "''")
    con.execute(f"COPY mainline TO '{p}' (FORMAT PARQUET)")
    con.close()
    tmp.replace(OUT)

    STATE.write_text(json.dumps({
        "last_month": cur["last_month"],
        "last_mtime": cur["last_mtime"],
        "last_size": cur["last_size"],
        "files": cur["files"],
        "path": cur.get("path"),
        "built_at": __import__("datetime").date.today().isoformat(),
    }, ensure_ascii=False), encoding="utf-8")

    days = len({r[0] for r in rows})
    with_leader = sum(1 for r in rows if r[4])
    return {"months": len(months), "rows": len(rows), "days": days,
            "with_leader": with_leader, "bad": bad, "last_month": cur["last_month"]}


if __name__ == "__main__":
    r = build()
    print(f"[MAINLINE] 解析 {r['months']} 个月 → {r['rows']} 行 / {r['days']} 个日期 / "
          f"{r['with_leader']} 条有总龙头（坏文件 {r['bad']}），最后月 {r['last_month']}")
    print(f"[MAINLINE] 输出 {OUT}")
