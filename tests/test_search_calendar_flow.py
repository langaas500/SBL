"""Tests for cre/search/families/calendar_flow.py: grid counts, signals vs naive loops, hourly aggregation, look-ahead, causality, weights."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.families import calendar_flow as CF
from cre.search.runner import returns_from_weights
from tests.search_helpers import make_data

OTHER = ("ETH", "BNB", "XRP", "ADA", "LTC")


def _hourly_raw(asset_seed: int, start="2017-09-01", end="2023-12-31 23:00"):
    idx = pd.date_range(start, end, freq="1h", tz="UTC")
    rng = np.random.default_rng(100 + asset_seed)
    r = rng.normal(0, 0.006, len(idx))
    c = 5000 * np.exp(np.cumsum(r))
    v = rng.uniform(50, 150, len(idx)) * (1 + 0.5 * np.abs(r) / 0.006)
    tb = v * np.clip(rng.normal(0.5, 0.08, len(idx)) + 2.0 * r, 0.05, 0.95)
    tr = rng.integers(500, 1500, len(idx)).astype(float)
    return pd.DataFrame({"close": c, "volume": v, "quote_volume": v * c, "trades": tr, "taker_buy_base": tb}, index=idx)


_RAW = {a: _hourly_raw(i) for i, a in enumerate(CF.ASSETS)}


def synth_loader(asset, data):
    raw = _RAW.get(asset)
    return None if raw is None else data.truncate(raw)


def make_sdata():
    d = make_data(extra_assets=OTHER, vol=0.035, seed=5)
    for a, df in d.items():
        rng = np.random.default_rng(abs(hash(a)) % 1000)
        df["volume"] = rng.uniform(500, 1500, len(df)) * (1 + 3 * np.abs(df["close"].pct_change().fillna(0)))
    return base.SearchData(d)


@pytest.fixture(scope="module")
def sdata():
    return make_sdata()


@pytest.fixture(scope="module")
def fam():
    return CF.CalendarFlowFamily(hourly_loader=synth_loader)


@pytest.fixture(scope="module")
def trial(fam, sdata):
    return fam.generate(sdata)


# ---- grid ---------------------------------------------------------------------------------------------------------------------
def test_grid_counts_and_unique_hashes():
    cores = CF.core_params()
    assert len(cores) == CF.PLANNED_CORES == 1137
    p = CF.all_params()
    assert len(p) == CF.PLANNED_N == 3411
    assert len({base.param_hash(x) for x in p}) == len(p)
    cnt = {}
    for c in cores:
        cnt[c["block"]] = cnt.get(c["block"], 0) + 1
    assert cnt == dict(A=336, D=72, B=254, C=96, E=78, F=79, G=114, H=108)
    assert sum(CF.is_hourly(c) for c in cores) == 336 + 72 + 96
    assert len(p) % 3 == 0 and [x["asset"] for x in p[:3]] == ["BTC", "ETH", "EW6"]


# ---- calendar signals vs naive ------------------------------------------------------------------------------------------------
def test_calendar_signals_against_naive():
    idx = pd.date_range("2017-01-01", "2023-12-31", freq="1D", tz="UTC")
    import calendar as cal
    for core in CF.core_params():
        if core["block"] not in ("B", "C", "H") or core["model"] == "halv" and False:
            continue
        got = CF.calendar_signal(core, idx)
        exp = []
        for d in idx:
            dim = cal.monthrange(d.year, d.month)[1]
            m = core["model"]
            if m == "dow":
                e = bool((core["mask"] >> d.weekday()) & 1)
            elif m in ("tom_in", "tom_out"):
                w = d.day > dim - core["n"] or d.day <= core["m"]
                e = w if m == "tom_in" else not w
            elif m in ("moy_in", "moy_out"):
                w = d.month == core["n"]; e = w if m == "moy_in" else not w
            elif m in ("qtr_in", "qtr_out"):
                w = (d.month - 1) // 3 + 1 == core["n"]; e = w if m == "qtr_in" else not w
            elif m == "halv":
                last = [h for h in CF.HALVINGS if h <= d]
                ds = (d - last[-1]).days
                e = 30 * core["n"] <= ds < 30 * (core["n"] + core["m"])
            else:
                md = (d.month, d.day); n = core["n"]
                w = {1: md >= (12, 24), 2: md >= (12, 24) or md <= (1, 2), 3: md >= (12, 15) or md <= (1, 5)}[n]
                e = w if m == "hol_in" else not w
            exp.append(e)
        assert (got == np.array(exp)).all(), core


def test_hour_patterns():
    p = CF.hour_pattern(CF._c("A", "hod_in", s=22, h=4))
    assert list(np.where(p)[0]) == [0, 1, 22, 23]
    p = CF.hour_pattern(CF._c("A", "hod_out", s=22, h=4))
    assert list(np.where(~p)[0]) == [0, 1, 22, 23]
    p = CF.hour_pattern(CF._c("D", "fund_all", s=-1, h=2))
    assert list(np.where(p)[0]) == [0, 7, 8, 15, 16, 23]
    p = CF.hour_pattern(CF._c("D", "fund_00", s=-4, h=4))
    assert list(np.where(p)[0]) == [20, 21, 22, 23]


# ---- daily signals vs naive ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def feat():
    cal = pd.date_range("2017-01-01", "2019-12-31", freq="1D", tz="UTC")
    rng = np.random.default_rng(9)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, len(cal)))), index=cal)
    v = pd.Series(rng.uniform(10, 100, len(cal)), index=cal)
    v.iloc[:30] = np.nan
    fl = pd.DataFrame({"volume": v * 2, "taker_buy_base": v * rng.uniform(0.3, 0.7, len(cal)), "quote_volume": v * c,
                       "trades": rng.integers(100, 900, len(cal)).astype(float)}, index=cal)
    return CF.DailyFeatures(c, v, fl, cal), c, v, fl


def _naive_shift_hold(sig):
    return np.concatenate([[False], np.asarray(sig, bool)[:-1]])


def test_obv_signals_naive(feat):
    F, c, v, fl = feat
    cv, vv = c.to_numpy(), v.to_numpy()
    T = len(cv)
    obv = np.zeros(T); acc = 0.0
    for t in range(1, T):
        s = np.sign(cv[t] - cv[t - 1])
        acc += s * (0.0 if np.isnan(vv[t]) else vv[t]); obv[t] = acc
    for model in ("obv_up", "obv_confirm", "obv_bulldiv", "obv_nobear"):
        for n in (5, 20):
            sig = np.zeros(T, bool)
            for t in range(n, T):
                if np.isnan(vv[t - n:t + 1]).any():
                    continue
                ou = obv[t] > obv[t - n]; pu = cv[t] > cv[t - n]
                sig[t] = {"obv_up": ou, "obv_confirm": ou and pu, "obv_bulldiv": ou and not pu, "obv_nobear": not ((not ou) and pu)}[model]
            got = CF.daily_signal(CF._c("F", model, n=n), F)
            assert (got == _naive_shift_hold(sig)).all(), (model, n)
    n = 10
    sig = np.zeros(T, bool)
    for t in range(n, T):
        if np.isnan(vv[t - n:t + 1]).any():
            continue
        sig[t] = obv[t] > obv[t - n + 1:t + 1].mean()
    assert (CF.daily_signal(CF._c("F", "obv_sma", n=n), F) == _naive_shift_hold(sig)).all()


def test_vsurge_naive(feat):
    F, c, v, fl = feat
    cv, vv = c.to_numpy(), v.to_numpy(); T = len(cv)
    n, thr, sg, h = 10, 1.5, 1, 3
    trig = np.zeros(T, bool)
    for t in range(n + 1, T):
        b = vv[t - n:t]
        if np.isnan(b).any() or np.isnan(vv[t]):
            continue
        trig[t] = vv[t] / b.mean() > thr and sg * (cv[t] / cv[t - 1] - 1) > 0
    w = np.zeros(T, bool)
    for t in range(T):
        w[t] = trig[max(0, t - h):t].any()
    got = CF.daily_signal(CF._c("F", "vsurge", n=n, thr=thr, sign=sg, h=h), F)
    assert (got == w).all() and w.sum() > 0


def test_flow_signals_naive(feat):
    F, c, v, fl = feat
    T = len(c)
    tbr = (fl["taker_buy_base"] / fl["volume"]).to_numpy()
    n, thr, sg = 20, 0.5, -1
    sig = np.zeros(T, bool)
    for t in range(n - 1, T):
        x = tbr[t - n + 1:t + 1]
        if np.isnan(x).any():
            continue
        z = (tbr[t] - x.mean()) / x.std(ddof=1)
        sig[t] = sg * z > thr
    assert (CF.daily_signal(CF._c("E", "tbr_z", n=n, thr=thr, sign=sg), F) == _naive_shift_hold(sig)).all()
    n, thr, sg = 5, 0.01, 1
    tb = fl["taker_buy_base"].to_numpy(); vol = fl["volume"].to_numpy()
    sig = np.zeros(T, bool)
    for t in range(n - 1, T):
        a, b = tb[t - n + 1:t + 1], vol[t - n + 1:t + 1]
        if np.isnan(a).any() or np.isnan(b).any():
            continue
        sig[t] = sg * (2 * a.sum() - b.sum()) / b.sum() > thr
    assert (CF.daily_signal(CF._c("E", "imb", n=n, thr=thr, sign=sg), F) == _naive_shift_hold(sig)).all()
    n, thr, sg = 10, 0.0, 1
    ats = np.log((fl["quote_volume"] / fl["trades"]).to_numpy())
    sig = np.zeros(T, bool)
    for t in range(n - 1, T):
        x = ats[t - n + 1:t + 1]
        if np.isnan(x).any():
            continue
        sig[t] = sg * (ats[t] - x.mean()) / x.std(ddof=1) > thr
    assert (CF.daily_signal(CF._c("E", "tsz", n=n, thr=thr, sign=sg), F) == _naive_shift_hold(sig)).all()


def test_dmom_naive(feat):
    F, c, v, fl = feat
    cv = c.to_numpy(); T = len(cv)
    n, thr, sg = 2, 0.02, -1
    sig = np.zeros(T, bool)
    for t in range(n + 1, T):
        sig[t] = sg * (cv[t - 1] / cv[t - 1 - n] - 1) > thr
    assert (CF.daily_signal(CF._c("G", "dmom", n=n, thr=thr, sign=sg), F) == sig).all()


# ---- hourly engine ------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def hour_world():
    idx = pd.date_range("2017-01-01", "2018-03-31 23:00", freq="1h", tz="UTC")
    rng = np.random.default_rng(4)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx))))
    c[:300] = np.nan
    return idx, c


def test_hourly_sess_hmom_naive(hour_world):
    idx, c = hour_world
    Td = len(c) // 24
    fd = np.ones(len(c), bool)
    cores = [CF._c("G", "sess", s=8, h=0, thr=0.0, sign=1), CF._c("G", "sess", s=16, h=4, thr=0.01, sign=-1),
             CF._c("G", "hmom", n=6, h=6, thr=0.0, sign=1), CF._c("G", "hmom", n=1, h=1, thr=0.0, sign=-1)]
    W = CF.hourly_weights(cores, c, fd)
    Th = len(c)
    exp = np.zeros((Th, 4))
    for t in range(Th):
        ok = t >= 1 and not np.isnan(c[t - 1])
        d, h = divmod(t, 24)
        # sess
        for j, (s, hh, thr, sg) in enumerate([(8, 0, 0.0, 1), (16, 4, 0.01, -1)]):
            if d == 0:
                continue
            base_px = c[d * 24 - 1]; px = c[d * 24 + s - 1]
            if np.isnan(base_px) or np.isnan(px):
                continue
            if sg * (px / base_px - 1) > thr:
                hold = 24 - s if hh == 0 else min(hh, 24 - s)
                if s <= h < s + hold and ok:
                    exp[t, j] = 1
        # hmom
        for j, (m, H, thr, sg) in zip((2, 3), [(6, 6, 0.0, 1), (1, 1, 0.0, -1)]):
            for k in range(H):
                tt = t - k
                if tt - 1 - m < 0:
                    continue
                a, b = c[tt - 1], c[tt - 1 - m]
                if not (np.isnan(a) or np.isnan(b)) and sg * (a / b - 1) > thr:
                    exp[t, j] = 1 if ok else exp[t, j]
    assert (W == exp).all()


def test_aggregate_hourly_matches_loop(hour_world):
    idx, c = hour_world
    cc = np.where(np.isnan(c), np.nan, c)
    rng = np.random.default_rng(1)
    W = (rng.uniform(size=(len(c), 5)) > 0.8).astype(np.float32)
    k0 = 24 * 365
    G, TO, EX = CF.aggregate_hourly(W, cc, k0)
    r = pd.Series(cc).pct_change(fill_method=None).fillna(0.0).to_numpy()
    Td = (len(c) - k0) // 24
    for j in range(5):
        prev = 0.0
        for d in range(Td):
            eq = 1.0; to = 0.0; ex = 0.0
            for h in range(24):
                t = k0 + d * 24 + h
                w = float(W[t, j]); to += abs(w - prev); prev = w; ex += w / 24
                eq *= 1.0 + w * r[t]
            assert abs(G[d, j] - (eq - 1.0)) < 1e-12 and abs(TO[d, j] - to) < 1e-12 and abs(EX[d, j] - ex) < 1e-12


def test_hourly_entry_pays_cost_from_cash_on_first_day():
    c = np.full(24 * 400, 100.0)
    W = np.ones((len(c), 1), dtype=np.float32)
    G, TO, EX = CF.aggregate_hourly(W, c, 24 * 365)
    assert TO[0, 0] == 1.0 and TO[1:, 0].sum() == 0.0 and EX.min() == 1.0


# ---- family-level -------------------------------------------------------------------------------------------------------------
def test_trialset_shape_and_ranges(trial):
    assert trial.n == CF.PLANNED_N
    trial.validate()
    assert trial.returns.index.max() <= base.SEARCH_END + pd.Timedelta(days=1)
    ex = trial.exposure.to_numpy()
    assert ex.min() >= 0.0 and ex.max() <= 1.0 + 1e-6
    assert np.isfinite(trial.returns.to_numpy()).all()
    # exposure of 'dow mask 127, no filter' is always 1 after the first day (buy and hold in the daily engine)
    m = trial.meta
    i = m.index[(m.p_model == "dow") & (m.p_mask == 127) & (m.p_filt == "none") & (m.p_asset == "BTC")][0]
    assert (trial.exposure[i] == 1.0).all()


def test_ew6_is_mean_of_books(fam, sdata, trial):
    m = trial.meta
    sel = m.index[(m.p_model == "dow") & (m.p_mask == 5) & (m.p_filt == "none")]
    ew = [i for i in sel if m.loc[i, "p_asset"] == "EW6"][0]
    # the EW6 daily-engine turnover is the mean of the six single-asset books' turnover
    W = fam.weights_for(sdata, ew)
    tov = base.turnover_from_weights(W.reindex(base.search_calendar()).fillna(0.0).to_numpy()[:, None, :])[:, 0]
    assert np.allclose(tov, trial.turnover[ew].to_numpy(), atol=1e-6)


def test_weights_for_reproduces_returns_daily_configs(fam, sdata, trial):
    ret = sdata.returns
    cost = trial.cost_per_side
    ids = []
    m = trial.meta
    daily = m.index[~m.p_model.isin(CF.HOURLY_MODELS)]
    rng = np.random.default_rng(0)
    pick = set(rng.choice(len(daily), 60, replace=False).tolist())
    for blk in "BCEFGH":
        sub = [i for i in daily if m.loc[i, "p_block"] == blk]
        pick.add(daily.get_loc(sub[0])); pick.add(daily.get_loc(sub[-1]))
    for k in sorted(pick):
        cid = daily[k]
        W = fam.weights_for(sdata, cid)
        chk = returns_from_weights(W, ret, cost)
        assert np.abs(chk.to_numpy() - trial.returns[cid].to_numpy()).max() < 1e-8, cid


def test_weights_for_hourly_not_implemented(fam, sdata, trial):
    m = trial.meta
    cid = m.index[m.p_model == "hod_in"][0]
    with pytest.raises(NotImplementedError):
        fam.weights_for(sdata, cid)


def test_assert_causal(fam, sdata, trial):
    base.assert_causal(fam, sdata, cuts=("2020-03-31", "2021-06-30"), full=trial)


def test_lookahead_perturbing_future_changes_nothing_in_past(fam, sdata, trial):
    cut = pd.Timestamp("2021-06-30", tz="UTC")
    end = cut + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
    rng = np.random.default_rng(77)
    raw = {}
    for a in CF.ASSETS:
        d = sdata.ohlcv[a].copy()
        fut = d.index > cut
        for col in ("open", "high", "low", "close"):
            d.loc[fut, col] = d.loc[fut, col] * rng.uniform(0.95, 1.05, fut.sum())
        d.loc[fut, "volume"] = d.loc[fut, "volume"] * rng.uniform(0.1, 10.0, fut.sum())
        raw[a] = d
    d2 = base.SearchData(raw)
    h2 = {}
    for a, df in _RAW.items():
        df = df.copy()
        fut = df.index > end
        for col in ("close", "volume", "quote_volume", "trades", "taker_buy_base"):
            df.loc[fut, col] = df.loc[fut, col] * rng.uniform(0.99, 1.01, fut.sum())
        h2[a] = df
    fam2 = CF.CalendarFlowFamily(hourly_loader=lambda a, data: None if a not in h2 else data.truncate(h2[a]))
    t2 = fam2.generate(d2)
    a = trial.returns.loc[:end].to_numpy(); b = t2.returns.loc[:end].to_numpy()
    assert np.allclose(a, b, atol=1e-12)
    assert not np.allclose(trial.returns.loc[end:].to_numpy(), t2.returns.loc[end:].to_numpy())   # the perturbation did bite


def test_search_end_assert(fam):
    d = base.SearchData(make_data(extra_assets=OTHER, phase_end="2024-06-30"))
    assert d.close.index.max() <= base.SEARCH_END
    t = fam.generate(d)
    assert t.returns.index.max() <= base.SEARCH_END


def test_flat_when_assets_missing():
    d = base.SearchData(make_data(extra_assets=()))          # only BTC daily; no hourly loader data at all
    f = CF.CalendarFlowFamily(hourly_loader=lambda a, data: None)
    t = f.generate(d)
    assert t.n == CF.PLANNED_N
    m = t.meta
    assert m.loc[m.p_model.isin(CF.HOURLY_MODELS), "failed"].all()
    assert m.loc[(m.p_model == "dow") & (m.p_mask == 127) & (m.p_filt == "none") & (m.p_asset == "BTC"), "failed"].eq(False).all()
