import os

import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.families import cross_section as X
from tests.search_helpers import make_data

NC = 14


def synth_extras(sd, seed=11, n=NC, start="2016-01-01", end="2023-12-31", glitch=True):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="1D", tz="UTC")
    names = ["btc", "eth", "sol", "xrp", "ada", "ltc", "dot"] + [f"c{i:02d}" for i in range(n - 7)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.0005, 0.05, (len(idx), n)), axis=0)), index=idx, columns=names)
    if glitch:
        close.iloc[900:, 8] *= 5000.0                      # a price-base discontinuity (return > +900%)
    close.iloc[:300, 10:] = np.nan                         # late listings
    close.iloc[2000:, 12] = np.nan                         # a dead coin
    mc = close * rng.uniform(1e5, 1e7, n)[None, :]
    vol = pd.DataFrame(rng.uniform(2e6, 5e7, (len(idx), n)), index=idx, columns=names)
    rank = mc.rank(axis=1, ascending=False)
    sd.add_extra("xs_close", close); sd.add_extra("xs_mcap", mc); sd.add_extra("xs_vol", vol); sd.add_extra("xs_rank", rank)
    return sd


@pytest.fixture(scope="module")
def sdata():
    sd = base.SearchData(make_data(extra_assets=("ETH",), seed=3))
    return synth_extras(sd)


@pytest.fixture(scope="module")
def trial(sdata):
    return X.FAMILY.generate(sdata)


