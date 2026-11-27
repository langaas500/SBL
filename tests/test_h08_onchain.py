"""h08 unit tests: causality, publication lags (look-ahead), expanding percentile, warm-up behaviour. Offline (synthetic data)."""
import numpy as np
import pandas as pd
import pytest

from cre.hypotheses import h08_onchain_funding_liq as h8


def _cal(n=900, start="2019-01-01"):
    return pd.date_range(start, periods=n, freq="D", tz="UTC")


def _raw(cal, seed=0):
    rng = np.random.default_rng(seed)
    cm = pd.DataFrame({"AdrActCnt": 1e5 + rng.normal(0, 1e3, len(cal)).cumsum(),
                       "CapMVRVCur": 2 + rng.normal(0, .05, len(cal)).cumsum() * .1,
                       "FlowInExUSD": rng.uniform(1e8, 2e8, len(cal)), "FlowOutExUSD": rng.uniform(1e8, 2e8, len(cal))}, index=cal)
    return dict(cm=cm, fng=pd.Series(rng.uniform(0, 100, len(cal)), index=cal),
                fund=pd.Series(rng.normal(1e-4, 5e-5, len(cal)), index=cal),
                oi=pd.DataFrame({"oi_coins": 1e5 + rng.normal(0, 1e3, len(cal)).cumsum(), "oi_usd": 1.0}, index=cal))


MODES = ["fund", "fng", "mvrv", "flow", "addr", "oi"]


def _pos(raw, cal, mode, n=7, p=0.8):
    return h8.position_from_feature(h8.make_feature(mode, n, raw, cal), p)


@pytest.mark.parametrize("mode", MODES)
def test_signal_is_causal_prefix_invariant(mode):
    cal = _cal(); raw = _raw(cal)
    full = _pos(raw, cal, mode)
    for k in (450, 600, 800):
        cut = cal[:k]
        rc = {a: (v.loc[:cut[-1]]) for a, v in raw.items()}
        part = _pos(rc, cut, mode)
        pd.testing.assert_series_equal(part, full.iloc[:k], check_names=False)


@pytest.mark.parametrize("mode", MODES)
def test_lookahead_perturbing_future_source_data_changes_nothing(mode):
    """Change ALL source values dated >= t0: positions for bars < t0 + lag must not change (lag >= 1)."""
    cal = _cal(); raw = _raw(cal)
    base = _pos(raw, cal, mode)
    t0 = cal[700]
    raw2 = {k: v.copy() for k, v in raw.items()}
    for v in raw2.values():
        v.loc[t0:] = v.loc[t0:] * 7.3 + 1.0          # revised/future data
    alt = _pos(raw2, cal, mode)
    # bar t uses source dates <= t - lag, so bars t < t0 + lag are unaffected; check strictly t <= t0 (lag >= 1)
    pd.testing.assert_series_equal(alt.loc[:t0], base.loc[:t0], check_names=False)


def test_publication_lag_exactly_applied():
    cal = _cal(50); s = pd.Series(np.arange(50, dtype=float), index=cal)
    for lag in (1, 2):
        k = h8._known(s, cal, lag)
        assert np.isnan(k.iloc[:lag]).all()
        assert (k.iloc[lag:].values == s.iloc[:-lag].values).all()   # value at t is the source value dated t-lag
    assert h8.LAGS["cm"] >= 2 and h8.LAGS["fng"] >= 1 and h8.LAGS["fund"] >= 1 and h8.LAGS["oi"] >= 1


def test_known_does_not_use_values_after_t():
    cal = _cal(30); s = pd.Series(np.arange(30, dtype=float), index=cal)
    s2 = s.copy(); s2.iloc[20:] = 1e9
    a, b = h8._known(s, cal, 1), h8._known(s2, cal, 1)
    assert (a.iloc[:21].fillna(-1) == b.iloc[:21].fillna(-1)).all()


def test_percentile_expanding_and_warmup_long():
    cal = _cal(600)
    f = pd.Series(np.arange(600, dtype=float), index=cal)       # strictly increasing: always at its own max => pct=1
    pos = h8.position_from_feature(f, 0.8)
    assert (pos.iloc[:h8.MIN_OBS - 1] == 1.0).all()             # warm-up: filter inactive => long
    assert (pos.iloc[h8.MIN_OBS:] == 0.0).all()                 # at all-time-high of the indicator => flat
    g = pd.Series(-np.arange(600, dtype=float), index=cal)       # always at its minimum => long
    assert (h8.position_from_feature(g, 0.8) == 1.0).all()


def test_signal_values_in_unit_interval_and_nan_free(monkeypatch):
    cal = _cal(800); raw = _raw(cal)
    monkeypatch.setattr(h8, "_raw", lambda asset: raw)
    df = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}, index=cal)
    df.attrs["asset"] = "BTC"
    for mode in MODES:
        s = h8.signal(df, dict(mode=mode, n=7, p=0.9))
        assert s.index.equals(df.index) and not s.isna().any() and s.isin([0.0, 1.0]).all()
        s_cut = h8.signal(df.iloc[:500], dict(mode=mode, n=7, p=0.9))
        pd.testing.assert_series_equal(s_cut, s.iloc[:500], check_names=False)


def test_grid_size():
    from cre.hypotheses import expand_grid
    assert len(expand_grid(h8.HYPOTHESIS.param_grid)) == 24
