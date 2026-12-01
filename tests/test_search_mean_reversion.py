import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.families import mean_reversion as mr
from cre.search.runner import returns_from_weights
from tests.search_helpers import make_data

ASSETS8 = ("ETH", "BNB", "XRP", "ADA", "LTC", "DOGE", "LINK")


def _hourly_synth(asset, data):
    """Synthetic hourly bars for BTC only (others: missing file -> flat books); truncated by SearchData.truncate."""
    if asset != "BTC":
        return None
    idx = pd.date_range("2020-06-01", "2023-12-31 23:00", freq="1h", tz="UTC")
    rng = np.random.default_rng(11)
    r = rng.normal(0, 0.006, len(idx))
    c = 9000 * np.exp(np.cumsum(r))
    o = np.concatenate([[9000.0], c[:-1]])
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998, "close": c}, index=idx)
    return data.truncate(df)


@pytest.fixture(scope="module")
def sdata():
    return base.SearchData(make_data(extra_assets=ASSETS8, vol=0.04, seed=5))


@pytest.fixture(scope="module")
def fam():
    return mr.MeanReversionFamily(hourly_loader=_hourly_synth)


@pytest.fixture(scope="module")
def trial(fam, sdata):
    return fam.generate(sdata)


def test_grid_counts_and_unique_hashes():
    p = mr.all_params()
    assert len(p) == mr.PLANNED_N == 13419
    assert len({base.param_hash(x) for x in p}) == len(p)
    assert len(mr.signal_specs("1d")) == 71 and len(mr.signal_specs("1h")) == 71
    assert len(mr.core_params("1d")) == 2982 and len(mr.core_params("1h")) == 1491
    assert sum(x["interval"] == "1d" for x in p) == 8946


# ---- signals vs naive loops --------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def px():
    rng = np.random.default_rng(2)
    idx = pd.date_range("2017-01-01", periods=600, freq="1D", tz="UTC")
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, 600))), index=idx)
    o = c.shift(1).fillna(100.0)
    h = np.maximum(o, c) * (1 + rng.uniform(0, 0.02, 600))
    l = np.minimum(o, c) * (1 - rng.uniform(0, 0.02, 600))
    return c, h, l


def test_rsi_matches_naive_wilder(px):
    c = px[0]; n = 5
    r = mr.rsi_wilder(c, n).to_numpy()
    v = c.to_numpy(); au = ad = None
    ref = np.full(len(v), np.nan)
    ups = np.zeros(len(v)); dns = np.zeros(len(v))
    for t in range(1, len(v)):
        d = v[t] - v[t - 1]
        up, dn = max(d, 0.0), max(-d, 0.0)
        if t == 1:
            au, ad = up, dn
        else:
            au = (1 - 1 / n) * au + up / n
            ad = (1 - 1 / n) * ad + dn / n
        if t >= n:
            ref[t] = 100 - 100 / (1 + au / ad)
    m = ~np.isnan(ref)
    # pandas ewm(adjust=False) seeds with the first value: same recursion
    assert np.allclose(r[m], ref[m], atol=1e-9)


def test_signals_against_naive(px):
    c, h, l = px
    specs = [mr._sig("zscore", n=10, k=1.5), mr._sig("bollinger", n=20, k=2.0), mr._sig("streak", m=3),
             mr._sig("ibs", theta=0.2), mr._sig("rev", n=3, k=1.0), mr._sig("rsi", n=5, theta=20)]
    E, X, F = mr.compute_signals(c, h, l, "1d", specs)
    v, hv, lv = c.to_numpy(), h.to_numpy(), l.to_numpy()
    lc = np.log(v)
    for t in range(80, 600):
        w = lc[t - 9:t + 1]
        z = (lc[t] - w.mean()) / w.std(ddof=1)
        assert E[t, 0] == (z < -1.5) and X[t, 0] == (z >= 0)
        w = v[t - 19:t + 1]
        assert E[t, 1] == (v[t] < w.mean() - 2.0 * w.std(ddof=1)) and X[t, 1] == (v[t] >= w.mean())
        assert E[t, 2] == bool(all(v[t - i] < v[t - i - 1] for i in range(3))) and X[t, 2] == (v[t] > v[t - 1])
        assert E[t, 3] == ((v[t] - lv[t]) / (hv[t] - lv[t]) < 0.2) and X[t, 3] == (v[t] > hv[t - 1])
        sig = np.std(v[t - 59:t + 1][1:] / v[t - 59:t + 1][:-1] - 1, ddof=1)   # 60 returns need 61 prices
        sig = np.std(v[t - 60:t + 1][1:] / v[t - 60:t + 1][:-1] - 1, ddof=1)
        assert E[t, 4] == (v[t] / v[t - 3] - 1 < -1.0 * sig * np.sqrt(3)) and X[t, 4] == (v[t] >= v[t - 3])


