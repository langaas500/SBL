"""h_intraday_turn_of_month_btc_eth: long BTC/ETH spot only in the last `window` calendar days of each month (daily bars).
Prereg: experiments/prereg/h_intraday_turn_of_month_btc_eth.md. Calendar-only signal (no price data used, so no look-ahead/lag issue).
Weight at close of bar t decides the position for bar t+1 (engine). To hold bars D-w+1..D (D = month's last day) the weight is 1 on
bars D-w..D-1 and 0 on D (exit at the open of next month's first day)."""
from __future__ import annotations

import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h_intraday_turn_of_month_btc_eth", family="explore",
    description="Long BTC/ETH spot only during the last 3 calendar days of each month, flat otherwise (daily bars).",
    expected_sign=+1, param_grid={"window": [3]}, assets=["BTC", "ETH"], interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    w = int(params["window"])
    idx = pd.DatetimeIndex(df.index)
    days_left = idx.days_in_month.values - idx.day.values        # 0 on the last day of the month (calendar fact, not data)
    on = (days_left >= 1) & (days_left <= w)                     # signal days D-w..D-1
    return pd.Series(on.astype(float), index=df.index, name="w")
