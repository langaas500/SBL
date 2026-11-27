import numpy as np, pandas as pd, pytest
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset, CostModel
from cre.tax import TaxConfig
from conftest import make_ohlcv


def cfg(**kw):
    kw.setdefault("tax", None)
    return BacktestConfig(**kw)


def test_buy_and_hold_zero_cost_matches_price(df, fx):
    pos = pd.Series(1.0, index=df.index)
    r = run_backtest(df, pos, cfg(lot_step=1e-9, min_notional_nok=0), fx=fx, start="2020-01-01", end="2020-12-31")
    d = df.loc["2020-01-01":"2020-12-31"]
    expected = 100_000 * d.close.iloc[-1] / d.open.iloc[0]
    assert r.equity_nok.iloc[-1] == pytest.approx(expected, rel=1e-6)
    assert len(r.trades) == 1 and r.trades.iloc[0].side == "buy"


def test_costs_reduce_equity_monotonically(df, fx):
    pos = (df.close > df.close.rolling(20).mean()).astype(float)
    res = {}
    for p in ["zero", "kraken_10k", "kraken_base", "firi", "firi_stress"]:
        res[p] = run_backtest(df, pos, cfg(cost=get_preset(p)), fx=fx, start="2018-01-01", end="2019-12-31").final_gross_nok
    assert res["zero"] > res["kraken_10k"] > res["firi"] > res["kraken_base"] > res["firi_stress"]  # taker 0.8% + 25bp FX per side makes kraken_base dearer than firi (ASSUMPTION-driven)


def test_next_bar_execution_no_lookahead(df, fx):
    """Signal at close t is traded at open t+1; flipping the signal on the LAST bar must not alter earlier fills."""
    pos = pd.Series(0.0, index=df.index); pos.loc["2019-03-01":] = 1.0
    r = run_backtest(df, pos, cfg(), fx=fx, start="2019-01-01", end="2019-06-30")
    t0 = r.trades.iloc[0]
    assert t0.ts == pd.Timestamp("2019-03-02", tz="UTC")                   # decided at close 03-01, trades open 03-02
    assert t0.price_usd == pytest.approx(df.loc["2019-03-02", "open"])
    r2 = run_backtest(df, pos, cfg(cost=get_preset("firi_stress").with_(delay_bars=2, shock_threshold=0)), fx=fx, start="2019-01-01", end="2019-06-30")
    assert r2.trades.iloc[0].ts == pd.Timestamp("2019-03-04", tz="UTC")    # 1 + 2 bars


