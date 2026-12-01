"""Tests for cre/search/families/allocation_overlays.py: grid, signals vs naive loops, engine vs scalar simulation, closed forms,
null chain, look-ahead (future data changes nothing in the past), causality, weights_for, search-end assertion."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.families import allocation_overlays as AO
from cre.search.runner import returns_from_weights
from tests.search_helpers import make_data

COST = base.cost_per_side()


def make_sdata(seed=3, end="2023-12-31"):
    d = make_data(extra_assets=("ETH",), vol=0.035, seed=seed, phase_end=None, end=end)
    return base.SearchData(d)


@pytest.fixture(scope="module")
def sdata():
    return make_sdata()


@pytest.fixture(scope="module")
def fam():
    return AO.AllocationOverlaysFamily()


@pytest.fixture(scope="module")
def trial(fam, sdata):
    return fam.generate(sdata)


def idx_of(cid):
    return int(cid.split(":")[1])


def find(**kw):
    for i, c in enumerate(AO.catalog()):
        if all(c[k] == v for k, v in kw.items()):
            return i
    raise KeyError(kw)


# ---- grid ----------------------------------------------------------------------------------------------------------
def test_grid_counts_and_unique_hashes():
    cat = AO.catalog()
    assert len(cat) == AO.PLANNED_N == 2003
    assert AO.group_counts(cat) == dict(mix=380, dca=165, sma=180, dd=54, vol=72, null=1152)
    assert len({base.param_hash(c) for c in cat}) == len(cat)
    assert all(set(c) == set(AO._KEYS) for c in cat)
    # excluded a priori clones are absent
    assert not any(c["group"] == "mix" and c["expo"] == 1.0 and c["s_btc"] in (0.0, 1.0) and c["rebal"] != "none" for c in cat)


# ---- signals vs naive ----------------------------------------------------------------------------------------------
def test_sma_above_naive():
    rng = np.random.default_rng(0)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, 400))), index=pd.date_range("2020-01-01", periods=400, tz="UTC"))
    for n in (5, 20, 50):
        s = AO.sma_above(c, n).to_numpy()
        for t in range(400):
            if t < n - 1:
                assert np.isnan(s[t])
            else:
                assert s[t] == float(c.iloc[t] > np.mean(c.iloc[t - n + 1:t + 1]))


def test_dd_state_naive():
    rng = np.random.default_rng(1)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.05, 600))), index=pd.date_range("2020-01-01", periods=600, tz="UTC"))
    L, thr = 30, 0.2
    st = AO.dd_state(c, L, thr).to_numpy()
    s = 1.0
    seen_off = False
    for t in range(600):
        if t < L - 1:
            assert np.isnan(st[t]); continue
        dd = c.iloc[t] / c.iloc[t - L + 1:t + 1].max() - 1
        if s == 1.0 and dd < -thr:
            s = 0.0
        elif s == 0.0 and dd > -thr / 2:
            s = 1.0
        assert st[t] == s
        seen_off |= s == 0.0
    assert seen_off


def test_trailing_vol_naive():
    rng = np.random.default_rng(2)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, 200))), index=pd.date_range("2020-01-01", periods=200, tz="UTC"))
    v = AO.trailing_vol(c, 30).to_numpy()
    r = c.pct_change().to_numpy()
    assert np.isclose(v[100], np.std(r[71:101], ddof=1) * np.sqrt(365))
    assert np.isnan(v[20])


def test_signal_lag_is_one_day(sdata, fam):
    cal = base.search_calendar()
    ctx = AO._Ctx(sdata, cal, fam)
    raw = AO.sma_above(ctx.px["BTC"], 50)
    got = ctx.sma("BTC", 50)
    exp = raw.shift(1).reindex(cal).to_numpy()
    assert np.array_equal(np.nan_to_num(got, nan=-1), np.nan_to_num(exp, nan=-1))
    # the value used on the first window day is the one observed on 2017-12-31
    assert got[0] == raw.loc["2017-12-31"]


# ---- naive scalar simulator of the exact accounting ----------------------------------------------------------------
def naive_sim(R, blk):
    T, A = R.shape
    x = [0.0] * A; cash = 1.0
    prev_tau = [0.0] * A; prev_h = [0.0] * A
    gross, to, nd = [], [], 0.0
    for t in range(T):
        V = sum(x) + cash
        tg = list(blk["tau"][t])
        trig = bool(blk["per"][t]) or t == 0
        if blk["event"] and tg != prev_tau:
            trig = True
        if blk["band"] > 0:
            for a in range(A):
                if tg[a] > 0 and abs(x[a] / V - tg[a]) > blk["band"] * tg[a]:
                    trig = True
        if blk["is_dca"]:
            trig = False
        newx = [tg[a] * V for a in range(A)] if trig else list(x)
        b = min(blk["buys"][t], max(cash, 0.0)) if blk["buys"] is not None else 0.0
        newx = [newx[a] + b * blk["mix"][a] for a in range(A)]
        trade = sum(abs(newx[a] - x[a]) for a in range(A))
        h = [newx[a] / V for a in range(A)]
        gross.append(sum(h[a] * R[t, a] for a in range(A)))
        to.append(trade / V)
        nd = max(nd, abs(trade / V - sum(abs(h[a] - prev_h[a]) for a in range(A))))
        cash = V - sum(newx)
        x = [newx[a] * (1 + R[t, a]) for a in range(A)]
        prev_tau, prev_h = tg, h
    return np.array(gross), np.array(to), nd


@pytest.fixture(scope="module")
def ctx(sdata, fam):
    return AO._Ctx(sdata, base.search_calendar(), fam)


def sample_ids():
    cat = AO.catalog()
    ids = []
    for g, n in (("mix", 12), ("dca", 10), ("sma", 8), ("dd", 6), ("vol", 8), ("null", 8)):
        gi = [i for i, c in enumerate(cat) if c["group"] == g]
        ids += list(np.random.default_rng(5).choice(gi, n, replace=False))
    # make sure special ones are in
    ids += [find(group="mix", s_btc=0.5, expo=0.5, rebal="band20"), find(group="mix", s_btc=0.5, expo=1.0, rebal="quarterly"),
            find(group="dca", dca_freq="weekly", dca_months=6, dca_start="2018-01-01", s_btc=0.5),
            find(group="sma", asset="MIX", sma_n=50, risk_frac=0.25, rebal="monthly")]
    return [int(i) for i in ids]


def test_engine_matches_naive_scalar_simulation(ctx):
    T = len(ctx.dates)
    cat = AO.catalog()
    ids = sample_ids()
    blocks = [AO.build_one(ctx, cat[i], T) for i in ids]
    res = AO.run_engine(ctx.R, blocks)
    for j, b in enumerate(blocks):
        g, to, nd = naive_sim(ctx.R, b)
        assert np.allclose(res["gross"][:, j], g, atol=1e-12), cat[ids[j]]
        assert np.allclose(res["turnover"][:, j], to, atol=1e-12), cat[ids[j]]
        assert np.isclose(res["naive_diff"][j], nd, atol=1e-12)


def test_batch_equals_single_configs(ctx):
    cat = AO.catalog(); T = len(ctx.dates)
    ids = sample_ids()[:15]
    both = AO.run_engine(ctx.R, [AO.build_one(ctx, cat[i], T) for i in ids])
    for j, i in enumerate(ids):
        one = AO.run_engine(ctx.R, [AO.build_one(ctx, cat[i], T)])
        assert np.allclose(one["gross"][:, 0], both["gross"][:, j], atol=1e-13)
        assert np.allclose(one["turnover"][:, 0], both["turnover"][:, j], atol=1e-13)


# ---- closed forms ----------------------------------------------------------------------------------------------------
def test_buy_and_hold_btc_closed_form(trial, sdata):
    i = find(group="mix", s_btc=1.0, expo=1.0, rebal="none")
    cid = f"allocation_overlays:{i:05d}"
    r = sdata.returns["BTC"].reindex(trial.returns.index).fillna(0.0)
    to = trial.turnover[cid].astype(float)
    assert np.isclose(to.iloc[0], 1.0) and to.iloc[1:].abs().max() == 0.0
    exp = r.copy(); exp.iloc[0] -= COST
    assert np.allclose(trial.returns[cid].to_numpy(), exp.to_numpy(), atol=1e-12)
    assert np.isclose(trial.exposure[cid].astype(float).min(), 1.0)


def test_mix_no_rebalance_wealth_closed_form(trial, sdata):
    i = find(group="mix", s_btc=0.5, expo=1.0, rebal="none")
    cid = f"allocation_overlays:{i:05d}"
    cp = sdata.close.loc["2017-12-31":"2023-12-31"]
    w = 0.5 * cp["BTC"] / cp["BTC"].iloc[0] + 0.5 * cp["ETH"] / cp["ETH"].iloc[0]
    g = trial.gross()[cid]
    assert np.isclose((1 + g).prod(), w.iloc[-1], rtol=1e-9)
    assert trial.turnover[cid].astype(float).iloc[1:].abs().max() == 0.0


def test_daily_rebalanced_mix_turnover_closed_form(trial, sdata):
    i = find(group="mix", s_btc=0.5, expo=1.0, rebal="daily")
    cid = f"allocation_overlays:{i:05d}"
    r = sdata.returns[["BTC", "ETH"]].reindex(trial.returns.index).fillna(0.0)
    rb, re_ = r["BTC"].to_numpy()[:-1], r["ETH"].to_numpy()[:-1]
    G = 1 + 0.5 * rb + 0.5 * re_
    drift_b = 0.5 * (1 + rb) / G
    exp_to = 2 * np.abs(drift_b - 0.5)
    got = trial.turnover[cid].astype(float).to_numpy()
    assert np.isclose(got[0], 1.0)
    assert np.allclose(got[1:], exp_to, atol=1e-6)  # float32 storage
    assert np.allclose(trial.gross()[cid].to_numpy(), 0.5 * r["BTC"] + 0.5 * r["ETH"], atol=1e-6)


def test_cash_fraction_scales_btc_hold(trial, sdata):
    i = find(group="mix", s_btc=1.0, expo=0.5, rebal="daily")
    cid = f"allocation_overlays:{i:05d}"
    r = sdata.returns["BTC"].reindex(trial.returns.index).fillna(0.0)
    assert np.allclose(trial.gross()[cid].to_numpy(), 0.5 * r.to_numpy(), atol=1e-6)


def test_band_rebalance_triggers_only_outside_band(ctx):
    T = len(ctx.dates); cat = AO.catalog()
    i = find(group="mix", s_btc=0.5, expo=1.0, rebal="band20")
    blk = AO.build_one(ctx, cat[i], T)
    res = AO.run_engine(ctx.R, [blk], keep_weights=True)
    W = res["weights"][:, 0, :]
    to = res["turnover"][:, 0]
    traded = np.where(to > 1e-12)[0]
    assert traded[0] == 0 and len(traded) > 1
    # after every trade the weights are back at 50/50; between trades the drifted BTC weight stays inside 0.4..0.6 (+one day of drift)
    for t in traded:
        assert np.allclose(W[t], [0.5, 0.5], atol=1e-12)
    inside = np.setdiff1d(np.arange(1, T), traded)
    assert (np.abs(W[inside, 0] - 0.5) <= 0.1 + 1e-12).all()


def test_dca_buys_sum_to_one_and_hold(ctx):
    T = len(ctx.dates); cat = AO.catalog()
    for kw in (dict(dca_freq="weekly", dca_months=12), dict(dca_freq="monthly", dca_months=6), dict(dca_freq="lump", dca_months=0),
               dict(dca_freq="weekly", dca_months=36)):
        i = find(group="dca", dca_start="2019-01-01", s_btc=0.5, **kw)
        blk = AO.build_one(ctx, cat[i], T)
        assert np.isclose(blk["buys"].sum(), 1.0)
        first = np.argmax(blk["buys"] > 0)
        assert ctx.dates[first] == pd.Timestamp("2019-01-01", tz="UTC")
        res = AO.run_engine(ctx.R, [blk])
        assert res["exposure"][:first, 0].max() == 0.0          # flat before the start (cash)
        # last-buy exposure == 1, then no further trades
        last = np.where(blk["buys"] > 0)[0][-1]
        assert np.isclose(res["exposure"][last, 0], 1.0, atol=1e-9)
        assert np.abs(res["turnover"][last + 1:, 0]).max() < 1e-12
    n = len(np.where(AO.build_one(ctx, cat[find(group="dca", dca_start="2018-01-01", s_btc=1.0, dca_freq="weekly", dca_months=12)], T)["buys"] > 0)[0])
    assert n == 52


def test_dca_exposure_increases_monotonically_in_weight_terms_not_required_but_cash_never_negative(ctx):
    T = len(ctx.dates); cat = AO.catalog()
    i = find(group="dca", dca_start="2018-01-01", s_btc=1.0, dca_freq="monthly", dca_months=24)
    res = AO.run_engine(ctx.R, [AO.build_one(ctx, cat[i], T)])
    assert (res["exposure"] <= 1.0 + 1e-9).all()


def test_sma_overlay_weights(ctx):
    T = len(ctx.dates); cat = AO.catalog()
    i = find(group="sma", asset="BTC", sma_n=50, risk_frac=0.25, rebal="event")
    blk = AO.build_one(ctx, cat[i], T)
    ab = ctx.sma("BTC", 50)
    exp = np.where(ab == 1.0, 1.0, 0.25)
    assert np.allclose(blk["tau"][:, 0], exp) and (blk["tau"][:, 1] == 0).all()
    j = find(group="sma", asset="MIX", sma_n=50, risk_frac=0.0, rebal="event")
    b2 = AO.build_one(ctx, cat[j], T)
    assert np.allclose(b2["tau"][:, 0], 0.5 * (ctx.sma("BTC", 50) == 1.0))
    assert np.allclose(b2["tau"][:, 1], 0.5 * (ctx.sma("ETH", 50) == 1.0))
    assert b2["tau"].sum(axis=1).max() <= 1.0 + 1e-12


def test_vol_overlay_cap_and_weight(ctx):
    T = len(ctx.dates); cat = AO.catalog()
    i = find(group="vol", asset="BTC", vol_window=30, vol_target=0.4, rebal="weekly")
    blk = AO.build_one(ctx, cat[i], T)
    v = ctx.vol("BTC", 30)
    assert np.allclose(blk["tau"][:, 0], np.minimum(1.0, 0.4 / v))
    assert blk["tau"].max() <= 1.0 and not blk["event"]
    res = AO.run_engine(ctx.R, [blk])
    # trades only on Mondays (and the first day)
    tr = np.where(res["turnover"][:, 0] > 1e-12)[0]
    assert all(ctx.dates[t].dayofweek == 0 or t == 0 for t in tr)


# ---- null block ----------------------------------------------------------------------------------------------------
def test_null_chain_statistics_and_prefix_independence(fam):
    s_long = AO.null_states(fam.rng("x"), 0.5, 100.0, 5000)
    s_short = AO.null_states(fam.rng("x"), 0.5, 100.0, 1000)
    assert np.array_equal(s_long[:1000], s_short)
    tot = np.concatenate([AO.null_states(fam.rng(f"k{k}"), 0.3, 50.0, 4000) for k in range(40)])
    assert abs(tot.mean() - 0.3) < 0.03
    flips = np.mean([np.abs(np.diff(AO.null_states(fam.rng(f"c{k}"), 0.5, 20.0, 4000))).mean() for k in range(40)])
    assert abs(flips - 2 / 20.0) < 0.01           # on+off cycle every ~20 days => 2 flips per cycle


def test_null_independent_of_prices(fam):
    a = make_sdata(seed=3); b = make_sdata(seed=99)
    cal = base.search_calendar()
    ca, cb = AO._Ctx(a, cal, fam), AO._Ctx(b, cal, fam)
    i = find(group="null", asset="BTC", null_e=0.5, null_cycle=50, rep=3)
    ta = AO.build_one(ca, AO.catalog()[i], len(cal))["tau"]
    tb = AO.build_one(cb, AO.catalog()[i], len(cal))["tau"]
    assert np.array_equal(ta, tb)


# ---- trial set, ranges, failures ------------------------------------------------------------------------------------
def test_trialset_shape_and_ranges(trial):
    assert trial.n == 2003 and trial.returns.shape == (2191, 2003)
    assert trial.returns.index[0] == pd.Timestamp("2018-01-01", tz="UTC") and trial.returns.index[-1] == pd.Timestamp("2023-12-31", tz="UTC")
    assert np.isfinite(trial.returns.to_numpy()).all()
    ex = trial.exposure.to_numpy()
    assert ex.min() >= -1e-9 and ex.max() <= 1.0 + 1e-6
    assert (trial.meta["n_nan_filled"] == 0).all()
    assert trial.meta["param_hash"].is_unique
    assert "naive_turnover_max_abs_diff" in trial.meta
    assert list(trial.meta["p_group"].unique()) == ["mix", "dca", "sma", "dd", "vol", "null"]
    # cost recomputation identity
    assert np.allclose(trial.recost(1.0).to_numpy(), trial.returns.to_numpy(), atol=1e-7)


def test_dca_configs_flat_before_start(trial):
    i = find(group="dca", dca_start="2022-01-01", s_btc=1.0, dca_freq="lump", dca_months=0)
    cid = f"allocation_overlays:{i:05d}"
    pre = trial.returns.loc[:"2021-12-31", cid]
    assert (pre == 0).all()
    assert trial.meta.loc[cid, "n_active_days"] == 730


# ---- causality / look-ahead ------------------------------------------------------------------------------------------
def test_assert_causal(fam, sdata, trial):
    base.assert_causal(fam, sdata, cuts=("2021-06-30",), full=trial)


def test_lookahead_perturbing_future_changes_nothing_in_past(fam, sdata, trial):
    cut = pd.Timestamp("2021-03-31", tz="UTC")
    rng = np.random.default_rng(11)
    d2 = {}
    for a, df in sdata.ohlcv.items():
        df = df.copy()
        m = df.index > cut
        df.loc[m, ["open", "high", "low", "close"]] = df.loc[m, ["open", "high", "low", "close"]].to_numpy() * rng.uniform(0.3, 3.0, (m.sum(), 1))
        d2[a] = df
    t2 = fam.generate(base.SearchData(d2))
    a = trial.returns.loc[:cut].to_numpy(); b = t2.returns.loc[:cut].to_numpy()
    assert np.allclose(a, b, atol=1e-12)
    # held weights of individual configs also unchanged up to the cut
    for i in sample_ids()[::6]:
        cid = f"allocation_overlays:{i:05d}"
        w1 = fam.weights_for(sdata, cid).loc[base.ANALYSIS_START:cut]
        w2 = fam.weights_for(base.SearchData(d2), cid).loc[base.ANALYSIS_START:cut]
        assert np.allclose(w1.to_numpy(), w2.to_numpy(), atol=1e-12)


def test_search_end_assert(fam):
    d = make_data(phase_end="2024-03-01")
    with pytest.raises(Exception):
        base.SearchData(d, end=pd.Timestamp("2024-03-01", tz="UTC"))


# ---- weights_for ------------------------------------------------------------------------------------------------------
def test_weights_for_reproduces_gross_and_integrity_compatible_configs(fam, sdata, trial):
    ret = sdata.close.pct_change(fill_method=None)
    cat = AO.catalog()
    checked = 0
    for i in sample_ids():
        cid = f"allocation_overlays:{i:05d}"
        W = fam.weights_for(sdata, cid)
        assert list(W.columns) == list(sdata.close.columns)
        cal = base.search_calendar()
        w = W.reindex(cal).fillna(0.0)
        gross = (w[["BTC", "ETH"]].to_numpy() * ret.reindex(cal)[["BTC", "ETH"]].fillna(0.0).to_numpy()).sum(axis=1)
        assert np.allclose(gross, trial.gross()[cid].to_numpy(), atol=1e-6), cat[i]
        nd = float(trial.meta.loc[cid, "naive_turnover_max_abs_diff"])
        chk = returns_from_weights(W, ret, trial.cost_per_side)
        diff = float(np.max(np.abs(chk.to_numpy() - trial.returns[cid].to_numpy())))
        if nd < 1e-9:            # integrity-compatible config: the runner's naive check reproduces the stored returns
            assert diff < 1e-6
            checked += 1
    assert checked >= 2
    i = find(group="mix", s_btc=1.0, expo=1.0, rebal="none")
    cid = f"allocation_overlays:{i:05d}"
    chk = returns_from_weights(fam.weights_for(sdata, cid), ret, trial.cost_per_side)
    assert np.max(np.abs(chk.to_numpy() - trial.returns[cid].to_numpy())) < 1e-6


def test_flat_when_assets_missing(fam):
    d = make_data(extra_assets=())
    # ETH missing: configs on ETH stay in the matrix as flat columns
    t = fam.generate(base.SearchData(d))
    assert t.n == 2003
    i = find(group="sma", asset="ETH", sma_n=50, risk_frac=0.0, rebal="event")
    assert t.meta.iloc[i]["failed"]
    assert (t.returns.iloc[:, i] == 0).all()
