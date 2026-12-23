# -*- coding: utf-8 -*-
"""性能基线/复测脚本：覆盖全站 API，输出逐端点耗时（秒，wall clock），可 before/after 对比。"""
import json
import statistics
import sys
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8765"
DT = "2026-12-16"
SYM = "000001.SZ"

CASES = [
    ("meta", f"/api/meta"),
    ("counts", f"/api/counts"),
    ("trade_dates", f"/api/trade_dates"),
    ("stocks", f"/api/stocks"),
    ("search", "/api/search?q=%E5%B9%B3%E5%AE%89"),
    ("stock_info", f"/api/stock-info?symbol={SYM}"),
    ("day_hits", f"/api/day_hits?dt={DT}"),
    ("similar", f"/api/similar?dt={DT}&symbol={SYM}"),
    ("watchlist_pool", f"/api/watchlist/pool?dt={DT}&symbols={SYM},600519.SH,002594.SZ"),
    ("sim_pool", f"/api/sim/pool?dt={DT}&mode=lhb"),
    ("build_status", "/api/build/status"),
    ("lhb_meta", "/api/lhb/meta"),
    ("lhb_day", f"/api/lhb/day?dt={DT}"),
    ("lhb_days", f"/api/lhb/days?symbol={SYM}"),
    ("lhb_stock", f"/api/lhb/stock?symbol={SYM}&dt={DT}"),
    ("mainline_meta", "/api/mainline/meta"),
    ("mainline_day", f"/api/mainline/day?dt={DT}"),
    ("limitup", f"/api/limitup?symbol={SYM}&dt={DT}"),
    ("limitups", f"/api/limitups?symbol={SYM}&dt={DT}"),
    ("stock_day_bw", f"/api/stock?symbol={SYM}&anchor={DT}&period=day&adj=backward"),
    ("stock_day_fw", f"/api/stock?symbol={SYM}&anchor={DT}&period=day&adj=forward"),
    ("stock_week_bw", f"/api/stock?symbol={SYM}&anchor={DT}&period=week&adj=backward"),
    ("stock_week_fw", f"/api/stock?symbol={SYM}&anchor={DT}&period=week&adj=forward"),
    ("stock_month_bw", f"/api/stock?symbol={SYM}&anchor={DT}&period=month&adj=backward"),
    ("stock_month_fw", f"/api/stock?symbol={SYM}&anchor={DT}&period=month&adj=forward"),
]

REPEATS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
label = sys.argv[1] if len(sys.argv) > 1 else "run"


def call(url):
    t0 = time.perf_counter()
    with urllib.request.urlopen(BASE + url, timeout=180) as r:
        body = r.read()
    return time.perf_counter() - t0, len(body)


results = {}
for name, url in CASES:
    times = []
    sizes = []
    for i in range(REPEATS):
        dt, sz = call(url)
        times.append(dt)
        sizes.append(sz)
    results[name] = {"first": round(times[0], 4), "median": round(statistics.median(times), 4),
                     "min": round(min(times), 4), "bytes": sizes[-1]}

out = Path(__file__).resolve().parent / "artifacts" / f"perf_{label}.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"=== {label} (repeats={REPEATS}) ===")
for k, v in sorted(results.items(), key=lambda kv: -kv[1]["median"]):
    print(f"{k:18s} first={v['first']:7.3f}s median={v['median']:7.3f}s min={v['min']:7.3f}s bytes={v['bytes']}")
print(f"TOTAL median={sum(v['median'] for v in results.values()):.3f}s -> {out}")
