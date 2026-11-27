"""h01_trend: long/flat trend following on BTC/ETH (daily). Prereg: experiments/prereg/h01_trend.md.

Models (n = slow window in bars, fast = n//4): sma / ema crossover, Donchian breakout (exit on n//2 low), EWMAC with vol scaling.
All signals are causal: value at t uses rows <= t only (rolling/ewm windows, shift(1) for the breakout channel).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h01_trend", family="trend",
    description="Long/flat SMA/EMA crossover, Donchian breakout and vol-scaled EWMAC on BTC/ETH daily bars.",
    expected_sign=+1,
    param_grid={"model": ["sma", "ema", "donchian", "ewmac"], "n": [10, 20, 50, 100, 200]},
    assets=["BTC", "ETH"], interval="1d")

VOL_TARGET = 0.5          # annualised, fixed (not in grid)
VOL_SPAN_DAYS = 32


def _bars_per_day(idx: pd.DatetimeIndex) -> int:
    if len(idx) < 2:
        return 1
    step = pd.Series(idx).diff().dropna().median()
    return max(1, int(round(pd.Timedelta(days=1) / step)))


def _donchian(df: pd.DataFrame, n: int) -> pd.Series:
    up = df["high"].rolling(n).max().shift(1).values
    lo = df["low"].rolling(max(1, n // 2)).min().shift(1).values
    c = df["close"].values
    out = np.zeros(len(c)); state = 0.0
    for i in range(len(c)):
        if np.isfinite(up[i]) and c[i] > up[i]:
            state = 1.0
        elif np.isfinite(lo[i]) and c[i] < lo[i]:
            state = 0.0
        out[i] = state
    return pd.Series(out, index=df.index)


def trend_signal(df: pd.DataFrame, params: dict) -> pd.Series:
    model, n = params["model"], int(params["n"])
    f = max(1, n // 4)
    c = df["close"]
    if model == "sma":
        s = (c.rolling(f).mean() > c.rolling(n).mean()).astype(float)
        s[c.rolling(n).mean().isna()] = 0.0
    elif model == "ema":
        ef, es = c.ewm(span=f, adjust=False).mean(), c.ewm(span=n, adjust=False).mean()
        s = (ef > es).astype(float)
        s.iloc[: n - 1] = 0.0          # warm-up: flat until n bars seen
    elif model == "donchian":
        s = _donchian(df, n)
    elif model == "ewmac":
        bpd = _bars_per_day(df.index)
        ef, es = c.ewm(span=f, adjust=False).mean(), c.ewm(span=n, adjust=False).mean()
        sig = c.pct_change().ewm(span=VOL_SPAN_DAYS * bpd, min_periods=VOL_SPAN_DAYS * bpd // 2).std()
        fc = (ef - es) / (c * sig)
        lev = (VOL_TARGET / (sig * np.sqrt(365.0 * bpd))).clip(upper=1.0)
        s = (fc / 2.0).clip(0.0, 1.0) * lev
        s = s.fillna(0.0)
        s.iloc[: n - 1] = 0.0
    else:
        raise ValueError(model)
    return s.clip(0.0, 1.0)


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    return trend_signal(df, params)
