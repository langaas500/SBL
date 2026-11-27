import numpy as np, pandas as pd, pytest
from cre.hypotheses import h01_trend as H
from cre.hypotheses.h01_trend_1h import HYPOTHESIS as H1H
from cre.runner import assert_causal
from conftest import make_ohlcv

MODELS = ["sma", "ema", "donchian", "ewmac"]


@pytest.fixture(scope="module")
def df():
    return make_ohlcv(end="2018-08-24", drift=0.001)


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("n", [10, 50, 200])
def test_causal_and_bounds(df, model, n):
    p = {"model": model, "n": n}
    s = H.signal(df, p)
    assert s.index.equals(df.index) and s.between(0, 1).all() and not s.isna().any()
    assert_causal(H, df, p)


@pytest.mark.parametrize("model", MODELS)
def test_lookahead_future_shock_does_not_change_past(df, model):
    p = {"model": model, "n": 20}
    s0 = H.signal(df, p)
    d2 = df.copy()
    k = 400
    d2.iloc[k:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 7.0     # huge future jump
    s1 = H.signal(d2, p)
    pd.testing.assert_series_equal(s0.iloc[:k], s1.iloc[:k])


def test_trend_up_long_down_flat():
    idx = pd.date_range("2020-01-01", periods=400, freq="D", tz="UTC")
    up = pd.Series(np.exp(np.linspace(0, 2, 400)), idx)
    mk = lambda c: pd.DataFrame(dict(open=c, high=c * 1.001, low=c * 0.999, close=c, volume=1.0))
    for m in MODELS:
        assert H.signal(mk(up), {"model": m, "n": 20}).iloc[-1] > 0.3
        assert H.signal(mk(up[::-1].set_axis(idx)), {"model": m, "n": 20}).iloc[-1] == 0.0


def test_grid_sizes_and_interval():
    from cre.hypotheses import expand_grid
    assert len(expand_grid(H.HYPOTHESIS.param_grid)) == 20 and len(expand_grid(H1H.param_grid)) == 20
    assert H.HYPOTHESIS.interval == "1d" and H1H.interval == "1h"
