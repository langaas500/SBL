"""Tests for cre/search/families/vol_regime.py: grid counts, look-ahead, causality, weights reproduction, DVOL lag."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.base import SearchData, assert_causal, search_calendar
from cre.search.families import vol_regime as V
from tests.search_helpers import make_data


def _ohlc(n=1500, seed=3, start="2016-01-01"):
    idx = pd.date_range(start, periods=n, freq="1D", tz="UTC")
    rng = np.random.default_rng(seed)
    vol = 0.02 + 0.03 * (np.sin(np.arange(n) / 60.0) > 0)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0003, vol, n)))
    o = np.concatenate([[100.0], c[:-1]])
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, n)))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)


def _dvol(index, seed=5):
    rng = np.random.default_rng(seed)
    x = 70 + np.cumsum(rng.normal(0, 2, len(index)))
    x = np.clip(x, 20, 200)
    return pd.DataFrame({"open": x, "high": x, "low": x, "close": x}, index=index)


def _loader(idx0="2021-03-24"):
    def f(ccy, data):
        ix = pd.date_range(idx0, "2023-12-31", freq="1D", tz="UTC")
        return data.truncate(_dvol(ix, seed=5 if ccy == "BTC" else 6))
    return f


def test_grid_counts_and_ids():
    cat = V.catalog()
    assert len(cat) == V.PLANNED_N == 15094
    assert len({base.param_hash(c) for c in cat}) == len(cat)
    cnt = lambda m: sum(s["model"] == m for s in V.PRICE_SPECS)
    assert (cnt("rv_rank"), cnt("compress_break"), cnt("keltner"), cnt("vol_expansion"), cnt("state_subset"),
            cnt("hmm_lite"), cnt("ewma_var_ratio"), cnt("drawdown_regime"), cnt("shock")) == (180, 60, 32, 120, 180, 36, 54, 24, 24)
    cd = lambda m: sum(s["model"] == m for s in V.DVOL_SPECS)
    assert (cd("dvol_rank"), cd("dvol_vrp"), cd("dvol_change"), cd("dvol_trend")) == (36, 32, 18, 6)


def test_no_lookahead_in_price_weights():
    df = _ohlc()
    n, t0 = len(df), 1100
    W = V._lag(V._price_signals(df.close, df.high, df.low, V.PRICE_SPECS))
    df2 = df.copy()
    rng = np.random.default_rng(9)
    junk = 100 * np.exp(np.cumsum(rng.normal(0, 0.2, n - t0)))
    df2.iloc[t0:, df2.columns.get_loc("close")] = junk
    df2.iloc[t0:, df2.columns.get_loc("high")] = junk * 1.2
    df2.iloc[t0:, df2.columns.get_loc("low")] = junk * 0.8
    W2 = V._lag(V._price_signals(df2.close, df2.high, df2.low, V.PRICE_SPECS))
    assert np.array_equal(W[: t0 + 1], W2[: t0 + 1])         # weights up to AND INCLUDING t0 use rows <= t0-1 only
    assert not np.array_equal(W[t0 + 1:], W2[t0 + 1:])        # non-vacuous
    assert np.isfinite(W).all() and W.min() >= 0 and W.max() <= 1.0 + 1e-12
    assert (W[0] == 0).all()


def test_no_lookahead_in_dvol_weights_and_extra_lag():
    df = _ohlc()
    ix = pd.date_range(df.index[700], periods=800, freq="1D", tz="UTC")
    dv = _dvol(ix)["close"]
    W = V._lag(V._dvol_signals(df.close, df.high, df.low, dv, V.DVOL_SPECS))
    t0 = 1000
    dv2 = dv.copy()
    dv2.iloc[(t0 - 700):] = 500.0 * np.random.default_rng(1).uniform(0.5, 1.5, len(dv2) - (t0 - 700))
    W2 = V._lag(V._dvol_signals(df.close, df.high, df.low, dv2, V.DVOL_SPECS))
    # the DVOL bar labelled D is first usable for the position over day D+2: weights up to t0+1 must be unchanged
    # (DVOL changed from the label of row t0 on)
    assert np.array_equal(W[: t0 + 2], W2[: t0 + 2])
    assert not np.array_equal(W[t0 + 2:], W2[t0 + 2:])


def test_rules_semantics():
    n = 1000
    idx = pd.date_range("2019-01-01", periods=n, freq="1D", tz="UTC")
    up = pd.Series(100 * 1.01 ** np.arange(n), index=idx)
    S = np.nan_to_num(V._price_signals(up, up, up, V.PRICE_SPECS), nan=0.0)
    sp = V.PRICE_SPECS
    # mask 15 = always long once the state is defined; mask 0-type states never fire in a clean uptrend vol-high/low mix
    i15 = [i for i, s in enumerate(sp) if s["model"] == "state_subset" and s["mask"] == 15]
    assert (S[-1, i15] == 1.0).all()
    # constant-growth series: zero vol => drawdown regime long, dd = 0
    idd = [i for i, s in enumerate(sp) if s["model"] == "drawdown_regime" and s["volfilter"] == "none"]
    assert (S[-1, idd] == 1.0).all()
    dn = pd.Series(100 * 0.99 ** np.arange(n), index=idx)
    S = np.nan_to_num(V._price_signals(dn, dn, dn, V.PRICE_SPECS), nan=0.0)
    ibrk = [i for i, s in enumerate(sp) if s["model"] in ("compress_break", "keltner")]
    assert S[:, ibrk].max() == 0.0                              # no breakout long in a clean downtrend
    idd = [i for i, s in enumerate(sp) if s["model"] == "drawdown_regime" and s["x"] == 0.1 and s["L"] == 90]
    assert S[-1, idd].max() == 0.0


def test_hamilton_filter_detects_high_vol_state():
    rng = np.random.default_rng(0)
    r = np.concatenate([rng.normal(0, 0.01, 300), rng.normal(0, 0.05, 100)])
    lo = np.full((400, 1), 0.01); hi = np.full((400, 1), 0.05)
    pi = V._hamilton(r, lo, hi, np.array([0.98]))[:, 0]
    assert pi[250:300].mean() < 0.2 and pi[350:].mean() > 0.8


def _data():
    return SearchData(make_data(extra_assets=("ETH", "BNB")), end="2023-12-31")


def test_generate_synthetic_shapes_causal_and_accounting():
    data = _data()
    fam = V.VolRegimeFamily(dvol_loader=_loader())
    ts = fam.generate(data)
    assert ts.n == 15094
    assert ts.returns.shape == (len(search_calendar()), 15094)
    assert list(ts.returns.columns[:2]) == ["vol_regime:00000", "vol_regime:00001"]
    assert np.isfinite(ts.returns.to_numpy()).all()
    ex = ts.exposure.to_numpy()
    assert ex.min() >= 0 and ex.max() <= 1.0 + 1e-6
    # synthetic data holds only BTC/ETH/BNB: the other 17 single-asset blocks are missing => failed flat columns, never dropped
    m = ts.meta
    assert m.loc[m.p_asset == "XRP", "failed"].all()
    assert (m.loc[(m.p_scope == "single") & (m.p_asset == "BTC"), "n_active_days"] > 0).sum() > 300
    assert (m.loc[(m.p_scope == "dvol") & (m.p_asset == "BTC"), "n_active_days"] > 0).any()
    np.testing.assert_allclose((ts.returns + ts.turnover.astype(float) * 0.009).to_numpy(), ts.gross().to_numpy(), atol=1e-12)
    assert_causal(fam, data, cuts=("2021-06-30",), full=ts)


def test_weights_for_reproduces_stored_returns():
    data = _data()
    fam = V.VolRegimeFamily(dvol_loader=_loader())
    ts = fam.generate(data)
    ret = data.returns
    cal = search_calendar()
    ids = [0, 123, 709, 710 + 400, 14200 + 5, 14200 + 300, 14910 + 10, 14910 + 92 + 40]   # BTC, ETH, basket, DVOL BTC and ETH
    for i in ids:
        cid = f"vol_regime:{i:05d}"
        w = fam.weights_for(data, cid).reindex(cal)
        gross = (w * ret.reindex(cal).fillna(0.0)).sum(axis=1)
        tov = w.diff().abs().sum(axis=1)
        tov.iloc[0] = w.iloc[0].abs().sum()
        net = gross - tov * 0.009
        np.testing.assert_allclose(net.to_numpy(), ts.returns[cid].to_numpy(), atol=1e-8, err_msg=cid)


def test_missing_dvol_keeps_flat_failed_columns():
    data = _data()
    fam = V.VolRegimeFamily(dvol_loader=lambda a, d: None)
    ts = fam.generate(data)
    assert ts.n == 15094
    assert ts.meta.loc[ts.meta.p_scope == "dvol", "failed"].all()
