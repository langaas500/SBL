"""Tests for cre/search/families/trend.py: grid counts, look-ahead, causality, weights reproduction, hourly aggregation."""
import numpy as np
import pandas as pd
import pytest

from cre.search import base
from cre.search.base import SearchData, assert_causal, search_calendar
from cre.search.families import trend as T
from tests.search_helpers import make_data


def _ohlc(n=900, seed=3, freq="1D", start="2019-01-01"):
    idx = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.03 if freq == "1D" else 0.008, n)))
    o = np.concatenate([[100.0], c[:-1]])
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.003, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.003, n)))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)


def test_grid_counts_and_ids():
    assert len(T.specs("1d")) == 339 and len(T.specs("1h")) == 339
    cat = T.catalog()
    assert len(cat) == T.PLANNED_N == 9831
    hashes = {base.param_hash(c) for c in cat}
    assert len(hashes) == len(cat)  # no duplicate parameter sets
    for iv in ("1d", "1h"):
        sp = T.specs(iv)
        assert sum(s["model"] == "ma_cross" for s in sp) == 102
        assert sum(s["model"] == "price_ma" for s in sp) == 90
        assert sum(s["model"] == "donchian" for s in sp) == 33
        assert sum(s["model"] == "ewmac" for s in sp) == 36
        assert sum(s["model"] == "supertrend" for s in sp) == 36
        assert sum(s["model"] == "atr_channel" for s in sp) == 32
        assert sum(s["model"] == "tsmom" for s in sp) == 10


@pytest.mark.parametrize("interval,freq,n,t0", [("1d", "1D", 900, 600), ("1h", "1h", 5000, 4200)])
def test_no_lookahead_in_weights(interval, freq, n, t0):
    df = _ohlc(n, freq=freq)
    W = T.lagged_weights(df.close, df.high, df.low, interval)
    # destroy ALL data from row t0 on; held weights up to AND INCLUDING t0 only use rows <= t0-1
    df2 = df.copy()
    rng = np.random.default_rng(9)
    junk = 100 * np.exp(np.cumsum(rng.normal(0, 0.2, n - t0)))
    df2.iloc[t0:, df2.columns.get_loc("close")] = junk
    df2.iloc[t0:, df2.columns.get_loc("high")] = junk * 1.2
    df2.iloc[t0:, df2.columns.get_loc("low")] = junk * 0.8
    W2 = T.lagged_weights(df2.close, df2.high, df2.low, interval)
    assert np.array_equal(W[: t0 + 1], W2[: t0 + 1])
    assert not np.array_equal(W[t0 + 1:], W2[t0 + 1:])  # the perturbation does matter later (test is not vacuous)
    assert np.isfinite(W).all() and W.min() >= 0 and W.max() <= 1.0 + 1e-12


def test_rules_semantics_on_a_clean_uptrend_and_downtrend():
    n = 400
    idx = pd.date_range("2019-01-01", periods=n, freq="1D", tz="UTC")
    up = pd.Series(100 * 1.01 ** np.arange(n), index=idx)
    S = T.signal_matrix(up, up, up, "1d")
    sp = T.specs("1d")
    for model in ("ma_cross", "price_ma", "donchian", "supertrend", "tsmom", "atr_channel"):
        cols = [i for i, s in enumerate(sp) if s["model"] == model]
        last = np.nan_to_num(S[-1, cols])
        # in a clean uptrend the vast majority of rules are long at the end
        assert last.mean() > 0.7, model
    dn = pd.Series(100 * 0.99 ** np.arange(n), index=idx)
    S = T.signal_matrix(dn, dn, dn, "1d")
    assert np.nan_to_num(S[-1]).max() == 0.0  # long/flat: a clean downtrend never holds anything


def test_nan_signal_is_flat_and_weights_start_flat():
    df = _ohlc(200)
    W = T.lagged_weights(df.close, df.high, df.low, "1d")
    assert (W[0] == 0).all()
    assert (W[:5] == 0).all()  # no rule can be defined within 5 bars after the very first row of 1 bar lag


def test_generate_synthetic_daily_causal_and_shapes():
    data = SearchData(make_data(extra_assets=("ETH", "BNB")), end="2023-12-31")
    fam = T.TrendFamily(hourly_loader=lambda a, d: None)  # no hourly files: hourly configs stay flat (failed), never dropped
    ts = fam.generate(data)
    assert ts.n == 9831
    assert ts.returns.shape == (len(search_calendar()), 9831)
    assert list(ts.returns.columns[:2]) == ["trend:00000", "trend:00001"]
    assert ts.meta["failed"].sum() > 0 and (ts.meta.loc[ts.meta.p_interval == "1h", "failed"]).all()
    assert np.isfinite(ts.returns.to_numpy()).all()
    ex = ts.exposure.to_numpy()
    assert ex.min() >= 0 and ex.max() <= 1.0 + 1e-6
    # BTC daily block is live, entering from cash on day 1 costs money, and costs are exactly gross - turnover*0.009
    assert (ts.meta.loc[(ts.meta.p_interval == "1d") & (ts.meta.p_asset == "BTC"), "n_active_days"] > 0).all()
    np.testing.assert_allclose((ts.returns + ts.turnover.astype(float) * 0.009).to_numpy(), ts.gross().to_numpy(), atol=1e-12)
    assert_causal(fam, data, cuts=("2021-06-30",), full=ts)


def test_weights_for_reproduces_stored_returns():
    data = SearchData(make_data(extra_assets=("ETH", "BNB")), end="2023-12-31")
    fam = T.TrendFamily(hourly_loader=lambda a, d: None)
    ts = fam.generate(data)
    ret = data.returns
    cal = search_calendar()
    for cid in ("trend:00000", "trend:00250", "trend:00338", "trend:06780", "trend:06900"):  # single and basket (daily)
        W = fam.weights_for(data, cid)
        w = W.reindex(cal)
        gross = (w * ret.reindex(cal).fillna(0.0)).sum(axis=1)
        tov = w.diff().abs().sum(axis=1)
        tov.iloc[0] = w.iloc[0].abs().sum()
        net = gross - tov * 0.009
        np.testing.assert_allclose(net.to_numpy(), ts.returns[cid].to_numpy(), atol=1e-8)
    with pytest.raises(NotImplementedError):
        fam.weights_for(data, "trend:07119")  # first hourly config


def test_hourly_block_aggregates_to_days_and_is_causal():
    hourly = _ohlc(24 * 2300, seed=5, freq="1h", start="2017-12-01")

    def loader(a, d):
        return d.truncate(hourly) if a == "BTC" else None

    data = SearchData(make_data(start="2016-01-01", extra_assets=("ETH",)), end="2023-12-31")
    fam = T.TrendFamily(hourly_loader=loader)
    blk = fam._block_hourly(data, "BTC")
    assert blk["G"].shape == (len(search_calendar()), 339)
    assert blk["EX"].max() <= 1.0 + 1e-9 and blk["TO"].min() >= 0
    cut = data.with_end("2021-06-30")
    blk2 = fam._block_hourly(cut, "BTC")
    n = len(pd.date_range("2018-01-01", "2021-06-30"))
    np.testing.assert_allclose(np.nan_to_num(blk["G"][:n]), np.nan_to_num(blk2["G"][:n]), atol=1e-12)
    np.testing.assert_allclose(blk["TO"][:n], blk2["TO"][:n], atol=1e-12)
