# -*- coding: utf-8 -*-
import datetime
import numpy as np, pandas as pd
from rqalpha.const import MARKET, INSTRUMENT_TYPE, TRADING_CALENDAR_TYPE
from rqalpha.interface import AbstractDataSource
from rqalpha.model.instrument import Instrument
from rqalpha.environment import Environment
from rqalpha.utils.config import default_config
import rqalpha

d = pd.read_parquet("data/daily_bw.parquet", columns=["symbol","dt","open","high","low","close","volume","amount"])
d["dt"] = pd.to_datetime(d.dt).dt.strftime("%Y-%m-%d")
DAYS = sorted(d.dt.unique().tolist())
SYMS = sorted(d.symbol.unique().tolist())[:50]
d = d[d.symbol.isin(SYMS)]
d["dti"] = pd.to_datetime(d.dt)
by_sym = {s: g.sort_values("dti").reset_index(drop=True) for s, g in d.groupby("symbol")}
INST = {s: Instrument({"order_book_id": s, "symbol": s, "type": INSTRUMENT_TYPE.CS,
                       "listed_date": "2010-01-01", "de_listed_date": "2030-12-31",
                       "round_lot": 100, "board_type": "MAIN_BOARD"}, market=MARKET.CN) for s in SYMS}

class DS(AbstractDataSource):
    def get_instruments(self, id_or_syms=None, types=None):
        if id_or_syms is None: return list(INST.values())
        return [INST[s] for s in id_or_syms if s in INST]
    def get_trading_calendars(self):
        return {TRADING_CALENDAR_TYPE.CN_STOCK: pd.DatetimeIndex(pd.to_datetime(DAYS))}
    def get_yield_curve(self, start_date, end_date, tenor=None): return None
    def get_dividend(self, instrument): return None
    def get_split(self, instrument): return None
    def available_data_range(self, frequency):
        return datetime.date(2016,1,4), datetime.date(2026,12,18)
    def is_suspended(self, order_book_id, dates): return [False]*len(dates)
    def is_st_stock(self, order_book_id, dates): return [False]*len(dates)
    def get_bar(self, instrument, dt, frequency):
        g = by_sym.get(instrument.order_book_id)
        if g is None: print("NO G", instrument.order_book_id, dt, flush=True); return None
        row = g[g.dt == pd.Timestamp(dt).strftime("%Y-%m-%d")]
        if row.empty: return None
        r = row.iloc[0]
        return {"datetime": dt, "open": r.open, "high": r.high, "low": r.low, "close": r.close, "last": r.close, "volume": r.volume, "total_turnover": r.amount, "limit_up": r.close*1.1, "limit_down": r.close*0.9}
    def history_bars(self, instrument, bar_count, frequency, fields, dt, skip_suspended=True, include_now=False, adjust_type="pre", adjust_orig=None):
        g = by_sym.get(instrument.order_book_id)
        if g is None: return None
        sub = g[g.dt <= pd.Timestamp(dt).strftime("%Y-%m-%d")]
        if bar_count is not None: sub = sub.tail(bar_count)
        f = ["datetime","open","high","low","close","volume","total_turnover"] if fields is None or fields == "*" else (fields if isinstance(fields, list) else [fields])
        arr = np.zeros(len(sub), dtype=[(x, "f8" if x != "datetime" else "i8") for x in f])
        for x in f:
            if x == "datetime": arr[x] = sub.dti.astype("int64")//10**9
            elif x == "total_turnover": arr[x] = sub.amount.values
            elif x in sub.columns: arr[x] = sub[x].values
        return arr
    def get_open_auction_bar(self, instrument, dt): return self.get_bar(instrument, dt, "1d")
    def get_open_auction_volume(self, instrument, dt): return 0.0

_orig_init = Environment.__init__
def _patched(self, *a, **k):
    _orig_init(self, *a, **k)
    self.set_data_source(DS())
Environment.__init__ = _patched

conf = {
    "base": {
        "start_date": "2022-08-26", "end_date": "2022-08-30",
        "frequency": "1d", "accounts": {"STOCK": 50000.0},
        "commission_multiplier": 0.01, "tax_multiplier": 1.0,
        "slippage": 0, "data_bundle_path": ".", "margin_multiplier": 1,
    },
    "mod": {
        "sys_simulation": {"enabled": True, "signal": False, "price_limit": True},
        "sys_accounts": {"enabled": True, "stock_position_model": "historical"},
        "sys_analyser": {"enabled": True},
    },
}
code = '''
from rqalpha.environment import Environment
def init(context): context.count=0
def handle_bar(context, bar_dict):
    context.count += 1
    if context.count == 1:
        e = Environment.get_instance()
        print("DEBUG bar", e.get_bar("000001.SZ"), "last", e.data_proxy.get_last_price("000001.SZ"), "dictkeys", list(bar_dict.keys())[:3], flush=True)
        order_shares("000001.SZ", 100)
'''
print("RUN START", flush=True)
rqalpha.run(conf, source_code=code)
print("RUN OK", flush=True)
