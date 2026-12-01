import numpy as np
import pandas as pd
import pytest

from cre.risk import RiskLimits, drawdown_throttle
from cre.search import base
from cre.search.families import momentum_vol as mv
from cre.search.runner import returns_from_weights
from tests.search_helpers import make_data


@pytest.fixture(scope="module")
def sdata():
    return base.SearchData(make_data(extra_assets=("ETH", "BNB", "XRP", "ADA", "LTC", "DOGE", "LINK"), vol=0.04, seed=3))


@pytest.fixture(scope="module")
def trial(sdata):
    return mv.FAMILY.generate(sdata)


def test_grid_counts_unique():
    p = mv.all_params()
    assert len(p) == 9072 and len(mv.core_combos()) == 1008
    assert len({base.param_hash(x) for x in p}) == len(p)
    assert sum(c["block"].startswith("A") for c in mv.core_combos()) == 240
    assert sum(c["block"].startswith("B") for c in mv.core_combos()) == 480
    assert sum(c["block"].startswith("C") for c in mv.core_combos()) == 288


def test_trialset_shape_and_search_end(trial):
    assert trial.n == 9072 and trial.returns.index.max() == base.SEARCH_END
    assert trial.meta["n_nan_filled"].sum() == 0
    assert (trial.exposure.to_numpy() <= 1.0 + 1e-6).all() and (trial.exposure.to_numpy() >= 0).all()
    assert list(trial.meta.index[:3]) == ["momentum_vol:00000", "momentum_vol:00001", "momentum_vol:00002"]


def test_lookahead_perturbing_future_does_not_change_past(sdata):
    cl = mv._full_close(sdata, "BTC")
    loop = mv._loop_index(sdata)
    combos = mv.core_combos()[::17] + [c for c in mv.core_combos() if c["th"] > 0][::23]
    w_full = mv.book_weights(cl, loop, combos)
    cut = pd.Timestamp("2021-03-15", tz="UTC")
    rng = np.random.default_rng(0)
    cl2 = cl.copy()
    fut = cl2.index > cut
    cl2[fut] = cl2[fut] * np.exp(rng.normal(0, 0.3, fut.sum()))
    w2 = mv.book_weights(cl2, loop, combos)
    # weight held over day t uses rows <= t-1: weights up to and including `cut` + 1 day are identical
    n = (loop <= cut + pd.Timedelta(days=1)).sum()
    assert np.array_equal(w_full[:n], w2[:n])
    assert not np.array_equal(w_full[n + 5:], w2[n + 5:])


def test_assert_causal_multiple_cuts(sdata):
    base.assert_causal(mv.FAMILY, sdata, cuts=("2019-06-30", "2021-06-30", "2022-12-31"))


def test_throttle_matches_cre_risk():
    rng = np.random.default_rng(5)
    idx = pd.date_range("2017-01-01", periods=900, freq="1D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.05, 900))), index=idx)
    pos = pd.Series((rng.random(900) > 0.3).astype(float), index=idx)         # decision at close t
    for th in (0.10, 0.20, 0.30):
        ref = drawdown_throttle(pos, close, RiskLimits(dd_limits=(th / 3, 2 * th / 3, th), kill_cooldown_bars=30))["position"]
        W0 = np.concatenate([[0.0], pos.to_numpy()[:-1]])[:, None]            # held over t = decision t-1
        r = close.pct_change().fillna(0.0).to_numpy()
        out = mv.throttle_apply(W0, r, np.array([th]))[:, 0]
        np.testing.assert_allclose(out[1:], ref.to_numpy()[:-1], atol=1e-12)


def test_rebalance_phase_and_hold(sdata):
    cl = mv._full_close(sdata, "BTC"); loop = mv._loop_index(sdata)
    c = mv._combo("A", "binary", L=30, skip=0, rebal=7)
    w = mv.book_weights(cl, loop, [c])[:, 0]
    dayord = (loop.asi8 // 86_400_000_000_000)
    # weight held over t may change only on day t where dayord[t-1] % 7 == 0
    chg = np.where(np.diff(w) != 0)[0] + 1
    assert all(dayord[t - 1] % 7 == 0 for t in chg)


def test_vol_sizing_bounds_and_nan(sdata):
    cl = mv._full_close(sdata, "ETH"); loop = mv._loop_index(sdata)
    cs = [mv._combo("C", "vm", est="std20", tv=0.5, p=2, cap=0.5, rebal=1)]
    w = mv.book_weights(cl, loop, cs)
    assert w.max() <= 0.5 + 1e-12 and w.min() >= 0 and np.isfinite(w).all()


def test_ew8_is_mean_of_books(sdata, trial):
    A = len(mv.ASSET_LABELS)
    for i in (0, 300, 700, 1007):
        cols = trial.returns.columns[i * A:(i + 1) * A]
        g = trial.gross()[cols]
        np.testing.assert_allclose(g.iloc[:, -1].to_numpy(), g.iloc[:, :-1].mean(axis=1).to_numpy(), atol=1e-12)
        np.testing.assert_allclose(trial.turnover[cols].astype(float).iloc[:, -1].to_numpy(),
                                   trial.turnover[cols].astype(float).iloc[:, :-1].mean(axis=1).to_numpy(), atol=1e-6)


def test_weights_for_reproduces_returns(sdata, trial):
    A = len(mv.ASSET_LABELS)
    core = mv.core_combos()
    ids = []
    for want in ("A_tsmom_binary", "B_tsmom_vt", "C_vol_managed"):
        for th_on in (False, True):
            k = next(i for i, c in enumerate(core) if c["block"] == want and (c["th"] > 0) == th_on and c["rebal"] > 0)
            ids += [k * A, k * A + A - 1]
    ret = sdata.close.pct_change(fill_method=None)
    for i in ids:
        cid = f"momentum_vol:{i:05d}"
        W = mv.FAMILY.weights_for(sdata, cid)
        chk = returns_from_weights(W, ret, trial.cost_per_side)
        assert np.max(np.abs(chk.to_numpy() - trial.returns[cid].to_numpy())) < 1e-8, cid


def test_search_data_truncation_asserted():
    with pytest.raises(base.SearchDisciplineError):
        base.SearchData(make_data(), end=pd.Timestamp("2024-06-30", tz="UTC"))
