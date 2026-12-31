# -*- coding: utf-8 -*-
"""模拟交易训练：档案、持仓、交易记录、每日净值的本地持久化。

数据全部落在 projects/gaofengxian/data/sim_trade/，每档一个 JSON 状态文件，
索引 JSON 只保存档案元信息。原子写入，重启后可恢复。
不改 parquet 数据口径，行情只从既有日线 parquet 读取。
"""
from __future__ import annotations

import json
import math
import os
import threading
import uuid
from datetime import date, datetime
from pathlib import Path

import duckdb

import eltdx_source as ES

PROJ = Path(__file__).resolve().parent
DATA = PROJ / "data"
TRADE_DIR = DATA / "sim_trade"
INDEX_FILE = TRADE_DIR / "profiles.json"
LOCK = threading.RLock()

COMMISSION_RATE = 1e-4          # 固定撮合手续费万分之一（与印花税独立）
DIAMOND_STEP = 0.5              # 单股累计收益每超过 50% 得 1 枚钻石
PROFIT_KEEP = 0.0               # 卖出利润留存比例，默认 0（不做留存）
CLEARED_KEEP_DAYS = 30          # 清仓股票在“持仓股”池中的灰色保留自然日数（含清仓当日）


# ---------- 基础 I/O ----------
def _ensure():
    TRADE_DIR.mkdir(parents=True, exist_ok=True)


def _atomic_write(path: Path, payload):
    _ensure()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _load_index() -> list[dict]:
    _ensure()
    if not INDEX_FILE.exists():
        return []
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_index(items: list[dict]):
    _atomic_write(INDEX_FILE, items)


def _profile_file(pid: str) -> Path:
    return TRADE_DIR / f"{pid}.json"


