import numpy as np
import pandas as pd
from cre.hypotheses import h02_tsmom_voltarget as h
from cre.runner import assert_causal
from conftest import make_ohlcv

P = {"L": 30, "target_vol": 0.6}


def test_causal_and_bounds(df):
    assert_causal(h, df, P)
    s = h.signal(df, P)
    assert s.index.equals(df.index) and s.min() >= 0 and s.max() <= 1


def test_lookahead_future_shock_does_not_change_past(df):
    k = 2000
    s0 = h.signal(df, P).iloc[:k]
    d2 = df.copy()
    d2.iloc[k:, d2.columns.get_loc("close")] *= 0.01        # crash after k
    s1 = h.signal(d2, P).iloc[:k]
    assert np.allclose(s0.values, s1.values)


def test_flat_in_downtrend_and_scaled_in_uptrend():
    up = make_ohlcv(drift=0.004, vol=0.01, seed=3)
    dn = up.copy(); dn["close"] = 100.0 * np.exp(-0.01 * np.arange(len(dn)))
    assert h.raw_weight(dn, P).iloc[200:].max() == 0.0
    w = h.raw_weight(up, {"L": 30, "target_vol": 0.4}).iloc[200:]
    assert (w > 0).mean() > 0.9 and w.max() <= 1.0
    # lower target vol -> weakly lower weights
    assert (h.raw_weight(up, {"L": 30, "target_vol": 0.2}).iloc[200:] <= w + 1e-12).all()


def test_throttle_reduces_after_drawdown():
    idx = pd.date_range("2020-01-01", periods=300, freq="1D", tz="UTC")
    c = pd.Series(np.r_[np.linspace(100, 200, 150), np.linspace(200, 120, 150)], index=idx)
    df = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0})
    raw = h.raw_weight(df, {"L": 30, "target_vol": 5.0})
    out = h.signal(df, {"L": 30, "target_vol": 5.0})
    assert (out <= raw + 1e-12).all()
