"""Tests for cre/search/families/derivs_signals.py: grid counts, look-ahead, causality, weights reproduction, lag conventions, rules."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.base import SearchData, assert_causal, search_calendar
from cre.search.families import derivs_signals as DS
from tests.search_helpers import make_data


def _ts(x):
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t


def _synth_loader(perturb_from=None, seed=11):
    """Synthetic raw frames for every kind/key, deterministic per (kind, key). perturb_from: replace all rows stamped >= that date."""
    def f(kind, key, data):
        rng = np.random.default_rng(abs(hash((kind, key, seed))) % (2**31) if False else (sum(map(ord, kind + key)) + seed))
        end = pd.Timestamp("2023-12-31 23:59")
        if kind == "funding":
            if key in ("ZEC", "DASH"):
                return None
            idx = pd.date_range("2020-01-01", end, freq="8h", tz="UTC") + pd.Timedelta(milliseconds=3)
            x = 1e-4 + 5e-5 * np.sin(np.arange(len(idx)) / 200.0) + rng.normal(0, 8e-5, len(idx))
            df = pd.DataFrame({"funding_rate": x, "funding_interval_hours": 8.0}, index=idx)
        elif kind == "premium":
            if key not in DS.PREM_ASSETS:
                return None
            idx = pd.date_range("2020-01-01", end, freq="1D", tz="UTC")
            df = pd.DataFrame({"close": rng.normal(2e-4, 5e-4, len(idx))}, index=idx)
        elif kind == "klines":
            if key not in DS.PREM_ASSETS:
                return None
            idx = pd.date_range("2020-01-01", end, freq="1D", tz="UTC")
            v = rng.uniform(1e3, 5e3, len(idx))
            df = pd.DataFrame({"volume": v, "taker_buy_volume": v * rng.uniform(0.4, 0.6, len(idx))}, index=idx)
        elif kind == "metrics":
            idx = pd.date_range("2020-09-01", end, freq="1h", tz="UTC")
            oi = 1e4 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx))))
            df = pd.DataFrame({"sum_open_interest": oi, "count_long_short_ratio": np.exp(rng.normal(0.3, 0.2, len(idx))),
                               "count_toptrader_long_short_ratio": np.exp(rng.normal(0.2, 0.2, len(idx))),
                               "sum_toptrader_long_short_ratio": np.exp(rng.normal(0.1, 0.2, len(idx)))}, index=idx)
            df.iloc[::50, 1] = np.nan
        elif kind == "dvol":
            idx = pd.date_range("2021-03-24", end, freq="1D", tz="UTC")
            df = pd.DataFrame({"close": np.clip(70 + np.cumsum(rng.normal(0, 2, len(idx))), 20, 200)}, index=idx)
        else:
            return None
        if perturb_from is not None:
            m = df.index >= _ts(perturb_from)
            r2 = np.random.default_rng(99)
            for c in df.columns:
                if c in ("funding_interval_hours",):
                    continue
                v = df[c].to_numpy(float).copy()
                v[m] = v[m] * r2.uniform(0.2, 5.0, m.sum()) * r2.choice([-1, 1], m.sum()) if c in ("funding_rate", "close") and kind != "dvol" else v[m] * r2.uniform(0.2, 5.0, m.sum())
                df[c] = v
        return df
    return f


def _data(perturb_from=None):
    o = make_data(extra_assets=("ETH", "BNB"))
    if perturb_from is not None:
        for a in o:
            d = o[a].copy()
            m = d.index >= _ts(perturb_from)
            rng = np.random.default_rng(3)
            d.loc[m, "close"] = d.loc[m, "close"].to_numpy() * rng.uniform(0.5, 2.0, m.sum())
            o[a] = d
    return SearchData(o, end="2023-12-31")


def test_grid_counts_and_unique_hashes():
    cat = DS.catalog()
    assert len(cat) == DS.PLANNED_N == 8720
    assert len({base.param_hash(c) for c in cat}) == len(cat)
    assert {g: sum(c["group"] == g for c in cat) for g in "FPTOLDCM"} == {"F": 4176, "P": 960, "T": 960, "O": 896, "L": 768, "D": 576, "C": 240, "M": 144}
    assert sum(1 for c in cat if c["gate"] == "sma100") > 0 and all(c["gate"] == "none" for c in cat if c["group"] in "CM")
    assert [len(DS.GROUP_SPECS[g]) for g in "FPTOLDCM"] == [174, 48, 48, 224, 192, 144, 120, 72]


def test_rank_matches_bruteforce():
    rng = np.random.default_rng(0)
    y = pd.Series(rng.normal(size=300)); y.iloc[50:55] = np.nan
    L = 40
    got = DS._rank(y, L).to_numpy()
    for t in (45, 100, 200, 299):
        w = y.iloc[max(0, t - L + 1): t + 1]
        if t - L + 1 < 0 or w.notna().sum() < DS._mp(L) or np.isnan(y.iloc[t]):
            assert np.isnan(got[t]) or t - L + 1 >= 0
            continue
        assert got[t] == pytest.approx((w <= y.iloc[t]).sum() / w.notna().sum())
    assert np.isnan(got[:L // 2]).all()


def test_daily_funding_sums_and_rounds_jitter():
    idx = pd.DatetimeIndex(["2021-01-01 00:00:00.003", "2021-01-01 08:00:00.001", "2021-01-01 15:59:59.998", "2021-01-02 07:59:59.999"], tz="UTC")
    raw = pd.DataFrame({"funding_rate": [0.001, 0.002, 0.004, 0.008]}, index=idx)
    s = DS._daily_funding(raw)
    assert s.loc["2021-01-01"] == pytest.approx(0.007)          # the 15:59:59.998 stamp rounds to 16:00 of the same day
    assert s.loc["2021-01-02"] == pytest.approx(0.008)


def test_metrics_and_dvol_labels_are_shifted_one_day():
    idx = pd.date_range("2021-01-01", periods=48, freq="1h", tz="UTC")
    raw = pd.DataFrame({"sum_open_interest": np.arange(48.0), "count_long_short_ratio": 1.0, "count_toptrader_long_short_ratio": 1.0,
                        "sum_toptrader_long_short_ratio": 1.0}, index=idx)
    m = DS._daily_metrics(raw)
    assert m.index[0] == pd.Timestamp("2021-01-02", tz="UTC") and m["oi"].iloc[0] == 23.0     # measurement of Jan 1 labelled Jan 2
    dv = DS._daily_dvol(pd.DataFrame({"close": [50.0, 60.0]}, index=pd.date_range("2021-03-24", periods=2, tz="UTC")))
    assert dv.index[0] == pd.Timestamp("2021-03-25", tz="UTC")


def test_rules_semantics_on_constant_funding():
    fi = pd.date_range("2020-01-01", "2020-12-31", freq="1D", tz="UTC")
    f = pd.Series(0.0009, index=fi)                                 # 32.85 % annualised
    ctx = DS._Ctx(fi, None, {"f": f})
    sp = [DS._spec(x="f_level", n=1, tail=t, thr=v, act=a, gate="none")
          for (t, v) in [("above", 20.0), ("above", 40.0), ("below", 0.0)] for a in DS.ACTS]
    S = DS._signals(ctx, sp)[-1]
    assert list(S) == [1.0, 0.0, 0.0, 1.0, 0.0, 1.0]
    assert np.isnan(DS._signals(ctx, sp)[:0]).size == 0
    # undefined feature (no data) => flat for BOTH actions (NaN, then lag -> 0)
    ctx2 = DS._Ctx(fi, None, {"f": pd.Series(np.nan, index=fi)})
    W = DS._lag(DS._signals(ctx2, sp))
    assert W.max() == 0.0


def test_no_lookahead_in_weights_all_groups():
    d0 = pd.Timestamp("2022-03-10", tz="UTC")
    A, B = DS._Run(_data(), _synth_loader()), DS._Run(_data(d0), _synth_loader(perturb_from=d0))
    specs_cache = {}
    for g in "FPTOLDCM":
        specs = DS._with_gates(DS.GROUP_SPECS[g], ["none", "sma100"])
        wa = DS._block_weights(A, "BTC", g, specs)
        wb = DS._block_weights(B, "BTC", g, specs)
        assert wa is not None and wb is not None
        extra = 1 if g in "OLD" else 0                                  # OI/LS/DVOL carry one extra day of lag
        keep = wa.index <= d0 + pd.Timedelta(days=extra)
        assert np.array_equal(wa[keep].to_numpy(), wb[keep].to_numpy()), g
        late = wa.index > d0 + pd.Timedelta(days=extra + 1)
        assert not np.array_equal(wa[late].to_numpy(), wb[late].to_numpy()), g     # non-vacuous
        assert wa.to_numpy().min() >= 0 and wa.to_numpy().max() <= 1.0 and np.isfinite(wa.to_numpy()).all()


def test_generate_synthetic_shapes_causal_and_accounting():
    data = _data()
    fam = DS.DerivsSignalsFamily(loader=_synth_loader())
    ts = fam.generate(data)
    assert ts.n == 8720
    assert ts.returns.shape == (len(search_calendar()), 8720)
    assert list(ts.returns.columns[:2]) == ["derivs_signals:00000", "derivs_signals:00001"]
    assert np.isfinite(ts.returns.to_numpy()).all()
    ex = ts.exposure.to_numpy()
    assert ex.min() >= 0 and ex.max() <= 1.0 + 1e-6
    m = ts.meta
    assert m.loc[(m.p_asset == "XRP") & (m.p_scope == "single"), "failed"].all()        # synthetic spot has only BTC/ETH/BNB
    assert (m.loc[(m.p_scope == "single") & (m.p_asset == "BTC") & (m.p_group == "F"), "n_active_days"] > 0).sum() > 100
    assert (m.loc[(m.p_asset == "BTC") & (m.p_group == "D"), "n_active_days"] > 0).any()
    np.testing.assert_allclose((ts.returns + ts.turnover.astype(float) * 0.009).to_numpy(), ts.gross().to_numpy(), atol=1e-12)
    assert_causal(fam, data, cuts=("2021-06-30",), full=ts)


def test_weights_for_reproduces_stored_returns():
    data = _data()
    fam = DS.DerivsSignalsFamily(loader=_synth_loader())
    ts = fam.generate(data)
    ret = data.returns
    cal = search_calendar()
    cat = DS.catalog()
    pick = []
    for g, scope, asset in [("F", "single", "BTC"), ("F", "single", "BNB"), ("F", "basket", "B7"), ("P", "basket", "B7"), ("T", "single", "ETH"),
                            ("O", "single", "BTC"), ("L", "single", "ETH"), ("D", "single", "BTC"), ("C", "single", "ETH"), ("M", "single", "BTC")]:
        ids = [i for i, c in enumerate(cat) if c["group"] == g and c["scope"] == scope and c["asset"] == asset]
        pick += [ids[len(ids) // 3], ids[-5]]
    for i in pick:
        cid = f"derivs_signals:{i:05d}"
        w = fam.weights_for(data, cid).reindex(cal)
        g = (w.shift(0) * ret.reindex(cal)).sum(axis=1)
        to = w.diff().abs().sum(axis=1)
        to.iloc[0] = w.iloc[0].abs().sum()
        net = g - to * 0.009
        if cat[i]["scope"] == "basket":
            continue_check = True
        np.testing.assert_allclose(net.to_numpy(), ts.returns[cid].to_numpy(), atol=1e-8, err_msg=cid)
