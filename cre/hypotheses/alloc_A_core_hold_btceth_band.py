"""alloc_A_core_hold_btceth_band: passive BTC/ETH core hold with monthly DCA entry (no timing).
Prereg: experiments/prereg/alloc_A_core_hold_btceth_band.md. Family 'explore' so DSR uses the honest total trial count.

Signal uses ONLY the index (calendar), never prices: target weight at t = min(1, k_t / N) where k_t = 1 + number of
calendar-month rollovers seen in df.index[:t+1]. Causal by construction; no external series, so no publication lags.
The 20% rebalance band is NOT part of the single-asset runner (see supplement script).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="alloc_A_core_hold_btceth_band", family="explore",
    description="Passive spot core hold of BTC and ETH, monthly DCA over 6 or 12 months from the first bar, then hold (no timing).",
    expected_sign=+1, param_grid={"dca_months": [6, 12]}, assets=["BTC", "ETH"], interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    n = int(params["dca_months"])
    ym = df.index.year * 12 + df.index.month
    k = (pd.Series(ym, index=df.index) - ym[0] + 1).astype(float)   # month number since first row: 1,2,...
    return (k / n).clip(0.0, 1.0)