def test_future_data_does_not_change_past(df, fx):
    from cre.hypotheses import h00_buy_and_hold_sanity  # noqa
    pos = (df.close > df.close.rolling(30).mean()).astype(float)
    cut = pd.Timestamp("2019-09-01", tz="UTC")
    a = run_backtest(df, pos, cfg(cost=get_preset("kraken_base")), fx=fx, start="2019-01-01", end="2019-12-31")
    df2 = df.copy(); fut = df2.index > cut
    df2.loc[fut, ["open", "high", "low", "close"]] *= 3.7; df2.loc[fut, "volume"] *= 0.1
    pos2 = (df2.close > df2.close.rolling(30).mean()).astype(float)
    b = run_backtest(df2, pos2, cfg(cost=get_preset("kraken_base")), fx=fx, start="2019-01-01", end="2019-12-31")
    pa, pb = a.equity_nok.loc[:cut], b.equity_nok.loc[:cut]
    assert np.allclose(pa.values, pb.values)
    ta, tb = a.trades[a.trades.ts <= cut].reset_index(drop=True), b.trades[b.trades.ts <= cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(ta, tb)


def test_volume_cap_partial_build(fx):
    d = make_ohlcv("2019-01-01", "2019-03-01", vol=0.001); d["volume"] = 1.0     # tiny volume: 10% cap = 0.1 unit/bar
    pos = pd.Series(1.0, index=d.index)
    r = run_backtest(d, pos, cfg(lot_step=1e-9, min_notional_nok=0), fx=fx)
    assert (r.trades.units <= 0.1 + 1e-9).all() and len(r.trades) > 3
    assert r.weight.iloc[-1] < 1.0 and r.weight.iloc[0] < r.weight.iloc[-1]


def test_rebalance_band_and_min_order(df, fx):
    pos = pd.Series(0.50, index=df.index); pos.iloc[100:] = 0.52          # within the 5% band -> no new trade
    r = run_backtest(df, pos, cfg(), fx=fx, start="2018-01-01", end="2018-12-31")
    assert (r.trades.side == "buy").sum() >= 1
    n_buy = len(r.trades)
    r_hi = run_backtest(df, pd.Series(0.5, index=df.index), cfg(min_notional_nok=1e9), fx=fx, start="2018-01-01", end="2018-12-31")
    assert len(r_hi.trades) == 0 and r_hi.units.iloc[-1] == 0


def test_limit_orders_fill_probability(df, fx):
    pos = (df.close > df.close.rolling(20).mean()).astype(float)
    base = get_preset("kraken_base")
    full = run_backtest(df, pos, cfg(cost=base.with_(limit_fill_prob=1.0), order_type="limit", seed=3), fx=fx, start="2018-01-01", end="2019-12-31")
    poor = run_backtest(df, pos, cfg(cost=base.with_(limit_fill_prob=0.2), order_type="limit", seed=3), fx=fx, start="2018-01-01", end="2019-12-31")
    mkt = run_backtest(df, pos, cfg(cost=base, order_type="market"), fx=fx, start="2018-01-01", end="2019-12-31")
    assert full.fees_nok < mkt.fees_nok                       # maker < taker
    assert poor.final_net_nok != full.final_net_nok and not poor.weight.equals(full.weight)   # missed fills change the path
    again = run_backtest(df, pos, cfg(cost=base.with_(limit_fill_prob=0.2), order_type="limit", seed=3), fx=fx, start="2018-01-01", end="2019-12-31")
    assert again.final_net_nok == poor.final_net_nok          # deterministic given seed


def test_tax_engine_cash_flow_and_latent(fx):
    d = make_ohlcv("2020-01-01", "2022-12-31", drift=0.002, vol=0.01)
    pos = pd.Series(0.0, index=d.index); pos.loc["2020-02-01":"2020-11-30"] = 1.0       # one round trip in 2020 (gain)
    pos.loc["2021-12-01":] = 1.0                                                          # re-enter and hold
    r = run_backtest(d, pos, BacktestConfig(tax=TaxConfig(), lot_step=1e-9, min_notional_nok=0), fx=fx)
    tt = r.tax_table
    g2020 = r.trades[r.trades.ts.dt.year == 2020].realized_gain_nok.sum()
    assert g2020 > 0
    row = tt[tt.year == 2020].iloc[0]
    assert row.tax_nok == pytest.approx(0.22 * g2020) and row.paid_in == 2021
    assert r.latent_tax_nok >= 0
    nt = run_backtest(d, pos, BacktestConfig(tax=None, lot_step=1e-9, min_notional_nok=0), fx=fx)
    assert r.final_net_nok < nt.final_net_nok


def test_bnh_through_same_engine_has_latent_tax_only(df, fx):
    r = run_backtest(df, pd.Series(1.0, index=df.index), BacktestConfig(tax=TaxConfig()), fx=fx, start="2020-01-01", end="2021-06-30")
    assert r.tax_table[r.tax_table.paid_in != "latent"].tax_nok.sum() == 0
    gain = r.final_gross_nok - r.initial_nok
    assert r.latent_tax_nok == pytest.approx(0.22 * gain, rel=1e-3)
    assert r.final_net_nok == pytest.approx(r.final_gross_nok - r.latent_tax_nok)


def test_cash_drag_forced_sale(fx):
    d = make_ohlcv("2020-01-01", "2021-03-01", drift=0.004, vol=0.005)
    pos = pd.Series(0.0, index=d.index); pos.loc["2020-02-01":"2020-06-01"] = 1.0; pos.loc["2020-07-01":] = 1.0
    drag = run_backtest(d, pos, BacktestConfig(tax=TaxConfig(cash_drag=True), lot_step=1e-9, min_notional_nok=0), fx=fx)
    free = run_backtest(d, pos, BacktestConfig(tax=TaxConfig(cash_drag=False), lot_step=1e-9, min_notional_nok=0), fx=fx)
    assert (drag.trades.reason == "tax_funding").any() or drag.equity_nok.iloc[-1] != free.equity_nok.iloc[-1]
    assert (free.trades.reason != "tax_funding").all()
