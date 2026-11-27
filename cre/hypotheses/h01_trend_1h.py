"""h01_trend_1h: same trend models on hourly bars. Prereg: experiments/prereg/h01_trend_1h.md."""
from . import Hypothesis
from .h01_trend import trend_signal

HYPOTHESIS = Hypothesis(
    id="h01_trend_1h", family="trend",
    description="Long/flat SMA/EMA crossover, Donchian breakout and vol-scaled EWMAC on BTC/ETH hourly bars.",
    expected_sign=+1,
    param_grid={"model": ["sma", "ema", "donchian", "ewmac"], "n": [24, 72, 240, 720, 2160]},
    assets=["BTC", "ETH"], interval="1h")


def signal(df, params):
    return trend_signal(df, params)
