"""h05_orderbook_imbalance: signed taker-volume imbalance (PROXY for order-book imbalance), long/flat, BTC/ETH hourly.
Prereg: experiments/prereg/h05_orderbook_imbalance.md. Historical L2/L1 spot book data is not obtainable (see prereg Part A),
so the tested quantity is bar-level net taker flow: delta = 2*taker_buy_base - volume.

OFI_n(t) = sum_n delta / sum_n volume;  z = (OFI_n - mean720)/std720 (ddof=1, window includes t).
flow: trigger when z > k; contra: trigger when z < -k. Position 1 for `hold` bars from the decision bar. Causal: rows <= t only.
"""
from __future__ import annotations

import pandas as pd

from . import Hypothesis

Z_WINDOW = 720

HYPOTHESIS = Hypothesis(
    id="h05_orderbook_imbalance", family="orderflow",
    description="Long-only hourly signed taker-volume imbalance (order-book-imbalance proxy), flow vs contra, BTC/ETH.",
    expected_sign=+1,
    param_grid={"model": ["flow", "contra"], "n": [6, 24], "k": [0.0, 1.0], "hold": [6, 24]},
    assets=["BTC", "ETH"], interval="1h")


def imbalance(df: pd.DataFrame, n: int) -> pd.Series:
    delta = 2.0 * df["taker_buy_base"] - df["volume"]
    return delta.rolling(n).sum() / df["volume"].rolling(n).sum()


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    m, n, k, hold = params["model"], int(params["n"]), float(params["k"]), int(params["hold"])
    ofi = imbalance(df, n)
    z = (ofi - ofi.rolling(Z_WINDOW).mean()) / ofi.rolling(Z_WINDOW).std(ddof=1)
    if m == "flow":
        trig = z > k
    elif m == "contra":
        trig = z < -k
    else:
        raise ValueError(f"unknown model {m!r}")
    w = trig.astype(float).rolling(hold, min_periods=1).max()
    return w.fillna(0.0).rename("w")
