import numpy as np
import pandas as pd
import pytest
from cre.hypotheses import expand_grid
from cre.hypotheses.h06_volume_price_divergence import HYPOTHESIS, signal


def _df(n=400, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    o = np.r_[c[0], c[:-1]]
    hi = np.maximum(o, c) * (1 + rng.uniform(0, .01, n)); lo = np.minimum(o, c) * (1 - rng.uniform(0, .01, n))
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": c, "volume": rng.lognormal(5, .5, n)}, index=idx)


@pytest.mark.parametrize("p", expand_grid(HYPOTHESIS.param_grid))
def test_causal_and_range(p):
    df = _df(); full = signal(df, p)
    assert full.index.equals(df.index) and full.between(0, 1).all() and not full.isna().any()
    for k in (60, 150, 399):
        pd.testing.assert_series_equal(signal(df.iloc[:k], p), full.iloc[:k], check_names=False)


def test_future_change_does_not_alter_past():
    df = _df(); p = {"mode": "obvdiv", "n": 20, "h": 10}
    a = signal(df, p)
    d2 = df.copy(); d2.iloc[300:, d2.columns.get_loc("volume")] *= 50; d2.iloc[300:, d2.columns.get_loc("close")] *= 3
    pd.testing.assert_series_equal(a.iloc[:300], signal(d2, p).iloc[:300])


def test_accum_fires_on_surge_without_move():
    df = _df(); i = 200
    df.iloc[i, df.columns.get_loc("volume")] = df["volume"].max() * 10
    df.iloc[i, df.columns.get_loc("close")] = df["close"].iloc[i - 1]
    s = signal(df, {"mode": "accum", "n": 20, "h": 1})
    assert s.iloc[i] == 1.0 and s.iloc[:i].sum() < i
