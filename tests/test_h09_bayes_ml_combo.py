import numpy as np
import pandas as pd
import pytest
from cre.hypotheses.h09_bayes_ml_combo import (HYPOTHESIS, signal, build_position, features, _train_positions, EMBARGO,
                                               MIN_TRAIN)
from cre.hypotheses import expand_grid


def _df(n=700, seed=3, drift=0.0005):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(drift, 0.03, n)))
    o = np.r_[c[0], c[:-1]]
    hi = np.maximum(o, c) * (1 + rng.uniform(0, .01, n)); lo = np.minimum(o, c) * (1 - rng.uniform(0, .01, n))
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": c, "volume": rng.lognormal(5, .5, n),
                         "taker_imb": rng.normal(0, .1, n), "funding_daily": rng.normal(1e-4, 1e-4, n)}, index=idx)


@pytest.mark.parametrize("model", ["bayes", "nb", "logit", "gbm"])
def test_causal_truncation_and_range(model):
    df = _df(); p = {"model": model, "H": 5, "margin": 0.0}
    full = signal(df, p)
    assert full.index.equals(df.index) and full.between(0, 1).all() and not full.isna().any()
    for k in (450, 560, 699):
        pd.testing.assert_series_equal(build_position(df.iloc[:k], p), full.iloc[:k], check_names=False)


@pytest.mark.parametrize("model", ["bayes", "gbm"])
def test_lookahead_future_perturbation(model):
    """Wrecking every column after row 520 (prices, volume, taker, funding) must not change signals at rows <= 519."""
    df = _df(); p = {"model": model, "H": 20, "margin": 0.0}
    a = build_position(df, p)
    d2 = df.copy(); cut = 520
    for col in d2.columns:
        d2.iloc[cut:, d2.columns.get_loc(col)] *= np.random.default_rng(9).uniform(0.2, 5, len(d2) - cut)
    b = build_position(d2, p)
    pd.testing.assert_series_equal(a.iloc[:cut], b.iloc[:cut], check_names=False)


def test_purge_embargo_no_label_overlap():
    for H in (5, 20):
        for r in (300, 400, 650):
            tr = _train_positions(r, H, v0=60)
            if len(tr):
                assert tr[-1] + 1 + H <= r - EMBARGO


def test_features_use_only_past():
    df = _df(); X = features(df)
    X2 = features(df.iloc[:400])
    pd.testing.assert_frame_equal(X.iloc[:400], X2)


def test_no_position_before_first_refit():
    df = _df(); s = build_position(df, {"model": "logit", "H": 5, "margin": 0.0})
    assert s.iloc[: MIN_TRAIN].sum() == 0


def test_grid_size():
    assert len(expand_grid(HYPOTHESIS.param_grid)) == 16


def test_learns_planted_predictability_and_null_runs():
    rng = np.random.default_rng(5); n = 900
    r = np.zeros(n)
    for t in range(1, n):
        r[t] = 0.35 * r[t - 1] + rng.normal(0, 0.02)
    c = 100 * np.exp(np.cumsum(r))
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    o = np.r_[c[0], c[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "volume": 1e3 + rng.random(n)}, index=idx)
    w = build_position(df, {"model": "logit", "H": 5, "margin": 0.0})
    ret = pd.Series(np.r_[0, np.diff(np.log(c))], index=idx)
    assert (w.shift(1).fillna(0) * ret)[400:].sum() > 0     # planted AR(1) momentum is exploited (gross, synthetic path)
    wn = build_position(df, {"model": "logit", "H": 5, "margin": 0.0}, null_seed=1)
    assert wn.between(0, 1).all() and not wn.isna().any()
