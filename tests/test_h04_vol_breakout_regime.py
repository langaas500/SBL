import numpy as np
import pandas as pd
from cre.hypotheses import h04_vol_breakout_regime as h
from cre.runner import assert_causal
from conftest import make_ohlcv

P = {"N": 20, "k": 1.0, "R": 200, "squeeze": 1}


def test_causal_all_grid(df):
    for N in (20, 50):
        for R in (0, 200):
            for sq in (0, 1):
                assert_causal(h, df, {"N": N, "k": 1.0, "R": R, "squeeze": sq})


def test_bounds_and_index(df):
    s = h.signal(df, P)
    assert s.index.equals(df.index) and set(np.unique(s.values)) <= {0.0, 1.0}


def test_lookahead_future_shock_does_not_change_past(df):
    k = 2000
    s0 = h.signal(df, P).iloc[:k]
    d2 = df.copy()
    for col in ("open", "high", "low", "close"):
        d2.iloc[k:, d2.columns.get_loc(col)] *= 50.0
    s1 = h.signal(d2, P).iloc[:k]
    assert np.array_equal(s0.values, s1.values)


def test_flat_in_downtrend_long_in_breakout():
    idx = pd.date_range("2020-01-01", periods=600, freq="1D", tz="UTC")
    dn = pd.Series(100.0 * np.exp(-0.01 * np.arange(600)), index=idx)
    d = pd.DataFrame({"open": dn, "high": dn * 1.001, "low": dn * 0.999, "close": dn, "volume": 1.0})
    assert h.signal(d, {"N": 20, "k": 1.0, "R": 0, "squeeze": 0}).sum() == 0
    # flat then a jump: enters on the breakout bar, exits when close < SMA
    c = np.r_[np.full(100, 100.0), np.full(10, 130.0), np.full(10, 130.0 * 0.5)]
    idx2 = pd.date_range("2020-01-01", periods=len(c), freq="1D", tz="UTC")
    s = pd.Series(c, index=idx2)
    d2 = pd.DataFrame({"open": s, "high": s * 1.001, "low": s * 0.999, "close": s, "volume": 1.0})
    w = h.signal(d2, {"N": 20, "k": 1.0, "R": 0, "squeeze": 0})
    assert w.iloc[99] == 0 and w.iloc[100] == 1 and w.iloc[109] == 1 and w.iloc[110] == 0


def test_regime_filter_blocks_entries_below_slow_sma():
    # rising from a far higher level is below SMA200 -> R=200 gives fewer long days than R=0
    c = np.r_[np.linspace(100, 400, 300), np.linspace(400, 150, 100), np.linspace(150, 220, 100)]
    idx = pd.date_range("2020-01-01", periods=len(c), freq="1D", tz="UTC")
    s = pd.Series(c, index=idx)
    d = pd.DataFrame({"open": s, "high": s * 1.002, "low": s * 0.998, "close": s, "volume": 1.0})
    a = h.signal(d, {"N": 20, "k": 0.5, "R": 0, "squeeze": 0}).sum()
    b = h.signal(d, {"N": 20, "k": 0.5, "R": 200, "squeeze": 0}).sum()
    assert b < a
