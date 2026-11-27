"""h08: on-chain / derivatives-as-signal slow filters on long/flat spot. Default LONG, FLAT when an indicator is in the extreme
(expanding percentile >= p) of its own known history. See experiments/prereg/h08_onchain_funding_liq.md.

Look-ahead control: feature at bar t uses source dates <= t - lag (lag 2 CoinMetrics, 1 for F&G / funding / OI); percentile rank is
EXPANDING (history up to t only); raw series are additionally truncated at df.index[-1]. Liquidations: data-blocked (not used).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h08_onchain_funding_liq", family="onchain_derivs",
    description="Long unless funding/OI/F&G/MVRV/exchange-flow/active-address indicator is in the top of its own history.",
    expected_sign=+1,
    param_grid={"mode": ["fund", "fng", "mvrv", "flow", "addr", "oi"], "p": [0.8, 0.9], "n": [7, 30]},
    assets=["BTC", "ETH"], interval="1d")

LAGS = {"cm": 2, "fng": 1, "fund": 1, "oi": 1}   # days (publication lag, ASSUMPTION documented in prereg)
MIN_OBS = 365
_RAW: dict = {}


def _asset_of(df: pd.DataFrame) -> str:
    a = df.attrs.get("asset")
    if a:
        return a
    from ..data import load_ohlcv
    for cand in ("BTC", "ETH"):
        if cand not in _RAW:
            _RAW[cand] = load_ohlcv(cand, "1d")["close"]
        ref = _RAW[cand]
        t = df.index[-1]
        if t in ref.index and abs(ref.loc[t] - df["close"].iloc[-1]) < 1e-9 * max(1.0, abs(ref.loc[t])):
            return cand
    raise ValueError("cannot identify asset of df (set df.attrs['asset'])")


def _raw(asset: str) -> dict:
    key = ("raw", asset)
    if key not in _RAW:
        from .. import data, onchain
        fund = data.load_funding(asset)
        _RAW[key] = dict(cm=onchain.load_coinmetrics_onchain(asset), fng=onchain.load_fear_greed(),
                         fund=fund.groupby(fund.index.normalize()).mean(), oi=onchain.load_open_interest(asset))
    return _RAW[key]


def _known(s: pd.Series, cal: pd.DatetimeIndex, lag: int) -> pd.Series:
    """Series indexed by the date it refers to -> value known at bar t (date <= t-lag), on calendar `cal`."""
    s = s[~s.index.duplicated()].sort_index()
    return s.reindex(s.index.union(cal)).ffill(limit=3).reindex(cal).shift(lag)


def make_feature(mode: str, n: int, raw: dict, cal: pd.DatetimeIndex) -> pd.Series:
    """Raw indicator f_t (high = 'bad'); uses only source dates <= t - lag."""
    if mode == "fund":
        return _known(raw["fund"], cal, LAGS["fund"]).rolling(n).mean()
    if mode == "fng":
        return _known(raw["fng"], cal, LAGS["fng"]).rolling(n).mean()
    cm = raw["cm"]
    if mode == "mvrv":
        return _known(cm["CapMVRVCur"], cal, LAGS["cm"]).rolling(n).mean()
    if mode == "flow":
        i = _known(cm["FlowInExUSD"], cal, LAGS["cm"]); o = _known(cm["FlowOutExUSD"], cal, LAGS["cm"])
        return (i - o).rolling(n).sum() / (i + o).rolling(n).sum()
    if mode == "addr":
        a = _known(cm["AdrActCnt"], cal, LAGS["cm"])
        return -(a.rolling(n).mean() / a.rolling(365).mean())
    if mode == "oi":
        oi = _known(raw["oi"]["oi_coins"], cal, LAGS["oi"])
        return np.log(oi / oi.shift(n))
    raise ValueError(mode)


def position_from_feature(f: pd.Series, p: float) -> pd.Series:
    """FLAT iff expanding percentile rank (inclusive, causal) >= p; undefined rank -> LONG (filter inactive)."""
    pct = f.expanding(min_periods=MIN_OBS).rank(pct=True)
    flat = (pct >= p).fillna(False)
    return (~flat).astype(float)


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    asset = _asset_of(df)
    end = df.index[-1]
    raw = {k: (v.loc[:end] if hasattr(v, "loc") else v) for k, v in _raw(asset).items()}
    start = min([df.index[0]] + [v.index[0] for v in raw.values() if len(v)])
    cal = pd.date_range(start.normalize(), end, freq="D", tz="UTC")
    f = make_feature(params["mode"], int(params["n"]), raw, cal)
    pos = position_from_feature(f, float(params["p"]))
    return pos.reindex(df.index).fillna(1.0)
