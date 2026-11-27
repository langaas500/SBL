"""h06: volume vs price divergence (accumulation surge, OBV divergence, CLV-weighted money flow). Long/flat. Causal."""
import numpy as np
import pandas as pd
from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h06_volume_price_divergence", family="volume_divergence",
    description="Long after volume signals not yet reflected in price (surge w/o move, OBV divergence, CMF>0); OHLCV only.",
    expected_sign=+1, param_grid={"mode": ["accum", "obvdiv", "cmf"], "n": [20, 50], "h": [1, 10]},
    assets=["BTC", "ETH"], interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    mode, n, h = params["mode"], int(params["n"]), int(params["h"])
    c, v = df["close"], df["volume"]
    ret = c.pct_change()
    if mode == "accum":
        s = (v >= 2.0 * v.rolling(n).mean()) & (ret.abs() <= 0.5 * ret.rolling(n).std())
        valid = v.rolling(n).mean().notna() & ret.rolling(n).std().notna()
    elif mode == "obvdiv":
        obv = (np.sign(c.diff()) * v).fillna(0.0).cumsum()
        s = ((obv - obv.shift(n)) > 0) & ((c / c.shift(n) - 1.0) <= 0)
        valid = obv.shift(n).notna() & c.shift(n).notna()
    elif mode == "cmf":
        rng = (df["high"] - df["low"]).replace(0.0, np.nan)
        clv = (((c - df["low"]) - (df["high"] - c)) / rng).fillna(0.0)
        cmf = (clv * v).rolling(n).sum() / v.rolling(n).sum()
        s = cmf > 0
        valid = cmf.notna()
    else:
        raise ValueError(mode)
    trig = (s & valid).astype(float)
    return trig.rolling(h, min_periods=1).max().fillna(0.0)
