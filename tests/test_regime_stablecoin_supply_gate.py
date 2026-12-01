"""Look-ahead / causality tests for regime_stablecoin_supply_gate (synthetic supply, offline)."""
import numpy as np
import pandas as pd
import pytest

from cre.hypotheses import regime_stablecoin_supply_gate as h


def _supply(n=900, seed=0):
    cal = pd.date_range("2018-01-01", periods=n, freq="D", tz="UTC")
    rng = np.random.default_rng(seed)
    return pd.Series(1e9 * np.exp(np.cumsum(rng.normal(0.001, 0.01, n))), index=cal), cal


@pytest.mark.parametrize("w", [30, 60])
def test_prefix_invariant(w):
    s, cal = _supply()
    full = h.gate_from_supply(s, cal, w)
    for k in (400, 600, 850):
        part = h.gate_from_supply(s.loc[:cal[k - 1]], cal[:k], w)
        pd.testing.assert_series_equal(part, full.iloc[:k], check_names=False)


@pytest.mark.parametrize("w", [30, 60])
def test_future_supply_changes_nothing_before_lag(w):
    s, cal = _supply()
    base = h.gate_from_supply(s, cal, w)
    t0 = cal[700]
    s2 = s.copy(); s2.loc[t0:] = s2.loc[t0:] * 0.2          # crash in supply from t0 on
    alt = h.gate_from_supply(s2, cal, w)
    # bar t uses supply dated <= t-LAG, so bars t < t0 + LAG are unaffected
    pd.testing.assert_series_equal(alt.loc[:t0 + pd.Timedelta(days=h.LAG - 1)], base.loc[:t0 + pd.Timedelta(days=h.LAG - 1)], check_names=False)
    assert (alt.loc[t0 + pd.Timedelta(days=h.LAG):] .iloc[:5] == 0).all()   # and it does react after the lag


def test_lag_exact():
    cal = pd.date_range("2020-01-01", periods=200, freq="D", tz="UTC")
    s = pd.Series(1e9, index=cal); s.iloc[100:] = 2e9          # supply jumps on day 100
    g = h.gate_from_supply(s, cal, 30)
    assert g.iloc[100 + h.LAG - 1] == 0 and g.iloc[100 + h.LAG] == 1   # first known at day 100+LAG
    assert g.iloc[:30 + h.LAG].sum() == 0                              # warm-up flat
