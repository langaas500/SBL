"""h07_stat_arb_rotation: long-only alt-vs-BTC ratio mean reversion (ETH, SOL, XRP legs). Prereg: experiments/prereg/h07_stat_arb_rotation.md.

The alt leg is held when the spread x = ln(alt) - beta*ln(BTC) is cheap (z < -k) until z >= 0; otherwise flat (cash). No shorts.
  ratio  beta = 1
  coint  beta_t = rolling OLS slope of ln(alt) on ln(BTC) over L = 4n bars; entry also needs AR(1) half-life of the spread
         over the same L bars to be <= 2n (phi in (0,1)).
Partner (BTC) data are aligned to the alt's own index (reindex, no fill), so rows after the evaluated split's end are never used and
only rows <= t enter the value at t. All statistics are trailing rolling windows (vectorised closed forms for the moving-beta spread).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h07_stat_arb_rotation", family="stat_arb",
    description="Long-only alt/BTC log-ratio mean reversion (ratio z-score, optional rolling-beta + half-life gate), alt leg vs cash.",
    expected_sign=+1,
    param_grid={"mode": ["ratio", "coint"], "n": [20, 60, 120], "k": [1, 2]},
    assets=["ETH", "SOL", "XRP"], interval="1d")


def _default_partner(index: pd.DatetimeIndex) -> pd.Series:
    from ..data import load_ohlcv
    return load_ohlcv("BTC", "1d")["close"]


PARTNER_LOADER = _default_partner      # tests replace this; must return a close series (any index; it is reindexed)


def _roll(s: pd.Series, n: int):
    return s.rolling(n)


def spread_stats(la: pd.Series, lb: pd.Series, n: int, mode: str):
    """Return (z, half_life) of x = la - beta*lb. Windows are trailing and include t. half_life is NaN for mode 'ratio' (unused)."""
    if mode == "ratio":
        x = la - lb
        sd = x.rolling(n).std(ddof=1)
        z = (x - x.rolling(n).mean()) / sd.replace(0.0, np.nan)
        return z, pd.Series(np.nan, index=la.index)
    L = 4 * n
    beta = la.rolling(L).cov(lb) / lb.rolling(L).var()
    # window-n z of x_s = la_s - beta_t*lb_s (beta_t fixed across the window) via closed-form rolling moments
    m = la.rolling(n).mean() - beta * lb.rolling(n).mean()
    var = la.rolling(n).var() + beta ** 2 * lb.rolling(n).var() - 2 * beta * la.rolling(n).cov(lb)
    sd = np.sqrt(var.clip(lower=0.0))
    x_t = la - beta * lb
    z = (x_t - m) / sd.replace(0.0, np.nan)
    # AR(1) slope of x_s on x_{s-1} over L bars, again with beta_t fixed across the window
    la1, lb1 = la.shift(1), lb.shift(1)
    c_aa, c_bb = la.rolling(L).cov(la1), lb.rolling(L).cov(lb1)
    c_ab, c_ba = la.rolling(L).cov(lb1), lb.rolling(L).cov(la1)
    num = c_aa - beta * (c_ab + c_ba) + beta ** 2 * c_bb
    den = la1.rolling(L).var() - 2 * beta * la1.rolling(L).cov(lb1) + beta ** 2 * lb1.rolling(L).var()
    phi = num / den.replace(0.0, np.nan)
    hl = pd.Series(np.nan, index=la.index)
    ok = (phi > 0.0) & (phi < 1.0)
    hl[ok] = -np.log(2.0) / np.log(phi[ok])
    return z, hl


def _state_machine(enter: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    out = np.zeros(len(enter)); s = 0.0
    for i in range(len(enter)):
        if s == 0.0:
            if enter[i]:
                s = 1.0
        elif exit_[i]:
            s = 0.0
        out[i] = s
    return out


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    mode, n, k = params["mode"], int(params["n"]), float(params["k"])
    btc = PARTNER_LOADER(df.index).reindex(df.index)          # no fill: a missing partner bar -> NaN -> no entry
    la, lb = np.log(df["close"]), np.log(btc)
    z, hl = spread_stats(la, lb, n, mode)
    zv = z.values
    enter = zv < -k
    if mode == "coint":
        enter = enter & (hl.values <= 2 * n)
    enter = np.where(np.isnan(zv), False, enter).astype(bool)
    exit_ = np.where(np.isnan(zv), False, zv >= 0.0).astype(bool)
    return pd.Series(_state_machine(enter, exit_), index=df.index, name="w")
