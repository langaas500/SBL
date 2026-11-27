"""h03_mean_reversion: short-horizon mean reversion, long/flat, BTC/ETH daily. Prereg: experiments/prereg/h03_mean_reversion.md.

Models (n = lookback in bars, k = threshold; all stateful rules start flat; rows <= t only):
  rsi       Wilder RSI(n); enter RSI < 40-10k, exit RSI > 50
  zscore    z of ln(close) vs rolling mean/std (ddof=1, window n); enter z < -k, exit z >= 0
  bollinger enter close < mean_n - k*std_n, exit close > mean_n + k*std_n (price level)
  ou        zscore entry gated by OU half-life (AR(1) on ln close over 8n bars) <= 2n; exit z >= 0
Companions `h03_mean_reversion_1h` and `h03_intraday_momrev` reuse this module's signal functions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h03_mean_reversion", family="mean_reversion",
    description="Long/flat RSI / z-score / Bollinger / OU-half-life dip buying on BTC/ETH daily bars.",
    expected_sign=+1,
    param_grid={"model": ["rsi", "zscore", "bollinger", "ou"], "n": [5, 10, 20], "k": [1, 2]},
    assets=["BTC", "ETH"], interval="1d")


def _state_machine(enter: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """Start flat; go long on `enter` (when flat), go flat on `exit_` (when long). NaN comparisons are already False."""
    out = np.zeros(len(enter)); s = 0.0
    for i in range(len(enter)):
        if s == 0.0:
            if enter[i]:
                s = 1.0
        elif exit_[i]:
            s = 0.0
        out[i] = s
    return out


def wilder_rsi(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0.0).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0.0)).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi[(dn == 0.0) & (up > 0.0)] = 100.0
    return rsi


def zscore(x: pd.Series, n: int) -> pd.Series:
    sd = x.rolling(n).std(ddof=1)
    return (x - x.rolling(n).mean()) / sd.replace(0.0, np.nan)


def ou_half_life(x: pd.Series, window: int) -> pd.Series:
    """Rolling AR(1) slope phi of x_t on x_{t-1} (OLS with intercept); HL = -ln2/ln(phi) if 0<phi<1 else NaN."""
    xl = x.shift(1)
    phi = x.rolling(window).cov(xl) / xl.rolling(window).var()
    ok = (phi > 0.0) & (phi < 1.0)
    hl = pd.Series(np.nan, index=x.index)
    hl[ok] = -np.log(2.0) / np.log(phi[ok])
    return hl


def mr_signal(df: pd.DataFrame, params: dict) -> pd.Series:
    m, n, k = params["model"], int(params["n"]), float(params["k"])
    c = df["close"]
    if m == "rsi":
        r = wilder_rsi(c, n).values
        enter, exit_ = r < (40.0 - 10.0 * k), r > 50.0
    elif m == "zscore":
        z = zscore(np.log(c), n).values
        enter, exit_ = z < -k, z >= 0.0
    elif m == "bollinger":
        mu, sd = c.rolling(n).mean(), c.rolling(n).std(ddof=1)
        enter, exit_ = (c < mu - k * sd).values, (c > mu + k * sd).values
    elif m == "ou":
        x = np.log(c)
        z = zscore(x, n).values
        hl = ou_half_life(x, 8 * n).values
        enter, exit_ = (z < -k) & (hl <= 2 * n), z >= 0.0
    else:
        raise ValueError(f"unknown model {m!r}")
    enter = np.where(np.isnan(enter.astype(float)), False, enter).astype(bool)
    return pd.Series(_state_machine(enter, np.asarray(exit_, dtype=bool)), index=df.index, name="w")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    return mr_signal(df, params)
