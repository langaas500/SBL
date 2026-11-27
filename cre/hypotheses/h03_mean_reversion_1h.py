"""h03_mean_reversion_1h: same mean-reversion models on hourly bars (n in hours). Prereg: experiments/prereg/h03_mean_reversion_1h.md."""
from . import Hypothesis
from .h03_mean_reversion import mr_signal

HYPOTHESIS = Hypothesis(
    id="h03_mean_reversion_1h", family="mean_reversion",
    description="Long/flat RSI / z-score / Bollinger / OU-half-life dip buying on BTC/ETH hourly bars.",
    expected_sign=+1,
    param_grid={"model": ["rsi", "zscore", "bollinger", "ou"], "n": [24, 72, 168], "k": [1, 2]},
    assets=["BTC", "ETH"], interval="1h")


def signal(df, params):
    return mr_signal(df, params)