def test_ou_halflife_naive(px):
    c = px[0]; n = 5; L = 8 * n
    ok = mr.ou_halflife_ok(c, n, 4).to_numpy()
    x = np.log(c.to_numpy())
    for t in (60, 150, 400, 599):
        xs, xl = x[t - L + 1:t + 1], x[t - L:t]
        phi = np.cov(xs, xl, ddof=1)[0, 1] / np.var(xl, ddof=1)
        ref = (0 < phi < 1) and (-np.log(2) / np.log(phi) <= 4 * n)
        assert bool(ok[t]) == ref


# ---- state machine vs a naive per-config loop ---------------------------------------------------------------------------
def ref_run(c, l, u, E, X, F, cfg, j):
    sidx, filt, is_time, hold, stop, lim = (cfg[k][j] for k in ("sidx", "filt", "is_time", "hold", "stop", "lim"))
    T = len(c); pos = False; ep = 0.0; hb = 0
    w = np.zeros(T); g = np.zeros(T)
    for t in range(1, T):
        c1 = c[t - 1]
        newpos = pos; fill = False; exited = False
        if pos:
            ex = ((not is_time) and X[t - 1, sidx]) or (hold > 0 and hb >= hold) or (stop > 0 and c1 <= ep * (1 - stop))
            if ex:
                newpos = False
        else:
            if E[t - 1, sidx] and (F[t - 1] or not filt):
                if lim == 0:
                    newpos = True; ep = c1
                else:
                    L = c1 * (1 - lim)
                    if l[t] < L and u[t] < mr.FILL_PROB:
                        newpos = True; fill = True; ep = L
        r = c[t] / c1 - 1
        g[t] = (c[t] / ep - 1) if fill else (r if newpos else 0.0)
        hb = (hb + 1 if pos else 1) if newpos else 0
        w[t] = newpos; pos = newpos
    return w, g


def test_simulate_matches_reference(px):
    c, h, l = px
    iv = "1d"
    specs = mr.signal_specs(iv)
    E, X, F = mr.compute_signals(c, h, l, iv, specs)
    cores = mr.core_params(iv)
    rng = np.random.default_rng(4)
    pick = sorted(rng.choice(len(cores), 150, replace=False).tolist())
    pick += [i for i, k in enumerate(cores) if k["lim"] > 0][::40] + [i for i, k in enumerate(cores) if k["stop"] > 0][::40]
    sel = [cores[i] for i in pick]
    cfg = mr.cfg_arrays(sel, specs)
    cal = c.index
    u = mr.fill_uniform(cal, "BTC", iv)
    dob = np.arange(len(cal))
    out = mr.simulate(c.to_numpy(), l.to_numpy(), u, E, X, F, cfg, dob, len(cal), 1, keep_w=True)
    ntrades = 0
    for j in range(len(sel)):
        w, g = ref_run(c.to_numpy(), l.to_numpy(), u, E, X, F, cfg, j)
        assert np.array_equal(out["W"][:, j], w), sel[j]
        assert np.allclose(out["G"][1:, j], g[1:]), sel[j]
        to = np.abs(np.diff(np.concatenate([[0.0], w])))
        assert np.allclose(out["TO"][1:, j], to[1:])
        ntrades += int(w.sum() > 0)
    assert ntrades > 50
    assert any(k["lim"] > 0 for k in sel) and any(k["stop"] > 0 for k in sel)


def test_limit_fill_requires_trade_through_and_uses_improved_price():
    n = 10
    idx = pd.date_range("2017-01-01", periods=n, freq="1D", tz="UTC")
    c = np.array([100, 100, 100, 100, 100, 100, 100, 100, 100, 100], float)
    l = np.full(n, 99.5); l[5] = 98.9; l[6] = 98.9
    c[5] = 99.5
    E = np.zeros((n, 1), bool); E[4:7, 0] = True
    X = np.zeros((n, 1), bool); F = np.ones(n, bool)
    cfg = dict(sidx=np.array([0]), filt=np.array([False]), is_time=np.array([True]), hold=np.array([1]), stop=np.array([0.0]), lim=np.array([0.01]))
    u_all = np.zeros(n)                                     # always fills when touched
    out = mr.simulate(c, l, u_all, E, X, F, cfg, np.arange(n), n, 1, keep_w=True)
    # decision at t=4 (E[4]) -> limit 99.0 for t=5; low[5]=98.9 < 99 -> filled; gross = 99.5/99 - 1
    assert out["W"][5, 0] == 1 and out["G"][5, 0] == pytest.approx(99.5 / 99.0 - 1)
    # no trade-through (low[4]=99.5 > 99): no fill on t=4's order from E[3]=False anyway; check strictness at equality
    l2 = l.copy(); l2[5] = 99.0
    out2 = mr.simulate(c, l2, u_all, E, X, F, cfg, np.arange(n), n, 1, keep_w=True)
    assert out2["W"][5, 0] == 0
    out3 = mr.simulate(c, l, np.full(n, 0.9), E, X, F, cfg, np.arange(n), n, 1, keep_w=True)   # u >= 0.5: not filled
    assert out3["W"][5, 0] == 0


