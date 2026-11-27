"""h02: time-series momentum, volatility targeting, drawdown-throttle overlay (long/flat spot). See prereg."""
import numpy as np
import pandas as pd

from . import Hypothesis
from ..risk import RiskLimits, apply_risk

HYPOTHESIS = Hypothesis(
    id="h02_tsmom_voltarget", family="trend_vt",
    description="TSMOM (sign of L-day return) x min(1, target_vol/realised_vol_30d), with 10/20/30% drawdown throttle "
                "(0.5/0.25/kill, 30-bar re-arm). Long/flat, no leverage.",
    expected_sign=+1,
    param_grid={"L": [30, 90, 180], "target_vol": [0.4, 0.6, 0.8]},
    assets=["BTC", "ETH"], interval="1d")

VOL_WIN = 30
LIMITS = RiskLimits(kill_cooldown_bars=30)


def raw_weight(df: pd.DataFrame, params: dict) -> pd.Series:
    c = df["close"]
    trend = (c / c.shift(int(params["L"])) - 1.0) > 0
    sigma = c.pct_change().rolling(VOL_WIN).std() * np.sqrt(365.0)
    w = (float(params["target_vol"]) / sigma).clip(upper=1.0)
    return w.where(trend & sigma.notna() & (sigma > 0), 0.0).fillna(0.0)


def signal(df: pd.DataFrame, params: dict, limits: RiskLimits = LIMITS) -> pd.Series:
    w = raw_weight(df, params)
    return apply_risk(w, df["close"], limits)
