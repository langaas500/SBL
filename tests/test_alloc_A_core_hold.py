import numpy as np, pandas as pd
from cre.hypotheses import alloc_A_core_hold_btceth_band as H
from cre.runner import assert_causal
from conftest import make_ohlcv


def test_causal_and_bounds():
    df = make_ohlcv(end="2019-06-30", drift=0.001)
    for n in (6, 12):
        s = H.signal(df, {"dca_months": n})
        assert s.between(0, 1).all() and s.iloc[-1] == 1.0 and s.iloc[0] == 1.0 / n
        assert (s.diff().dropna() >= 0).all()
        assert_causal(H, df, {"dca_months": n})


def test_future_shock_and_price_independence():
    df = make_ohlcv(end="2019-06-30", drift=0.001)
    s0 = H.signal(df, {"dca_months": 6})
    d2 = df.copy(); d2.iloc[300:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 9.0
    pd.testing.assert_series_equal(s0, H.signal(d2, {"dca_months": 6}))
    pd.testing.assert_series_equal(s0.iloc[:300], H.signal(d2.iloc[:300], {"dca_months": 6}))