def test_fill_uniform_deterministic_and_data_end_independent():
    idx = pd.date_range("2017-01-01", "2023-12-31", freq="1D", tz="UTC")
    a = mr.fill_uniform(idx, "BTC", "1d"); b = mr.fill_uniform(idx[:500], "BTC", "1d")
    assert np.array_equal(a[:500], b) and 0.45 < a.mean() < 0.55 and a.min() >= 0 and a.max() < 1
    assert not np.array_equal(a, mr.fill_uniform(idx, "ETH", "1d"))


# ---- look-ahead -------------------------------------------------------------------------------------------------------
def test_lookahead_perturbing_future_does_not_change_past(px):
    c, h, l = px
    iv = "1d"
    cores = mr.core_params(iv)[::7]
    cut = 400
    def run(cc, hh, ll):
        specs = mr.signal_specs(iv)
        E, X, F = mr.compute_signals(cc, hh, ll, iv, specs)
        cfg = mr.cfg_arrays(cores, specs)
        u = mr.fill_uniform(cc.index, "BTC", iv)
        return mr.simulate(cc.to_numpy(), ll.to_numpy(), u, E, X, F, cfg, np.arange(len(cc)), len(cc), 1, keep_w=True)
    a = run(c, h, l)
    rng = np.random.default_rng(1)
    c2, h2, l2 = c.copy(), h.copy(), l.copy()
    f = np.exp(rng.normal(0, 0.3, len(c) - cut - 1))
    c2.iloc[cut + 1:] *= f; h2.iloc[cut + 1:] *= f; l2.iloc[cut + 1:] *= f
    b = run(c2, h2, l2)
    # weight held over bar cut+1 is decided with rows <= cut: identical; gross up to cut identical
    assert np.array_equal(a["W"][:cut + 1], b["W"][:cut + 1])
    assert np.array_equal(a["G"][:cut + 1], b["G"][:cut + 1])
    assert not np.array_equal(a["G"][cut + 5:], b["G"][cut + 5:])


def test_assert_causal_daily_and_hourly(fam, sdata, trial):
    base.assert_causal(fam, sdata, cuts=("2020-12-31", "2022-06-30"), full=trial)


def test_trialset_shape_nan_exposure(trial):
    assert trial.n == 13419 and trial.returns.index.max() == base.SEARCH_END and len(trial.returns) == 2191
    assert trial.meta["n_nan_filled"].sum() == 0
    e = trial.exposure.to_numpy()
    assert e.min() >= 0 and e.max() <= 1.0 + 1e-6
    assert list(trial.meta.index[:2]) == ["mean_reversion:00000", "mean_reversion:00001"]
    assert trial.meta["param_hash"].is_unique
    # the hourly block is flat for assets without a file; EW8 hourly = BTC/8
    to = trial.turnover.to_numpy()
    assert (to[:, :8946].sum() > 0)


def test_weights_for_reproduces_returns(fam, sdata, trial):
    p = mr.all_params()
    cands = [i for i, x in enumerate(p) if x["interval"] == "1d" and x["lim"] == 0 and x["asset"] in ("ETH", "EW8")]
    traded = [i for i in cands if trial.exposure.iloc[:, i].sum() > 0][::397][:6]
    assert len(traded) >= 4
    ret = sdata.returns
    for i in traded:
        cid = f"mean_reversion:{i:05d}"
        w = fam.weights_for(sdata, cid)
        got = returns_from_weights(w, ret, trial.cost_per_side)
        assert np.allclose(got.to_numpy(), trial.returns[cid].to_numpy(), atol=1e-8)
    with pytest.raises(NotImplementedError):
        fam.weights_for(sdata, "mean_reversion:%05d" % [i for i, x in enumerate(p) if x["interval"] == "1h"][0])
    lim_i = [i for i, x in enumerate(p) if x["interval"] == "1d" and x["lim"] > 0][0]
    with pytest.raises(NotImplementedError):
        fam.weights_for(sdata, "mean_reversion:%05d" % lim_i)


def test_search_end_assert(fam):
    raw = make_data(end="2025-06-30")
    with pytest.raises(base.SearchDisciplineError):
        base.SearchData(raw, end=pd.Timestamp("2024-03-01", tz="UTC"))
    d = base.SearchData(raw)
    t = fam.generate(d)
    assert t.returns.index.max() == base.SEARCH_END and d.close.index.max() == base.SEARCH_END
