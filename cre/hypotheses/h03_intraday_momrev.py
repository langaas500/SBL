"""h03_intraday_momrev: hourly momentum-vs-reversal after large n-hour moves, fixed hold, long-only.
Prereg: experiments/prereg/h03_intraday_momrev.md.

r_n = c_t/c_{t-n} - 1; sigma_n = sqrt(n) * rolling std (ddof=1, 720 bars incl. t) of 1h log returns.
mom triggers when r_n > k*sigma_n; rev triggers when r_n < -k*sigma_n. Position = 1 for `hold` bars starting at the decision bar
(so executed from the next open) after any trigger in the last `hold` bars. Causal: only rows <= t.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

VOL_WINDOW = 720

HYPOTHESIS = Hypothesis(
    id="h03_intraday_momrev", family="mean_reversion",
    description="Long-only hourly momentum vs reversal after k-sigma n-hour moves with fixed hold, BTC/ETH.",
    expected_sign=+1,
    param_grid={"model": ["mom", "rev"], "n": [4, 24], "k": [1, 2], "hold": [4, 24]},
    assets=["BTC", "ETH"], interval="1h")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    m, n, k, hold = params["model"], int(params["n"]), float(params["k"]), int(params["hold"])
    c = df["close"]
    r = c / c.shift(n) - 1.0
    sig = np.log(c).diff().rolling(VOL_WINDOW).std(ddof=1) * np.sqrt(n)
    if m == "mom":
        trig = r > k * sig
    elif m == "rev":
        trig = r < -k * sig
    else:
        raise ValueError(f"unknown model {m!r}")
    w = trig.astype(float).rolling(hold, min_periods=1).max()
    return w.fillna(0.0).rename("w")
