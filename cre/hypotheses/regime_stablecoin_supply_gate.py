"""regime_stablecoin_supply_gate: hold BTC/ETH only when lagged W-day growth of USDT+USDC supply is positive.
Prereg: experiments/prereg/regime_stablecoin_supply_gate.md. Source: data/onchain/defillama/stablecoins coin_1_USDT, coin_2_USDC
(`totalCirculatingUSD`, revised vintage, not point-in-time -> LAG = 2 days, fixed, not in grid).
Look-ahead control: weight at bar t uses supply dated <= t - LAG; the raw series is truncated at df.index[-1]."""
from __future__ import annotations

import pandas as pd

from . import Hypothesis
from .. import ROOT

HYPOTHESIS = Hypothesis(
    id="regime_stablecoin_supply_gate", family="explore",
    description="Long/flat BTC/ETH gated by sign of lagged 30d/60d growth of aggregate USDT+USDC circulating supply.",
    expected_sign=+1, param_grid={"w": [30, 60]}, assets=["BTC", "ETH"], interval="1d")

LAG = 2
FFILL_LIMIT = 3
_DIR = ROOT / "data" / "onchain" / "defillama" / "stablecoins"
_CACHE: dict = {}


def load_supply() -> pd.Series:
    """Aggregate USDT+USDC circulating USD, daily UTC index of the date the value refers to (USDC = 0 before its first record)."""
    if "s" not in _CACHE:
        parts = []
        for f in ("coin_1_USDT.parquet", "coin_2_USDC.parquet"):
            d = pd.read_parquet(_DIR / f)["totalCirculatingUSD"].astype(float)
            d.index = pd.DatetimeIndex(d.index).tz_convert("UTC").normalize()
            parts.append(d[~d.index.duplicated()].sort_index())
        idx = parts[0].index.union(parts[1].index)
        usdt = parts[0].reindex(idx)
        usdc = parts[1].reindex(idx)
        usdc = usdc.where(idx >= parts[1].index[0], 0.0)      # not yet launched -> 0
        _CACHE["s"] = (usdt + usdc.ffill(limit=FFILL_LIMIT)).where(usdt.notna())
    return _CACHE["s"]


def gate_from_supply(supply: pd.Series, cal: pd.DatetimeIndex, w: int, lag: int = LAG) -> pd.Series:
    s = supply[supply.index <= cal[-1]]                      # never see beyond the last bar
    s = s[~s.index.duplicated()].sort_index()
    k = s.reindex(s.index.union(cal)).ffill(limit=FFILL_LIMIT).reindex(cal).shift(lag)   # value dated t-lag known at t
    g = k / k.shift(w) - 1.0
    return (g > 0).astype(float).where(g.notna(), 0.0)


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    return gate_from_supply(load_supply(), df.index, int(params["w"]))
