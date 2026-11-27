import numpy as np, pandas as pd, pytest
from cre.hypotheses import h03_mean_reversion as H, h03_mean_reversion_1h as H1, h03_intraday_momrev as HI, expand_grid
from cre.runner import assert_causal
from conftest import make_ohlcv

MODELS = ["rsi", "zscore", "bollinger", "ou"]


@pytest.fixture(scope="module")
def df():
    return make_ohlcv(end="2019-06-30", vol=0.04, drift=0.0)


@pytest.fixture(scope="module")
def dfh():
    return make_ohlcv(start="2020-01-01", end="2020-04-30", freq="1h", vol=0.006, drift=0.0)


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("k", [1, 2])
def test_causal_and_bounds(df, model, k):
    p = {"model": model, "n": 10, "k": k}
    s = H.signal(df, p)
    assert s.index.equals(df.index) and s.between(0, 1).all() and not s.isna().any()
    assert_causal(H, df, p)


@pytest.mark.parametrize("model", MODELS)
def test_lookahead_future_shock_does_not_change_past(df, model):
    p = {"model": model, "n": 10, "k": 1}
    s0 = H.signal(df, p)
    d2 = df.copy(); k = 500
    d2.iloc[k:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 0.05    # crash in the future only
    pd.testing.assert_series_equal(s0.iloc[:k], H.signal(d2, p).iloc[:k])
    # truncation property
    for cut in (300, 700):
        pd.testing.assert_series_equal(H.signal(df.iloc[:cut], p), s0.iloc[:cut])


def test_buys_dip_and_exits_at_mean():
    idx = pd.date_range("2020-01-01", periods=80, freq="D", tz="UTC")
    c = np.full(80, 100.0); c[40:] = 100.0
    c[40] = 80.0                                           # one-day crash: z << -2
    c[41:44] = [90.0, 97.0, 100.5]
    c = pd.Series(c, idx) + np.sin(np.arange(80)) * 0.3     # small noise so std > 0
    d = pd.DataFrame(dict(open=c, high=c, low=c, close=c, volume=1.0))
    s = H.signal(d, {"model": "zscore", "n": 20, "k": 2})
    assert s.iloc[39] == 0.0 and s.iloc[40] == 1.0           # enters at the close of the crash bar
    assert s.iloc[-1] == 0.0                                 # and is flat again after reverting
    assert (H.signal(d, {"model": "bollinger", "n": 20, "k": 2}).iloc[40] == 1.0)


def test_rsi_bounds_and_extremes():
    idx = pd.date_range("2020-01-01", periods=60, freq="D", tz="UTC")
    up = pd.Series(np.arange(60, dtype=float) + 100, idx)
    assert H.wilder_rsi(up, 14).iloc[-1] == 100.0
    assert H.wilder_rsi(up[::-1].set_axis(idx), 14).iloc[-1] < 1e-6


def test_ou_half_life_on_simulated_ou():
    rng = np.random.default_rng(0); phi = 0.9; x = np.zeros(4000)
    for i in range(1, 4000):
        x[i] = phi * x[i - 1] + rng.normal(0, 1)
    hl = H.ou_half_life(pd.Series(x), 2000).iloc[-1]
    assert abs(hl - (-np.log(2) / np.log(phi))) < 1.5       # true ~6.58 bars


def test_ou_gate_blocks_random_walk_trend_entries():
    d = make_ohlcv(end="2018-12-31", vol=0.03, drift=0.0, seed=5)
    z = H.signal(d, {"model": "zscore", "n": 5, "k": 1}); o = H.signal(d, {"model": "ou", "n": 5, "k": 1})
    assert o.sum() <= z.sum() + 5                            # the OU gate can only restrict entries (state paths may differ slightly)


@pytest.mark.parametrize("model", ["zscore", "rsi"])
def test_hourly_causal(dfh, model):
    assert_causal(H1, dfh, {"model": model, "n": 24, "k": 1})


@pytest.mark.parametrize("p", expand_grid(HI.HYPOTHESIS.param_grid)[::3])
def test_intraday_causal_and_shock(dfh, p):
    assert_causal(HI, dfh, p)
    s0 = HI.signal(dfh, p); d2 = dfh.copy(); k = 1500
    d2.iloc[k:, d2.columns.get_indexer(["open", "high", "low", "close"])] *= 3.0
    pd.testing.assert_series_equal(s0.iloc[:k], HI.signal(d2, p).iloc[:k])


def test_intraday_trigger_and_hold():
    idx = pd.date_range("2020-01-01", periods=900, freq="h", tz="UTC")
    rng = np.random.default_rng(1)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.002, 900))), idx)
    c.iloc[800:] *= 0.9                                      # -10% hourly jump at 800 (>> k sigma)
    d = pd.DataFrame(dict(open=c, high=c, low=c, close=c, volume=1.0))
    rev = HI.signal(d, {"model": "rev", "n": 4, "k": 2, "hold": 4}); mom = HI.signal(d, {"model": "mom", "n": 4, "k": 2, "hold": 4})
    assert rev.iloc[799] == 0.0 and rev.iloc[800] == 1.0
    # the level shift keeps r_4 < -2 sigma on bars 800..803 (re-triggers extend), so the hold ends after 803 + 3 = 806
    assert rev.iloc[800:807].min() == 1.0 and rev.iloc[807] == 0.0
    assert mom.iloc[800] == 0.0


def test_grid_sizes():
    assert len(expand_grid(H.HYPOTHESIS.param_grid)) == 24 and len(expand_grid(H1.HYPOTHESIS.param_grid)) == 24
    assert len(expand_grid(HI.HYPOTHESIS.param_grid)) == 16
    assert H.HYPOTHESIS.interval == "1d" and H1.HYPOTHESIS.interval == "1h" and HI.HYPOTHESIS.interval == "1h"
    assert H.HYPOTHESIS.family == H1.HYPOTHESIS.family == HI.HYPOTHESIS.family == "mean_reversion"
