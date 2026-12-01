import numpy as np, pandas as pd
from cre.hypotheses import alloc_B_trend200_drawdown_overlay as H
from cre.runner import assert_causal
from conftest import make_ohlcv


def test_bounds_warmup_and_levels():
    df = make_ohlcv(end="2019-06-30", drift=0.002)
    for s in (0.5, 1.0):
        w = H.signal(df, {"overlay_share": s})
        assert w.between(0, 1).all() and w.index.equals(df.index)
        assert (w.iloc[:199] == 1.0 - s).all()                    # warm-up: overlay flat, core held
        assert set(np.round(w.unique(), 9)) <= {round(1.0 - s, 9), 1.0}
    assert H.signal(df, {"overlay_share": 1.0}).iloc[-1] == 1.0   # strong uptrend -> on


def test_causal_and_future_shock():
    df = make_ohlcv(end="2019-06-30")
    for s in (0.5, 1.0):
        p = {"overlay_share": s}
        assert_causal(H, df, p)
        w0 = H.signal(df, p)
        d2 = df.copy(); d2.iloc[500:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 0.05   # crash after row 500
        w2 = H.signal(d2, p)
        pd.testing.assert_series_equal(w0.iloc[:500], w2.iloc[:500])           # past unchanged by future shock
        assert (w2.iloc[500:520] == 1.0 - s).all()                             # the crash itself switches the overlay off


def test_signal_matches_definition_and_uses_close_t():
    df = make_ohlcv(end="2019-06-30")
    w = H.signal(df, {"overlay_share": 1.0})
    c = df["close"]; sma = c.rolling(200).mean()
    exp = (c > sma).astype(float); exp[sma.isna()] = 0.0
    pd.testing.assert_series_equal(w, exp, check_names=False)
