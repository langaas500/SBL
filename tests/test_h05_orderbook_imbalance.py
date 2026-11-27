import numpy as np
import pandas as pd
import pytest

from cre.hypotheses import expand_grid
from cre.hypotheses import h05_orderbook_imbalance as h
from cre.runner import assert_causal


def _df(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="h", tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.005, n)))
    vol = rng.uniform(50, 150, n)
    tb = vol * np.clip(rng.normal(0.5, 0.08, n), 0, 1)
    return pd.DataFrame(dict(open=c, high=c * 1.001, low=c * 0.999, close=c, volume=vol, taker_buy_base=tb), index=idx)


def test_signal_shape_range_and_grid():
    df = _df()
    assert len(expand_grid(h.HYPOTHESIS.param_grid)) == 16
    for p in expand_grid(h.HYPOTHESIS.param_grid):
        s = h.signal(df, p)
        assert s.index.equals(df.index) and set(s.unique()) <= {0.0, 1.0}


@pytest.mark.parametrize("p", [dict(model="flow", n=6, k=0.0, hold=6), dict(model="contra", n=24, k=1.0, hold=24)])
def test_lookahead_truncation(p):
    assert_causal(h, _df(), p)            # signal(df[:k]) == signal(df)[:k]


def test_future_taker_change_does_not_alter_past_signal():
    df = _df(); p = dict(model="flow", n=6, k=0.0, hold=6)
    base = h.signal(df, p)
    df2 = df.copy(); df2.iloc[2000:, df2.columns.get_loc("taker_buy_base")] = df2["volume"].iloc[2000:]  # extreme future buying
    assert h.signal(df2, p).iloc[:2000].equals(base.iloc[:2000])


def test_flow_vs_contra_and_imbalance_sign():
    df = _df()
    # a burst of pure taker buying right after a long neutral phase must trigger `flow` and not `contra`
    df.iloc[2500:2506, df.columns.get_loc("taker_buy_base")] = df["volume"].iloc[2500:2506]
    f = h.signal(df, dict(model="flow", n=6, k=1.0, hold=6)); c = h.signal(df, dict(model="contra", n=6, k=1.0, hold=6))
    assert f.iloc[2506] == 1.0 and c.iloc[2506] == 0.0
    assert h.imbalance(df, 6).iloc[2505] == pytest.approx(1.0)


def test_unknown_model():
    with pytest.raises(ValueError):
        h.signal(_df(100), dict(model="x", n=6, k=0.0, hold=6))