def _save_profile(pid: str, payload: dict):
    payload["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _atomic_write(_profile_file(pid), payload)


def _positions(s: dict) -> dict:
    """多持仓字典：symbol -> {symbol,name,quantity,cost,last_price}。"""
    return s.setdefault("positions", {})


def _today_buys(s: dict) -> dict:
    """T+1 当日买入锁：symbol -> 当日买入股数。"""
    return s.setdefault("today_buys", {})


def _sync_compat(s: dict):
    """让旧字段 position / today_buy 跟随多持仓，兼容既有前端与验证脚本。"""
    positions = _positions(s)
    first = next((p for p in positions.values() if int(p.get("quantity", 0) or 0) > 0), None)
    s["position"] = first
    s["today_buy"] = int(_today_buys(s).get(first.get("symbol"), 0)) if first else 0


def _normalize(s: dict) -> dict:
    """旧单持仓档案升级：position -> positions，today_buy -> today_buys。"""
    if "positions" not in s:
        old = s.get("position")
        s["positions"] = {old["symbol"]: dict(old)} if old and int(old.get("quantity", 0) or 0) > 0 else {}
    if "today_buys" not in s:
        qty = int(s.get("today_buy", 0) or 0)
        first = next(iter(_positions(s).values()), None)
        s["today_buys"] = {first["symbol"]: qty} if first and qty > 0 else {}
    _sync_compat(s)
    return s


def _load_profile(pid: str) -> dict | None:
    p = _profile_file(pid)
    if not p.exists():
        return None
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if "positions" not in s or "today_buys" not in s:
        s = _normalize(s)
        _save_profile(pid, s)  # 迁移只做一次，之后按多持仓结构读写
    else:
        _sync_compat(s)
    return s


def _new_id() -> str:
    return "p-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]


# ---------- 行情 / 交易日 ----------
_DUCK_CACHE: dict = {"key": None, "con": None}


def _master_duck() -> duckdb.DuckDBPyConnection:
    """复用按数据文件 mtime 失效的内存 DuckDB 主连接，避免每次请求重建 VIEW。

    第71轮多源适配：与 app.py 统一走 ES.parquet_list（quantdb 基线只读优先 +
    eltdx 增量补尾），否则 /api/sim/pool 与交易日历仍停在全量基线最大日期。
    """
    bw = DATA / "daily_bw.parquet"
    lhb = DATA / "lhb.parquet"
    inc = tuple(sorted((f.name, f.stat().st_mtime_ns) for f in ES.source_dir().glob("*.parquet")))
    key = (bw.stat().st_mtime_ns if bw.exists() else 0,
           lhb.stat().st_mtime_ns if lhb.exists() else 0,
           ES.source_dir().stat().st_mtime_ns if ES.source_dir().exists() else 0,
           inc)
    if _DUCK_CACHE["key"] == key and _DUCK_CACHE["con"] is not None:
        return _DUCK_CACHE["con"]
    c = duckdb.connect(":memory:")
    c.execute("SET threads=2")
    for name, src in [
        ("daily_bw_view", ES.parquet_list("daily_bw.parquet", "daily_bw.parquet")),
        # 交易与后台价格口径统一用前复权；K线显示模式不再影响成交价/盈亏/收益。
        ("daily_fw_view", ES.parquet_list("daily_fw.parquet", "daily_fw.parquet")),
        ("daily_counts_view", ES.parquet_list("daily_counts.parquet", "daily_counts.parquet")),
        ("stocks_view", ES.parquet_list("stocks.parquet")),
    ]:
        c.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet({src})")
    if lhb.exists():
        c.execute(f"CREATE VIEW lhb_view AS SELECT * FROM read_parquet('{str(lhb).replace(chr(39), chr(39)*2)}')")
    old = _DUCK_CACHE["con"]
    _DUCK_CACHE.update({"key": key, "con": c})
    if old is not None:
        try:
            old.close()
        except Exception:
            pass
    return c


def _duck() -> duckdb.DuckDBPyConnection:
    """对外返回主连接的轻量 cursor（共享 VIEW）；调用方 close() 不影响主连接复用。"""
    return _master_duck().cursor()


def invalidate_views() -> None:
    """增量更新落地后强制重建 VIEW 与交易日历缓存（与 app.py 的 reset_connections 配套）。"""
    with LOCK:
        old = _DUCK_CACHE["con"]
        _DUCK_CACHE.update({"key": None, "con": None})
        _TRADING_DATES_CACHE.update({"key": None, "dates": None})
        if old is not None:
            try:
                old.close()
            except Exception:
                pass


_TRADING_DATES_CACHE: dict = {"key": None, "dates": None}


def trading_dates() -> list[str]:
    c = _master_duck()
    if _TRADING_DATES_CACHE["key"] == _DUCK_CACHE["key"] and _TRADING_DATES_CACHE["dates"] is not None:
        return _TRADING_DATES_CACHE["dates"]
    with LOCK:
        dates = [r[0] for r in c.execute(
            "SELECT DISTINCT strftime(dt,'%Y-%m-%d') FROM daily_bw_view ORDER BY dt"
        ).fetchall()]
    _TRADING_DATES_CACHE.update({"key": _DUCK_CACHE["key"], "dates": dates})
    return dates


def next_trade_date(dt: str) -> str | None:
    """严格晚于 dt 的第一个交易日；dt 本身不是交易日（如模拟档位起始日）也能推进。"""
    for d in trading_dates():
        if d > dt:
            return d
    return None


def prev_trade_date(dt: str) -> str | None:
    """严格早于 dt 的最后一个交易日；dt 不是交易日时同样可用。"""
    prev = None
    for d in trading_dates():
        if d < dt:
            prev = d
        else:
            break
    return prev


def close_price(symbol: str, dt: str) -> float | None:
    return day_prices(symbol, dt)[0]


def day_prices(symbol: str, dt: str) -> tuple[float | None, float | None, float | None]:
    """交易口径（前复权）的当日 (收盘价, 最低价, 最高价)。"""
    with LOCK:
        c = _master_duck()
        r = c.execute(
            "SELECT close, low, high FROM daily_fw_view WHERE symbol=? AND dt=CAST(? AS DATE)",
            [symbol, dt],
        ).fetchone()
        if not r:
            return None, None, None
        return tuple(float(v) if v is not None else None for v in r)


def _close_map(symbols: set[str], start: str, end: str) -> dict[tuple[str, str], float]:
    if not symbols or start > end:
        return {}
    with LOCK:
        c = _master_duck()
        vals = ",".join("?" for _ in symbols)
        rows = c.execute(
            f"SELECT symbol, strftime(dt,'%Y-%m-%d'), close FROM daily_fw_view "
            f"WHERE symbol IN ({vals}) AND dt BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)",
            list(symbols) + [start, end],
        ).fetchall()
        return {(r[0], r[1]): float(r[2]) for r in rows if r[2] is not None}


# ---------- 档案 ----------
def create_profile(name: str, initial_cash: float, stamp_rate: float, start_date: str) -> dict:
    name = str(name or "").strip()
    if not name:
        raise ValueError("账户名称不能为空")
    initial_cash = float(initial_cash)
    if not math.isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("初始资金必须大于 0")
    stamp_rate = float(stamp_rate or 0)
    if stamp_rate < 0 or stamp_rate > 0.05:
        raise ValueError("印花税需在 0 ~ 5% 之间")
    dates = trading_dates()
    if not dates:
        raise RuntimeError("交易日历为空")
    if start_date < dates[0] or start_date > dates[-1]:
        raise ValueError(f"起始日期需在 {dates[0]} ~ {dates[-1]} 之间")
    pid = _new_id()
    meta = {
        "id": pid, "name": name, "initial_cash": initial_cash,
        "stamp_rate": stamp_rate, "start_date": start_date,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    state = {
        "id": pid, "cash": initial_cash, "positions": {}, "today_buys": {},
        "position": None,  # 兼容字段：指向第一只持仓，由 _sync_compat 维护
        "trades": [], "stock_stats": {}, "diamonds": 0,
        "last_date": start_date, "today_buy": 0,  # 兼容字段：第一只持仓的当日买入量
        "cleared": {},  # 已清仓股票：symbol -> {symbol,name,cleared_date}；重新买回即移除
    }
    with LOCK:
        items = _load_index()
        items.append(meta)
        _save_index(items)
        _save_profile(pid, state)
    return meta


def list_profiles() -> list[dict]:
    with LOCK:
        items = _load_index()
        out = []
        for m in items:
            s = _load_profile(m["id"])
            if not s:
                continue
            asset = total_asset(m, s)
            out.append({**m, "asset": round(asset, 2),
                        "return_pct": round((asset / m["initial_cash"] - 1) * 100, 2),
                        "diamonds": s.get("diamonds", 0),
                        "last_date": s.get("last_date", m["start_date"])})
        return out


def delete_profile(pid: str) -> bool:
    with LOCK:
        items = _load_index()
        items = [x for x in items if x["id"] != pid]
        _save_index(items)
        f = _profile_file(pid)
        if f.exists():
            f.unlink()
        return True


def get_profile(pid: str) -> dict:
    with LOCK:
        meta = next((m for m in _load_index() if m["id"] == pid), None)
        if not meta:
            raise KeyError("档案不存在")
        s = _load_profile(pid)
        if not s:
            raise KeyError("档案状态丢失")
        return {**meta, **s, "asset": total_asset(meta, s),
                "return_pct": round((total_asset(meta, s) / meta["initial_cash"] - 1) * 100, 2)}


def _meta(pid: str) -> dict:
    with LOCK:
        m = next((x for x in _load_index() if x["id"] == pid), None)
        if not m:
            raise KeyError("档案不存在")
        return m


def _position_view(pos: dict | None, today_buy: int, price: float | None) -> dict | None:
    if not pos or pos.get("quantity", 0) <= 0:
        return None
    qty = int(pos["quantity"])
    return {
        "symbol": pos["symbol"], "name": pos.get("name", ""),
        "quantity": qty, "available": max(0, qty - int(today_buy or 0)),
        "cost": round(float(pos.get("cost", 0)), 4),
        "amount": round(qty * (price or pos.get("last_price") or pos.get("cost", 0)), 2),
        "cost_amount": round(qty * float(pos.get("cost", 0)), 2),
        "profit": round(qty * ((price or pos.get("last_price") or pos.get("cost", 0)) - float(pos.get("cost", 0))), 2),
        "profit_pct": round(((price or pos.get("last_price") or pos.get("cost", 0)) / float(pos.get("cost", 1)) - 1) * 100, 2),
        "last_price": price or pos.get("last_price"),
    }


def _positions_view(s: dict) -> list[dict]:
    """全部持仓视图，按代码排序，供独立持仓面板与看板使用。"""
    buys = _today_buys(s)
    out = []
    for pos in _positions(s).values():
        if int(pos.get("quantity", 0) or 0) <= 0:
            continue
        v = _position_view(pos, buys.get(pos["symbol"], 0), pos.get("last_price"))
        if v:
            out.append(v)
    return sorted(out, key=lambda v: v["symbol"])


def total_asset(meta: dict, state: dict) -> float:
    total = float(state.get("cash", 0))
    for pos in _positions(state).values():
        qty = int(pos.get("quantity", 0) or 0)
        if qty <= 0:
            continue
        total += qty * float(pos.get("last_price") or pos.get("cost") or 0)
    return total


def profile_snapshot(pid: str, dt: str | None = None) -> dict:
    p = get_profile(pid)
    s = _load_profile(pid)
    last = s.get("last_date", p["start_date"])
    date = dt or last
    positions = _positions(s)
    marks = {}
    for pos in positions.values():
        price = close_price(pos["symbol"], date)
        # 只在查询的是当前最后交易日时更新估值，历史日期查询不覆盖最新价。
        if price is not None and date >= last:
            pos["last_price"] = price
            marks[pos["symbol"]] = price
    before_diamonds = s.get("diamonds", 0)
    s["diamonds"] = max(int(before_diamonds), _recalc_diamonds(
        s.setdefault("stock_stats", {}), positions, marks
    ))
    _sync_compat(s)
    asset = total_asset(p, s)
    _save_profile(pid, s)
    first = s.get("position")
    return {
        **p, "dt": date, "cash": round(s["cash"], 2),
        "positions": _positions_view(s),
        "position": _position_view(first, s.get("today_buy", 0), first.get("last_price") if first else None),
        "diamonds": s.get("diamonds", 0),
        "asset": round(asset, 2),
        "return_pct": round((asset / p["initial_cash"] - 1) * 100, 2),
        "trades": s.get("trades", []),
    }


def advance_date(pid: str, dt: str) -> dict:
    """推进模拟日期：解锁全部 T+1 持仓，不产生交易；同步估值与钻石。"""
    with LOCK:
        meta = _meta(pid)
        s = _load_profile(pid)
        if not s:
            raise KeyError("档案状态丢失")
        if dt not in trading_dates():
            raise ValueError("非交易日")
        if dt < meta["start_date"]:
            raise ValueError("早于起始日期")
        if dt < s.get("last_date", meta["start_date"]):
            raise ValueError("不能回到过去交易日")
        if dt > s.get("last_date", meta["start_date"]):
            s["last_date"] = dt
            _today_buys(s).clear()
            marks = {}
            for pos in _positions(s).values():
                price = close_price(pos["symbol"], dt)
                if price is not None:
                    pos["last_price"] = price
                    marks[pos["symbol"]] = price
            before = int(s.get("diamonds", 0))
            s["diamonds"] = max(before, _recalc_diamonds(
                s.setdefault("stock_stats", {}), _positions(s), marks
            ))
            _sync_compat(s)
            _save_profile(pid, s)
        return {"ok": True, "date": dt, "diamonds": s.get("diamonds", 0)}


# ---------- 交易 ----------
def _recalc_diamonds(stats: dict, positions=None, prices: dict | None = None) -> int:
    """每只股票累计收益（已实现 + 当前持仓浮盈）每超过 50% 得 1 枚钻石。

    多股持仓逐只计算；每只股票的已得钻石数保存在 stock_stats[symbol]['diamond_units']，
    只增不减：股价回落不会收回已获得的钻石。
    """
    pos_map = {}
    if positions:
        vals = positions.values() if isinstance(positions, dict) else positions
        for p in vals:
            if int(p.get("quantity", 0) or 0) > 0:
                pos_map[p.get("symbol")] = p
    prices = prices or {}
    total = 0
    for sym, st in stats.items():
        cost = float(st.get("buy_cost", 0) or 0)
        profit = float(st.get("realized", 0) or 0)
        pos = pos_map.get(sym)
        if pos:
            mark = prices.get(sym)
            if mark is None:
                mark = pos.get("last_price")
            if mark is None:
                mark = pos.get("cost")
            profit += int(pos.get("quantity", 0)) * (float(mark or 0) - float(pos.get("cost", 0) or 0))
        units = 0
        if cost > 0 and profit > 0:
            units = int(profit / cost // DIAMOND_STEP)
        prev = int(st.get("diamond_units", 0) or 0)
        st["diamond_units"] = max(prev, units)
        total += st["diamond_units"]
    return total


def place_order(pid: str, dt: str, side: str, symbol: str, name: str,
                quantity: int, price: float) -> dict:
    side = str(side).lower()
    if side not in ("buy", "sell"):
        raise ValueError("交易方向只能是 buy 或 sell")
    qty = int(quantity)
    if qty <= 0 or qty % 100 != 0:
        raise ValueError("成交量必须为 100 的整数倍（1 手 = 100 股）")
    if price is not None:
        price = float(price)
        if not math.isfinite(price) or price <= 0:
            raise ValueError("成交价必须大于 0")
    with LOCK:
        meta = _meta(pid)
        s = _load_profile(pid)
        if not s:
            raise KeyError("档案状态丢失")
        dates = trading_dates()
        if dt not in dates:
            raise ValueError("非交易日")
        if dt < meta["start_date"]:
            raise ValueError("早于起始日期")
        if dt < s.get("last_date", meta["start_date"]):
            raise ValueError("不能回到过去交易日交易")
        if dt > s.get("last_date", meta["start_date"]):
            # 推进到新交易日：全部持仓 T+1 解锁
            _today_buys(s).clear()
            s["today_buy"] = 0
            s["last_date"] = dt
        close, low, high = day_prices(symbol, dt)
        if close is None:
            raise ValueError("该日无此股票行情")
        if price is None:
            price = close  # 未指定成交价时沿用收盘价（兼容既有调用）
        else:
            # 第82轮：自定成交价必须在当日最低价与最高价之间，其他范围无效。
            tol = 1e-4
            if low is None or high is None or price < low - tol or price > high + tol:
                rng = f"{low:.3f} ~ {high:.3f}" if low is not None and high is not None else "无当日行情"
                raise ValueError(f"成交价须在当日最低价与最高价之间（{rng}）")
            price = min(high, max(low, price))

        amount = qty * price
        fee = amount * meta.get("stamp_rate", 0) + amount * COMMISSION_RATE
        positions = _positions(s)
        buys = _today_buys(s)
        stats = s.setdefault("stock_stats", {})
        st = stats.setdefault(symbol, {"buy_qty": 0, "buy_cost": 0.0, "sell_qty": 0, "realized": 0.0})
        realized = 0.0

        if side == "buy":
            need = amount + fee
            if s["cash"] + 1e-6 < need:
                raise ValueError(f"资金不足：需要 {need:.2f} 元，可用 {s['cash']:.2f} 元")
            pos = positions.get(symbol)
            if pos:
                old_cost = float(pos.get("cost", 0)) * int(pos["quantity"])
                pos["cost"] = (old_cost + need) / (int(pos["quantity"]) + qty)
                pos["quantity"] = int(pos["quantity"]) + qty
                pos["name"] = name or pos.get("name", "")
            else:
                pos = {
                    "symbol": symbol, "name": name or "", "quantity": qty,
                    "cost": need / qty, "last_price": price,
                }
                positions[symbol] = pos
            s["cash"] -= need
            # 重新买回已清仓股票：取消灰色保留记录，下一次清仓时重新起算 30 日
            s.get("cleared", {}).pop(symbol, None)
            buys[symbol] = int(buys.get(symbol, 0)) + qty
            st["buy_qty"] += qty
            st["buy_cost"] += need
        else:
            pos = positions.get(symbol)
            if not pos:
                raise ValueError("没有该股票持仓")
            available = int(pos["quantity"]) - int(buys.get(symbol, 0))
            if qty > available:
                raise ValueError(f"可卖数量不足（T+1）：可卖 {available} 股，请求 {qty} 股")
            cost_basis = float(pos.get("cost", 0)) * qty
            realized = amount - fee - cost_basis
            s["cash"] += amount - fee
            pos["quantity"] = int(pos["quantity"]) - qty
            if pos["quantity"] == 0:
                # 清仓：记录清仓日，供“持仓股”池灰色保留 30 日；同日重新买回会移除该记录
                s.setdefault("cleared", {})[symbol] = {
                    "symbol": symbol,
                    "name": name or pos.get("name", ""),
                    "cleared_date": dt,
                }
                positions.pop(symbol, None)
                buys.pop(symbol, None)
            st["sell_qty"] += qty
            st["realized"] += realized

        # 本次成交的股票按成交价重新估值；其它持仓沿用已有估值。
        if symbol in positions:
            positions[symbol]["last_price"] = price
        before = int(s.get("diamonds", 0))
        s["diamonds"] = max(before, _recalc_diamonds(stats, positions, {symbol: price}))
        _sync_compat(s)
        earned = s["diamonds"] - before
        trade = {
            "id": uuid.uuid4().hex[:10], "date": dt, "side": side,
            "symbol": symbol, "name": name or "", "quantity": qty,
            "price": round(price, 4), "amount": round(amount, 2),
            "fee": round(fee, 2), "stamp_tax": round(qty * price * meta.get("stamp_rate", 0), 2),
            "commission": round(qty * price * COMMISSION_RATE, 2),
            "cash_after": round(s["cash"], 2),
            "realized_pnl": round(realized, 2) if side == "sell" else None,
            "diamonds_earned": earned,
        }
        s.setdefault("trades", []).append(trade)
        _save_profile(pid, s)
        return trade


# ---------- 每日净值 / 收益展示 ----------
def daily_series(pid: str) -> list[dict]:
    meta = _meta(pid)
    s = _load_profile(pid)
    if not s:
        raise KeyError("档案状态丢失")
    dates = [d for d in trading_dates() if meta["start_date"] <= d <= s.get("last_date", meta["start_date"])]
    trades = s.get("trades", [])
    symbols = {t["symbol"] for t in trades}
    prices = _close_map(symbols, dates[0] if dates else meta["start_date"], dates[-1] if dates else meta["start_date"])

    cash = float(meta["initial_cash"])
    holdings: dict[str, dict] = {}  # 多股组合：symbol -> {symbol,name,quantity,cost}
    out = []
    ti = 0
    first_buy_date = next((t["date"] for t in trades if t["side"] == "buy"), None)
    for d in dates:
        # 当日先成交，再按收盘价逐股估值
        while ti < len(trades) and trades[ti]["date"] == d:
            t = trades[ti]
            ti += 1
            sym = t["symbol"]
            if t["side"] == "buy":
                cash -= float(t["amount"]) + float(t["fee"])
                h = holdings.setdefault(sym, {"symbol": sym, "name": t.get("name", ""),
                                              "quantity": 0, "cost": 0.0})
                h["name"] = t.get("name") or h["name"]
                total_cost = h["cost"] * h["quantity"] + float(t["amount"]) + float(t["fee"])
                h["quantity"] += int(t["quantity"])
                h["cost"] = total_cost / h["quantity"] if h["quantity"] else 0
            else:
                cash += float(t["amount"]) - float(t["fee"])
                h = holdings.get(sym)
                if h:
                    h["quantity"] = max(0, h["quantity"] - int(t["quantity"]))
                    if h["quantity"] == 0:
                        holdings.pop(sym, None)
        stock_value = 0.0
        total_qty = 0
        hlist = []
        for sym, h in holdings.items():
            p = prices.get((sym, d))
            if p is None and h["quantity"]:
                p = h["cost"]
            val = h["quantity"] * (p or 0)
            stock_value += val
            total_qty += h["quantity"]
            hlist.append({
                "symbol": sym, "name": h["name"], "quantity": h["quantity"],
                "cost": round(h["cost"], 4), "price": round(p, 4) if p else None,
                "holding_amount": round(val, 2),
                "profit": round(h["quantity"] * ((p or h["cost"]) - h["cost"]), 2),
            })
        asset = cash + stock_value
        first = hlist[0] if hlist else {}
        out.append({
            "date": d, "cash": round(cash, 2), "asset": round(asset, 2),
            "profit": round(asset - meta["initial_cash"], 2),
            "profit_pct": round((asset / meta["initial_cash"] - 1) * 100, 2),
            "position_pct": round(stock_value / asset * 100, 2) if asset else 0,
            # 以下四个字段保留单股语义，兼容既有看板与验证脚本
            "symbol": first.get("symbol"), "name": first.get("name", ""),
            "quantity": total_qty, "price": first.get("price"),
            "holding_amount": round(stock_value, 2),
            "cost": first.get("cost", 0),
            "holdings": hlist,  # 多股逐日组合快照
            "buys": [t for t in trades if t["date"] == d and t["side"] == "buy"],
            "sells": [t for t in trades if t["date"] == d and t["side"] == "sell"],
            "first_buy": first_buy_date == d,
        })
    return out


# ---------- 条件股池 ----------
_STOCKS_BY6_CACHE: dict = {"key": None, "data": None}
_DAY_FHSL_CACHE: dict = {"key": None, "cap": 24, "data": {}}
_LHB_DAY_CACHE: dict = {"key": None, "cap": 24, "data": {}}


def _lhb_day_rows(dt: str):
    """按日缓存龙虎榜行，避免每次切换股池重复扫 39MB lhb.parquet。"""
    c = _master_duck()
    cache = _LHB_DAY_CACHE
    if cache["key"] != _DUCK_CACHE["key"]:
        cache["data"].clear()
        cache["key"] = _DUCK_CACHE["key"]
    key = str(dt)[:10]
    if key in cache["data"]:
        return cache["data"][key]
    out = c.execute(
        "SELECT code, name, chg, net, buy_seats, sell_seats FROM lhb_view WHERE day=CAST(? AS DATE)",
        [key],
    ).fetchall()
    if len(cache["data"]) >= cache["cap"]:
        cache["data"].pop(next(iter(cache["data"])))
    cache["data"][key] = out
    return out


def _stocks_by6() -> dict[str, tuple[str, str]]:
    """六位代码 → (完整symbol, 名称) 一次加载，替代逐条 LIKE 查询。"""
    c = _master_duck()
    if _STOCKS_BY6_CACHE["key"] == _DUCK_CACHE["key"] and _STOCKS_BY6_CACHE["data"] is not None:
        return _STOCKS_BY6_CACHE["data"]
    rows_ = c.execute("SELECT symbol, name FROM stocks_view").fetchall()
    out = {}
    for sym, name in rows_:
        out.setdefault(str(sym).split(".")[0], (sym, name))
    _STOCKS_BY6_CACHE.update({"key": _DUCK_CACHE["key"], "data": out})
    return out


def _day_fhsl(dt: str) -> dict[str, float | None]:
    """某交易日全市场换手率一次加载并按日缓存，供各股池模式复用。"""
    c = _master_duck()
    cache = _DAY_FHSL_CACHE
    if cache["key"] != _DUCK_CACHE["key"]:
        cache["data"].clear()
        cache["key"] = _DUCK_CACHE["key"]
    key = str(dt)[:10]
    if key in cache["data"]:
        return cache["data"][key]
    out = {r[0]: r[1] for r in c.execute(
        "SELECT symbol, fhsl FROM daily_bw_view WHERE dt=CAST(? AS DATE)", [key]
    ).fetchall()}
    if len(cache["data"]) >= cache["cap"]:
        cache["data"].pop(next(iter(cache["data"])))
    cache["data"][key] = out
    return out


def filter_pool(dt: str, mode: str, profile_id: str | None = None) -> list[dict]:
    mode = str(mode or "all")
    with LOCK:
        if mode == "holdings":
            # 持仓股池：当前持仓（非灰）+ 清仓后保留 30 自然日的灰色股票。
            # 只随持仓变化，不随当日择股股池 / 日期变化；重新买回会移除灰色记录，下次清仓重新起算。
            if not profile_id:
                raise ValueError("持仓股模式需要 profile_id")
            _meta(profile_id)  # 校验档案存在，不存在抛 KeyError
            s = _load_profile(profile_id)
            if not s:
                raise KeyError("档案状态丢失")
            try:
                anchor = date.fromisoformat(str(dt)[:10])
            except Exception:
                raise ValueError("日期格式错误，需 YYYY-MM-DD")
            held_syms = set()
            recs = []
            for pos in _positions(s).values():
                if int(pos.get("quantity", 0) or 0) > 0:
                    held_syms.add(pos["symbol"])
                    recs.append({"symbol": pos["symbol"], "name": pos.get("name", ""),
                                 "cleared": False, "cleared_date": None})
            for rec in sorted((s.get("cleared") or {}).values(),
                              key=lambda r: str(r.get("cleared_date") or ""), reverse=True):
                sym = rec.get("symbol") or ""
                if not sym or sym in held_syms:
                    continue
                try:
                    delta = (anchor - date.fromisoformat(str(rec.get("cleared_date") or "")[:10])).days
                except Exception:
                    continue
                if 0 <= delta <= CLEARED_KEEP_DAYS:
                    recs.append({"symbol": sym, "name": rec.get("name", ""),
                                 "cleared": True, "cleared_date": rec.get("cleared_date")})
            by6 = _stocks_by6()
            fhsl = _day_fhsl(dt)
            out = []
            for it in recs:
                meta = by6.get(str(it["symbol"]).split(".")[0])
                stock_name = meta[1] if meta else None
                name = it.get("name") or (str(stock_name) if stock_name else it["symbol"])
                out.append({
                    "symbol": it["symbol"], "name": name,
                    "fhsl": fhsl.get(it["symbol"]),
                    "cleared": bool(it["cleared"]),
                    "cleared_date": it["cleared_date"],
                    "reason": "已清仓" if it["cleared"] else "持仓",
                })
            return out
        c = _master_duck()
        if mode == "all":
            # 当日全部主板股票：只读口径，去掉 limitup 的 max20_gt50 过滤。
            rows_ = c.execute(
                "SELECT b.symbol, s.name, b.fhsl FROM daily_bw_view b "
                "LEFT JOIN stocks_view s ON s.symbol=b.symbol "
                "WHERE b.dt=CAST(? AS DATE) "
                "ORDER BY b.fhsl DESC NULLS LAST, b.symbol",
                [dt],
            ).fetchall()
            return [{"symbol": r[0], "name": r[1], "fhsl": r[2], "reason": "当日全部"} for r in rows_]
        if mode in ("lhb", "yz"):
            rows_ = _lhb_day_rows(dt)
            seen = set()
            cand = []
            for r in rows_:
                code = str(r[0] or "")
                if not code or code in seen:
                    continue
                if mode == "yz":
                    hit = False
                    for col in (r[4], r[5]):
                        try:
                            seats = json.loads(col or "[]")
                        except Exception:
                            seats = []
                        if any(int(s.get("yz") or 0) == 1 or str(s.get("g") or "").strip() for s in seats):
                            hit = True
                            break
                    if not hit:
                        continue
                cand.append(r)
                seen.add(code)
            # 批量取代码→完整symbol/名称与当日换手率，替代每条记录一次 LIKE + JOIN 全表扫描。
            by6 = _stocks_by6()
            fhsl = _day_fhsl(dt)
            out = []
            for r in cand:
                code = str(r[0])
                meta = by6.get(code)
                if not meta:
                    continue
                sym_name = str(meta[1] or "")
                if not sym_name or sym_name == str(meta[0]) or sym_name == code:
                    sym_name = str(r[1] or sym_name or meta[0])
                out.append({
                    "symbol": meta[0], "symbol6": code,
                    "name": sym_name, "chg": r[2], "net": r[3],
                    "fhsl": fhsl.get(meta[0]), "reason": "游资榜" if mode == "yz" else "龙虎榜",
                })
            if mode == "yz":
                # 仅游资榜按净买入额（元）降序；NULL 最后，稳定排序保留同值原顺序。
                out.sort(key=lambda x: (x["net"] is None, -(x["net"] or 0)))
            return out
        if mode == "limitup":
            rows_ = c.execute(
                "SELECT b.symbol, s.name, b.fhsl FROM daily_bw_view b "
                "LEFT JOIN stocks_view s ON s.symbol=b.symbol "
                "WHERE b.dt=CAST(? AS DATE) AND b.max20_gt50 ORDER BY b.fhsl DESC NULLS LAST",
                [dt],
            ).fetchall()
            return [{"symbol": r[0], "name": r[1], "fhsl": r[2], "reason": "涨停/强势"} for r in rows_]
        raise ValueError("未知筛选模式")
