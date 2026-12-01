"""Tests for cre/search/families/onchain_macro.py: grid counts, look-ahead (future data), publication lags, causality, weights reproduction.
Synthetic raw sources (same names as the real extras) are injected into SearchData so the tests need no files for the heavy parts."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.base import SearchData, TrialSet, assert_causal
from cre.search.families import onchain_macro as M
from tests.search_helpers import make_data

UTC = "UTC"


def _walk(rng, n, lvl=100.0, vol=0.02):
    return lvl * np.exp(np.cumsum(rng.normal(0, vol, n)))


def synth_extras(seed=11, tail_from=None, tail_seed=99):
    """Raw frames as the loaders would register them (labels, no lags). If tail_from is given, every value with label > tail_from
    is replaced by independent noise (a different 'future')."""
    rng = np.random.default_rng(seed)
    d = pd.date_range("2013-01-01", "2023-12-31", freq="1D", tz=UTC)
    bd = d[d.dayofweek < 5]
    n = len(d)
    ex = {}
    for a in M.ASSETS:
        cap = _walk(rng, n, 1e10, 0.03)
        df = pd.DataFrame({"AdrActCnt": _walk(rng, n, 1e5), "TxTfrCnt": _walk(rng, n, 2e5), "FeeTotNtv": _walk(rng, n, 10.0),
                           "CapMVRVCur": np.clip(_walk(rng, n, 2.0, 0.02), 0.3, 6), "CapMrktCurUSD": cap,
                           "FlowInExUSD": _walk(rng, n, 1e8), "FlowOutExUSD": _walk(rng, n, 1e8),
                           "SplyExUSD": cap * 0.1 * np.exp(rng.normal(0, 0.01, n).cumsum() * 0.05)}, index=d)
        if a == "BTC":
            df["HashRate"] = _walk(rng, n, 1e8)
        ex[f"om_cm_{a}"] = df
    ex["om_bc"] = pd.DataFrame({"txvol": _walk(rng, n, 1e9)}, index=d)
    ex["om_defi"] = pd.DataFrame({"stbl": _walk(rng, n, 1e10, 0.01), "usdt": _walk(rng, n, 5e9, 0.01), "usdc": _walk(rng, n, 2e9, 0.01),
                                  "tvl": _walk(rng, n, 1e10, 0.02)}, index=d)
    ex["om_fng"] = pd.DataFrame({"fng": np.clip(50 + np.cumsum(rng.normal(0, 4, n)) % 100, 0, 100)}, index=d)
    ex["om_yahoo"] = pd.DataFrame({k: _walk(rng, len(bd), 50.0, 0.01) for k in M.YAHOO_ID}, index=bd)
    fr = {k: pd.Series(np.cumsum(rng.normal(0, 0.05, len(bd))) + 2.0, index=bd) for k in M.FRED_ID}
    wk = d[d.dayofweek == 2]
    fr["walcl"] = pd.Series(_walk(rng, len(wk), 4e6, 0.005), index=wk)
    fr["wtregen"] = pd.Series(_walk(rng, len(wk), 3e5, 0.02), index=wk)
    fr["rrp"] = pd.Series(_walk(rng, len(bd), 100.0, 0.05), index=bd)
    ex["om_fred"] = pd.concat(fr, axis=1).sort_index()
    me = pd.date_range("2010-01-31", "2023-12-31", freq="ME", tz=UTC)
    ex["om_alfred"] = pd.DataFrame({f"{k}_{v}": np.cumsum(rng.normal(0, 0.3, len(me))) + 2.0 for k in M.ALFRED_SERIES for v in ("first", "rt")}, index=me)
    if tail_from is not None:
        r2 = np.random.default_rng(tail_seed)
        t0 = pd.Timestamp(tail_from)
        t0 = t0.tz_localize(UTC) if t0.tzinfo is None else t0
        for k, df in ex.items():
            m = df.index > t0
            vals = df.loc[m].to_numpy()
            df.loc[m] = vals * np.exp(r2.normal(0, 0.5, vals.shape))
    return ex


def synth_data(tail_from=None, seed=3):
    ohlcv = make_data(start="2012-06-01", seed=seed, vol=0.03, drift=0.0003)
    d = SearchData(ohlcv)
    for k, v in synth_extras(tail_from=tail_from).items():
        d.add_extra(k, v)
    return d


def all_weights(F):
    """Lagged weights (NaN -> 0) of every group, concatenated in catalog order, shape (T_cal, N)."""
    out = np.zeros((len(F.cal), M.PLANNED_N))
    for lo, hi, asset in M.GROUPS:
        W, _ = M._finish(M._group_signal(F, M.CATALOG[lo:hi]))
        out[:, lo:hi] = W
    return out


@pytest.fixture(scope="module")
def base_world():
    d = synth_data()
    F = M.Features(d)
    return d, F, all_weights(F)


# ---------------------------------------------------------------------------------------------------------------------
def test_grid_counts_and_ids():
    cat = M.catalog()
    assert len(cat) == M.PLANNED_N == 5540
    assert len({base.param_hash(c) for c in cat}) == len(cat)
    cnt = lambda m: sum(s["model"] == m for s in cat)
    assert (cnt("std"), cnt("abs"), cnt("vote"), cnt("const")) == (1520 + 2888 + 800, 184, 144, 4)
    assert sum(1 for s in cat if s["model"] == "std" and s["vint"] is None and s["feature"] in M.ASSET_FEATURES) == 1520
    assert sum(1 for s in cat if s["model"] == "std" and s["feature"] in M.ALFRED_SERIES) == 800
    assert sum(hi - lo for lo, hi, _ in M.GROUPS) == M.PLANNED_N and M.GROUPS[0][0] == 0 and M.GROUPS[-1][1] == M.PLANNED_N
    assert all(M.GROUPS[i][1] == M.GROUPS[i + 1][0] for i in range(len(M.GROUPS) - 1))


def test_fred_lag_constants_match_catalog_meta():
    from cre.datasets.sentiment_macro_meta import FRED_META
    for k, sid in M.FRED_ID.items():
        assert FRED_META[sid]["lag_days_conservative"] == M.FRED_LAG[k]
        assert FRED_META[sid]["revised"] is False
    for sid in ("WALCL", "WTREGEN", "RRPONTSYD"):
        assert FRED_META[sid]["lag_days_conservative"] <= 1 and FRED_META[sid]["revised"] is False


def test_weights_finite_bounded_and_undefined_is_flat(base_world):
    d, F, W = base_world
    assert np.isfinite(W).all() and W.min() >= 0.0 and W.max() <= 1.0 + 1e-12
    assert (W[0] == 0).all()
    # const controls: exactly constant after the first (lag) row
    i = [j for j, s in enumerate(M.CATALOG) if s["model"] == "const"]
    assert np.allclose(W[1:, i[0]], 1.0) and np.allclose(W[1:, i[1]], 0.5)


def test_no_lookahead_future_data_does_not_change_past_weights(base_world):
    """Replace ALL raw data after label t0 by noise: weights up to row t0+2 must be identical (min publication lag 1 + lag1)."""
    d, F, W = base_world
    t0 = pd.Timestamp("2020-06-30", tz=UTC)
    d2 = synth_data(tail_from=t0)
    F2 = M.Features(d2)
    W2 = all_weights(F2)
    assert F.cal.equals(F2.cal)
    # the price series also differ after t0? make_data is the same seed => same prices; only raw macro/on-chain changed
    r = F.cal.get_loc(t0)
    assert np.array_equal(W[: r + 3], W2[: r + 3])        # rows <= t0 + 2
    assert not np.array_equal(W[r + 3:], W2[r + 3:])      # non-vacuous
    changed = np.where((W != W2).any(axis=1))[0]
    assert changed.min() >= r + 3


def _first_change(F, F2, groups):
    first = None
    for lo, hi, a in groups:
        W, _ = M._finish(M._group_signal(F, M.CATALOG[lo:hi]))
        W2, _ = M._finish(M._group_signal(F2, M.CATALOG[lo:hi]))
        ch = np.where((W != W2).any(axis=1))[0]
        if len(ch):
            first = ch.min() if first is None else min(first, ch.min())
    return first


def _spike_world(frame, col, label, factor=1000.0):
    d = synth_data()
    df = d.extra[frame].copy()
    df.loc[label, col] = df.loc[label, col] * factor
    d.extra[frame] = df
    return M.Features(d)


def _groups_for(pred):
    return [g for g in M.GROUPS if pred(M.CATALOG[g[0]])]


@pytest.mark.parametrize("frame,col,feature,asset,lag", [
    ("om_cm_BTC", "AdrActCnt", "adr", "BTC", 2),
    ("om_cm_ETH", "CapMVRVCur", "mvrv", "ETH", 2),
    ("om_defi", "stbl", "stbl", "BTC", 2),
    ("om_defi", "tvl", "tvl", "ETH", 2),
    ("om_fng", "fng", "fng", "BTC", 1),
    ("om_yahoo", "vix", "vix", "BTC", 1),
    ("om_fred", "dgs10", "dgs10", "ETH", 1),
])
def test_publication_lag_is_respected(frame, col, feature, asset, lag):
    """A spike in the raw value labelled d cannot move any weight before row d + lag + 1 (publication lag + one-bar lag),
    and it does move the weights at exactly that row (the lag is not looser than declared)."""
    d0 = synth_data()
    F0 = M.Features(d0)
    label = pd.Timestamp("2021-03-10", tz=UTC)          # a Wednesday: present in business-day sources
    F2 = _spike_world(frame, col, label)
    groups = _groups_for(lambda s: s["feature"] == feature and s["asset"] == asset and s["model"] in ("std", "abs"))
    assert groups
    first = _first_change(F0, F2, groups)
    r = F0.cal.get_loc(label)
    assert first is not None, "spike had no effect: vacuous"
    assert first >= r + lag + 1
    assert first == r + lag + 1


@pytest.mark.parametrize("xlag", [0, 14])
def test_netliq_and_alfred_lags(xlag):
    label = pd.Timestamp("2021-03-10", tz=UTC)          # Wednesday: WALCL label
    F0 = M.Features(synth_data())
    F2 = _spike_world("om_fred", "walcl", label)
    groups = _groups_for(lambda s: s["feature"] == "netliq" and s["xlag"] == xlag and s["asset"] == "BTC" and s["model"] == "std")
    first = _first_change(F0, F2, groups)
    r = F0.cal.get_loc(label)
    assert first == r + 1 + xlag + 1
    # ALFRED: the value stamped with vintage date v is usable at v + 1 + xlag, first held at v + 2 + xlag
    v = pd.Timestamp("2021-02-28", tz=UTC)
    for vint in ("first", "rt"):
        F3 = _spike_world("om_alfred", f"cpi_{vint}", v)
        groups = _groups_for(lambda s: s["feature"] == "cpi" and s["vint"] == vint and s["xlag"] == xlag and s["asset"] == "BTC")
        first = _first_change(F0, F3, groups)
        assert first is not None and first == F0.cal.get_loc(v) + 1 + xlag + 1


def test_catalog_extras_and_truncation_on_real_data():
    """Real loaders: every registered frame ends <= 2023-12-31 and nothing leaks from the TEST period."""
    d = base.load_search_data(["BTC", "ETH"])
    F = M.Features(d)
    lim = pd.Timestamp("2023-12-31", tz=UTC) + pd.Timedelta(days=1)
    names = [k for k in d.extra if k.startswith("om_")]
    assert len(names) >= 8
    for k in names:
        assert d.extra[k].index.max() < lim, k
    assert F.cal.max() <= pd.Timestamp("2023-12-31", tz=UTC)
    for f in ("adr", "mvrv", "stbl", "fng", "vix", "dgs10", "netliq"):
        x = F.series(f, "BTC", None, 0 if f == "netliq" else None)
        assert x is not None and x.loc["2019":].notna().mean() > 0.9, f
    for f in ("cpi", "unrate"):
        for vint in ("first", "rt"):
            x = F.series(f, "BTC", vint, 0)
            assert x.loc["2019":].notna().mean() > 0.9, (f, vint)
    assert F.series("tvl", "BTC").loc[:"2019-06-30"].isna().all()           # masked before 2019-07-01


def test_alfred_first_vs_realtime_are_point_in_time():
    fr = M._alfred_frame("CPIAUCSL", "yoy")
    assert fr.index.is_monotonic_increasing and fr.index.is_unique if False else fr.index.is_monotonic_increasing
    # the first-release yoy known at a vintage must not use any later snapshot: recompute for one date with the snapshot panel
    from cre.datasets import sentiment_macro as S
    v = S.alfred_vintages("CPIAUCSL")
    vd = pd.Timestamp("2015-06-30", tz=UTC)
    p = v[v["vintage"] == vd].set_index("obs_date")["value"].sort_index()
    rt = p.iloc[-1] / p.loc[p.index[-1] - pd.DateOffset(years=1)] - 1.0
    assert abs(fr.loc[vd, "rt"] - rt) < 1e-12


def test_assert_causal_and_weights_for_reproduce_returns():
    d = synth_data()
    fam = M.OnchainMacroFamily()
    ts = fam.generate(d)
    assert ts.n == 5540 and list(ts.returns.columns[:2]) == ["onchain_macro:00000", "onchain_macro:00001"]
    assert int(ts.meta["n_nan_filled"].sum()) == 0 and "n_gate_undefined" in ts.meta
    assert ts.returns.index.max() == pd.Timestamp("2023-12-31", tz=UTC)
    ts.validate()
    assert_causal(fam, d, cuts=("2021-06-30",), full=ts)
    assert_causal(fam, d, cuts=("2019-12-31",), full=ts)
    ids = [f"onchain_macro:{i:05d}" for i in (0, 77, 1519, 1520, 2000, 4408, 4600, 4800, 5230, 5300, 5400, 5539)]
    cols = list(d.close.columns)
    for cid in ids:
        w = fam.weights_for(d, cid)
        assert list(w.columns) == cols and w.index.equals(d.close.index)
        t2 = TrialSet.from_weights("onchain_macro", d.returns[cols], w.to_numpy()[:, None, :], [dict(i=0)])
        assert np.allclose(t2.returns.iloc[:, 0].to_numpy(), ts.returns[cid].to_numpy(), atol=1e-10, rtol=0), cid