def test_grid_counts_unique():
    p = X.all_params()
    assert len(p) == 12000 and len(X.sort_specs()) == 40 and len(X.PICKSETS) == 25
    assert len({base.param_hash(x) for x in p}) == len(p)
    assert sum(s["venue"] == "firi" for s in p) == 40 * 3 * 3 * 4
    assert all(s["k"] <= s["U"] // 2 or s["venue"] == "firi" for s in p)


def test_trialset_shape_bounds_and_end(trial):
    assert trial.n == 12000 and trial.returns.index.max() == base.SEARCH_END and len(trial.returns) == 2191
    assert trial.meta["n_nan_filled"].sum() == 0
    e = trial.exposure.to_numpy()
    assert e.min() >= -1e-9 and e.max() <= 1.0 + 1e-6
    assert list(trial.meta.index[:2]) == ["cross_section:00000", "cross_section:00001"]
    assert (trial.turnover.iloc[0].to_numpy() <= 1.0 + 1e-6).all()          # entry from cash


def test_glitch_return_zeroed(sdata):
    P = X._load_extras(sdata)
    assert P.n_glitch >= 1
    assert P.ret.max().max() <= X.GLITCH + 1e-9
    assert P.price.max().max() < 1e6                                           # price rebuilt without the 5000x jump


def _decisions(sd, spec, cut=None):
    P = X._load_extras(sd)
    ctx = X.Ctx(P)
    S = X.score(P, spec)
    PW = X.pick_tensor(S, ctx.elig, ctx.d_rows)
    return P, ctx, S, PW


@pytest.mark.parametrize("spec", [dict(sort="mom", p1=30, p2=7), dict(sort="momra", p1=30, p2=0), dict(sort="lowvol", p1=30, p2=0),
                                  dict(sort="small", p1=0, p2=0), dict(sort="vshockhi", p1=7, p2=90),
                                  dict(sort="nearhigh", p1=90, p2=0), dict(sort="liqhi", p1=30, p2=0),
                                  dict(sort="rand1", p1=0, p2=0), dict(sort="rev", p1=3, p2=0)])
def test_lookahead_perturbing_future_does_not_change_past(spec):
    cut = pd.Timestamp("2021-03-15", tz="UTC")
    sd1 = synth_extras(base.SearchData(make_data(seed=3)))
    sd2 = synth_extras(base.SearchData(make_data(seed=3)))
    rng = np.random.default_rng(0)
    for k in ("xs_close", "xs_mcap", "xs_vol", "xs_rank"):
        df = sd2.extra[k].copy()
        fut = df.index > cut
        df.loc[fut] = df.loc[fut].to_numpy() * np.exp(rng.normal(0, 0.5, (fut.sum(), df.shape[1])))
        sd2.extra[k] = df
    P1, c1, S1, PW1 = _decisions(sd1, spec)
    P2, c2, S2, PW2 = _decisions(sd2, spec)
    n = (P1.index[c1.d_rows] <= cut).sum()                                      # decisions up to and including the cut
    assert n > 1000
    assert np.array_equal(PW1[:n], PW2[:n])
    assert np.array_equal(c1.G[:n], c2.G[:n])
    # decisions after the cut do change (the perturbation is not vacuous)
    assert not np.array_equal(PW1[n + 30:], PW2[n + 30:])


def test_assert_causal_multiple_cuts(sdata):
    base.assert_causal(X.FAMILY, sdata, cuts=("2019-06-30", "2021-06-30", "2022-12-31"))


def test_universe_equals_data_universe_at():
    pytest.importorskip("pyarrow")
    from cre.datasets import spot_daily_wide as W
    if not (W.DATA / "universe" / "pit_top150_daily.parquet").exists():
        pytest.skip("no data on disk")
    sd = base.SearchData(make_data(extra_assets=("ETH",)))
    P = X._load_extras(sd)
    E = X.eligibility(P)[("wide", 20)]
    rk = P.rank.to_numpy()
    for day in ("2019-03-05", "2020-08-17", "2022-01-10", "2023-06-01"):
        d = pd.Timestamp(day, tz="UTC")                                         # held day; decision at d-1
        i = P.index.get_loc(d - pd.Timedelta(days=1))
        expected = set(sd.universe_at(d, n=20, lag_days=1))
        by_rank = {c for c, r in zip(P.cols, rk[i]) if np.isfinite(r) and r <= 20}
        assert by_rank == expected
        assert {P.cols[j] for j in np.where(E[i])[0]} <= expected                 # liquidity floor / price may only remove coins


def test_kraken_list_matches_disk():
    from cre.datasets import spot_daily_wide as W
    d = W.DATA / "kraken"
    if not d.exists():
        pytest.skip("no data on disk")
    u = W.load_universe_daily(); a = set(u[u.time <= "2023-12-31"].asset.unique())
    bases = set()
    for f in os.listdir(d):
        n = f.replace(".parquet", "")
        for q in ("USDT", "USDC", "USD", "EUR"):
            if n.endswith(q):
                b = {"XBT": "BTC", "XDG": "DOGE"}.get(n[:-len(q)], n[:-len(q)]); bases.add(b.lower()); break
    assert tuple(sorted(bases & a)) == X.KRAKEN and len(X.KRAKEN) == 195


def test_independent_reconstruction_of_accounting(sdata):
    """Re-derive one config by a plain python loop (drift, turnover, gross) and compare with simulate()/generate()."""
    P = X._load_extras(sdata); ctx = X.Ctx(P)
    spec = dict(sort="mom", p1=30, p2=0)
    m = X.PICKSETS.index(("wide", 10, 3)); r = 7; g = 1
    gross, tov, expo, W = X.simulate(ctx, spec, [(m, r, g)], record=True)
    S = X.score(P, spec); PW = X.pick_tensor(S, ctx.elig, ctx.d_rows)
    A = len(P.cols); p = np.zeros(A); gprev = False
    for i in range(len(ctx.d_rows)):
        gon = bool(ctx.G[i, g]); flip = gon and not gprev
        refresh = flip or (ctx.dayord[i] % r == 0) or i == 0
        new = (PW[i, m].astype(float) if refresh else p) * gon
        assert np.allclose(W[i, 0], new, atol=1e-12)
        assert abs(tov[i, 0] - np.abs(new - p).sum()) < 1e-10
        assert abs(gross[i, 0] - (new * ctx.R[i]).sum()) < 1e-12
        p = new * (1 + ctx.R[i]) / (1 + (new * ctx.R[i]).sum()); gprev = gon


def test_weights_for_reproduces_generated_returns(sdata, trial):
    fam = X.FAMILY
    for i in (0, 77, 4321, 8000, 11999):
        cid = f"cross_section:{i:05d}"
        w = fam.weights_for(sdata, cid)
        P = X._load_extras(sdata)
        gross = (w.to_numpy() * P.ret.reindex(w.index).to_numpy()).sum(axis=1)
        # exact traded turnover = sum |new - drifted previous|
        prev = np.vstack([np.zeros((1, w.shape[1])), (w.to_numpy() * (1 + P.ret.reindex(w.index).to_numpy()))[:-1]])
        prev = prev / (1 + np.concatenate([[0.0], gross[:-1]]))[:, None]
        tov = np.abs(w.to_numpy() - prev).sum(axis=1)
        net = gross - tov * trial.cost_per_side
        np.testing.assert_allclose(net, trial.returns[cid].to_numpy(), atol=1e-8)


def test_gates_and_cash_semantics(sdata):
    P = X._load_extras(sdata); ctx = X.Ctx(P)
    # btc_ma200 gate off => zero exposure on those days (first 200 days have NaN MA => off)
    spec = dict(sort="mom", p1=30, p2=0)
    cfg = [(0, 1, 2)]
    _, _, e = X.simulate(ctx, spec, cfg)
    off = ~ctx.G[:, 2]
    assert np.all(e[off, 0] == 0.0)
    # a dead coin held at refresh is dropped at the next refresh (no weight on a coin without price at the decision)
    priced = P.price.notna().to_numpy()[ctx.d_rows]
    _, _, _, W = X.simulate(ctx, spec, [(0, 1, 0)], record=True)
    held_nopx = (W[:, 0, :] > 1e-12) & ~priced
    assert not held_nopx.any()                                                 # rebal=1 refreshes daily


def test_firi_and_kraken_filters(sdata):
    P = X._load_extras(sdata); ctx = X.Ctx(P)
    for v in ("firi", "kraken"):
        vm = X.venue_mask(P.cols, v)
        E = ctx.elig[(v, 7)] if v == "firi" else ctx.elig[(v, 50)]
        assert not E[:, ~vm].any()
