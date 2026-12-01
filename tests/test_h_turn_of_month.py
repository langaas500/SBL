import numpy as np, pandas as pd
from cre.hypotheses import h_intraday_turn_of_month_btc_eth as H
from cre.runner import assert_causal
from conftest import make_ohlcv


def test_causal_and_calendar():
    df = make_ohlcv(end="2019-06-30", vol=0.04, drift=0.0)
    p = {"window": 3}
    s = H.signal(df, p)
    assert s.index.equals(df.index) and s.isin([0.0, 1.0]).all()
    assert_causal(H, df, p)
    # future price shock cannot change past signal; the signal does not depend on prices at all
    d2 = df.copy(); d2.iloc[400:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 0.05
    pd.testing.assert_series_equal(s.iloc[:400], H.signal(d2, p).iloc[:400])
    pd.testing.assert_series_equal(s, H.signal(d2, p))
    # exactly 3 signal days per month: D-3, D-2, D-1; flat on D
    m = s.groupby([df.index.year, df.index.month]).sum()
    assert (m.iloc[1:-1] == 3).all()
    assert s[df.index.is_month_end].eq(0).all()
    assert s[pd.Timestamp("2019-01-28", tz="UTC")] == 1 and s[pd.Timestamp("2019-01-27", tz="UTC")] == 0 and s[pd.Timestamp("2019-01-31", tz="UTC")] == 0
