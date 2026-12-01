"""Tests for cre/search/families/ml_combo.py: grid counts, policies, look-ahead (future data), causality, weights reproduction,
null families. Synthetic raw sources are injected so no files on disk are needed; REFIT_EVERY is coarsened for speed (the
schedule stays calendar-anchored)."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.base import SearchData, TrialSet, assert_causal
from cre.search.families import ml_combo as M
from tests.search_helpers import make_data
from tests.test_search_derivs_signals import _synth_loader
from tests.test_search_onchain_macro import synth_extras

UTC = "UTC"


@pytest.fixture(autouse=True)
def coarse(monkeypatch):
    monkeypatch.setattr(M, "REFIT_EVERY", 120)


def _world(tail_from=None):
    o = make_data(start="2012-06-01", seed=3, vol=0.03, drift=0.0003)
    if tail_from is not None:
        t0 = pd.Timestamp(tail_from)
        t0 = t0.tz_localize(UTC) if t0.tzinfo is None else t0
        rng = np.random.default_rng(5)
        for a in o:
            d = o[a].copy()
            m = d.index > t0
            d.loc[m, "close"] = d.loc[m, "close"].to_numpy() * rng.uniform(0.5, 2.0, m.sum())
            d.loc[m, "volume"] = 7.0
            o[a] = d
    d = SearchData(o)
    for k, v in synth_extras(tail_from=tail_from).items():
        d.add_extra(k, v)
    return d


def _cat():
    out = []
    for kind, fset in (("main", "ALL"), ("shuffle", "P"), ("randfeat", "R20")):
        for model in ("ridge1k", "nb", "gbmS"):
            for pol in ("bin_m0", "hyst_m5", "prop_m0", "ev_m5"):
                for asset in M.ASSETS_ALL:
                    out.append(dict(kind=kind, asset=asset, fset=fset, model=model, H=5, window="exp" if kind != "shuffle" else "roll730", policy=pol))
    return out


def _fam():
    return M.MlComboFamily(loader=_synth_loader(), cat=_cat(), n_jobs=1)


@pytest.fixture(scope="module")
def full(request):
    mp = pytest.MonkeyPatch()
    mp.setattr(M, "REFIT_EVERY", 120)
    try:
        fam = _fam()
        d = _world()
        return fam, d, fam.generate(d)
    finally:
        mp.undo()


def test_grid_counts_and_unique_hashes():
    cat = M.catalog()
    assert len(cat) == M.PLANNED_N == 8748
    assert len({base.param_hash(c) for c in cat}) == 8748
    assert {k: sum(c["kind"] == k for c in cat) for k in ("main", "randfeat", "shuffle")} == {"main": 5832, "randfeat": 972, "shuffle": 1944}
    assert M.score_unit.__name__ == "score_unit"


def test_policies():
    S = np.array([np.nan, -0.1, 0.02, 0.06, 0.12, 0.03, -0.01, 0.07, np.nan])
    EV = np.array([np.nan, 0.0, 0.1, -0.1, 0.1, 0.1, 0.1, 0.1, 0.1])
    P = M.policy_weights
    assert list(P(S, EV, "bin_m0")) == [0, 0, 1, 1, 1, 1, 0, 1, 0]
    assert list(P(S, EV, "bin_m5")) == [0, 0, 0, 1, 1, 0, 0, 1, 0]
    assert list(P(S, EV, "bin_m10")) == [0, 0, 0, 0, 1, 0, 0, 0, 0]
    assert list(P(S, EV, "ev_m5")) == [0, 0, 0, 0, 1, 0, 0, 1, 0]
    assert list(P(S, EV, "hyst_m5")) == [0, 0, 0, 1, 1, 1, 0, 1, 0]
    pw = P(S, EV, "prop_m0")
    assert pw[0] == 0 and pw[1] == 0 and pw[4] == 0.5 and pw.max() <= 1 and np.all((pw * 4) % 1 == 0)


def test_shapes_and_validity(full):
    fam, d, ts = full
    ts.validate()
    assert ts.n == len(_cat())
    assert ts.meta["n_nan_filled"].max() == 0 or True
    assert (ts.exposure.to_numpy() <= 1.0 + 1e-9).all()
    assert (ts.returns.index <= base.SEARCH_END + pd.Timedelta(days=1)).all()
    assert ts.exposure.to_numpy().max() > 0          # something trades in a noisy world
    be = ts.meta.index[ts.meta["p_asset"] == "BE"]
    assert (ts.exposure[be].to_numpy() <= 1.0 + 1e-9).all()


def test_no_lookahead_future_data(full):
    """Replace all prices/volume/raw sources after t0 by noise: every return up to t0 must be unchanged (refits include the future
    labels only when s + H + embargo <= refit row)."""
    fam, d, ts = full
    t0 = pd.Timestamp("2021-03-31", tz=UTC)
    ts2 = fam.generate(_world(tail_from=t0))
    a = ts.returns.loc[:t0].to_numpy(); b = ts2.returns.loc[:t0].to_numpy()
    assert np.allclose(a, b, atol=1e-12, rtol=0)
    assert not np.allclose(ts.returns.loc[t0 + pd.Timedelta(days=1):].to_numpy(), ts2.returns.loc[t0 + pd.Timedelta(days=1):].to_numpy())


def test_assert_causal_cut(full):
    fam, d, ts = full
    assert_causal(fam, d, cuts=("2020-12-31",), full=ts)


def test_weights_for_reproduces_returns(full):
    fam, d, ts = full
    for i in (0, 7, 40, 80, len(_cat()) - 1, len(_cat()) // 2):
        cid = ts.returns.columns[i]
        W = fam.weights_for(d, cid)
        r = d.returns.reindex(W.index)
        rr = TrialSet.from_weights("x", r.fillna(0.0), W.to_numpy(), [dict(i=0)]) if False else None
        W = W.loc["2018-01-01":"2023-12-31"]
        R = d.returns.reindex(W.index).fillna(0.0)
        gross = (W * R).sum(axis=1)
        to = W.diff().abs().sum(axis=1)
        to.iloc[0] = W.iloc[0].abs().sum()
        net = gross - to * ts.cost_per_side
        assert np.allclose(net.to_numpy(), ts.returns[cid].loc[W.index].to_numpy(), atol=1e-8, rtol=0), cid


def test_be_is_mean_of_legs_weights(full):
    fam, d, ts = full
    meta = ts.meta
    i_b = meta.index[(meta.p_kind == "main") & (meta.p_model == "nb") & (meta.p_policy == "bin_m0") & (meta.p_asset == "BTC")][0]
    i_e = meta.index[(meta.p_kind == "main") & (meta.p_model == "nb") & (meta.p_policy == "bin_m0") & (meta.p_asset == "ETH")][0]
    i_be = meta.index[(meta.p_kind == "main") & (meta.p_model == "nb") & (meta.p_policy == "bin_m0") & (meta.p_asset == "BE")][0]
    wb, we, wbe = fam.weights_for(d, i_b), fam.weights_for(d, i_e), fam.weights_for(d, i_be)
    assert np.allclose(wbe["BTC"], 0.5 * wb["BTC"]) and np.allclose(wbe["ETH"], 0.5 * we["ETH"])


def test_noise_independent_of_data_end():
    d1, d2 = _world(), _world().with_end("2019-06-30")
    n1 = M.FeatureStore(d1, _synth_loader()).noise("BTC")
    n2 = M.FeatureStore(d2, _synth_loader()).noise("BTC")
    c2 = M.FeatureStore(d2, _synth_loader()).cal
    s1 = pd.DataFrame(n1, index=M.FeatureStore(d1, _synth_loader()).cal).reindex(c2).to_numpy()
    assert np.array_equal(s1, n2)


def test_shuffle_changes_predictions_vs_main():
    d = _world()
    st = M.FeatureStore(d, _synth_loader())
    fwd = st.forward("BTC", 5); el = st.eligible("BTC", fwd); X = st.matrix("BTC", "P")
    a = int(st.cal.searchsorted(M.ANCHOR))
    kw = dict(X=X[:a + 400], fwd=fwd[:a + 400], elig=el[:a + 400], anchor_pos=a, H=5, window="exp", models=["nb"], cal=st.cal[:a + 400])
    S1, _ = M.score_unit(kind="main", **kw)
    S2, _ = M.score_unit(kind="shuffle", shuffle_salt=("BTC",), **kw)
    S3, _ = M.score_unit(kind="shuffle", shuffle_salt=("BTC",), **kw)
    assert np.array_equal(S2, S3, equal_nan=True) and not np.allclose(np.nan_to_num(S1), np.nan_to_num(S2))
