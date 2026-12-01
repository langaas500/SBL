"""h11 carry unit tests: look-ahead (prefix invariance, future perturbation), delta-neutrality, funding sign. Offline, synthetic data."""
import numpy as np
import pandas as pd
import pytest
from cre.tax import TaxConfig

from cre.hypotheses import h11_funding_basis_carry_always_on as h
from cre.runner import assert_causal
import cre.hypotheses.h11_funding_basis_carry_always_on as mod


def _data(n=500, seed=0, basis=0.0, fund=1e-4):
    rng = np.random.default_rng(seed)
    ix = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    c = 10000 * np.exp(np.cumsum(rng.normal(0.001, 0.03, n)))
    o = np.r_[c[0], c[:-1]]
    spot = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.01, "low": np.minimum(o, c) * 0.99, "close": c}, ix)
    perp = spot * (1 + basis)
    return h.CarryData(spot, perp, pd.Series(fund * 3, ix))


def _run(d, k=None, mf=1.0, preset="firi", tax=None):
    end = str((d.spot.index[-1] if k is None else d.spot.index[k - 1]).date())
    return h.simulate(d, "2020-01-01", end, mf, preset, tax=tax)


def test_signal_constant_and_causal():
    d = _data()
    assert_causal(mod, d.spot, {"mf": 1.0})
    assert (h.signal(d.spot, {}) == 1.0).all()


@pytest.mark.parametrize("k", [100, 250, 400])
def test_prefix_invariance_of_equity(k):
    d = _data()
    full = _run(d)
    cut = h.CarryData(d.spot.iloc[:k], d.perp.iloc[:k], d.funding.iloc[:k])
    part = _run(cut)
    # gross path up to k-1 identical (the last point of `part` is the exit-adjusted net value, only equity_gross is compared)
    pd.testing.assert_series_equal(part.equity_gross, full.equity_gross.iloc[:k], check_names=False)


def test_future_perturbation_does_not_change_past():
    d = _data(); k = 300
    base = _run(d).equity_gross.iloc[:k]
    spot = d.spot.copy(); perp = d.perp.copy(); f = d.funding.copy()
    spot.iloc[k:] *= 3.0; perp.iloc[k:] *= 0.4; f.iloc[k:] = 0.5
    pert = h.simulate(h.CarryData(spot, perp, f), "2020-01-01", str(d.spot.index[-1].date()), 1.0, "firi").equity_gross.iloc[:k]
    pd.testing.assert_series_equal(base, pert, check_names=False)


def test_funding_not_credited_before_its_day():
    d = _data(fund=0.0)
    f2 = d.funding.copy(); f2.iloc[200] = 0.01
    a = _run(d).equity_gross; b = h.simulate(h.CarryData(d.spot, d.perp, f2), "2020-01-01", str(d.spot.index[-1].date()), 1.0, "firi").equity_gross
    assert np.allclose(a.iloc[:200], b.iloc[:200]) and b.iloc[200] > a.iloc[200]


def test_delta_neutral_zero_cost_equity_flat(monkeypatch):
    monkeypatch.setattr(mod, "PERP_TAKER_FEE", 0.0); monkeypatch.setattr(mod, "PERP_SLIP", 0.0)
    d = _data(fund=0.0)
    r = _run(d, preset="zero", tax=TaxConfig(enabled=False))
    assert np.allclose(r.equity_gross.values, 100_000.0, rtol=1e-9)    # spot == perp, no funding, no cost: PROOF of neutrality


def test_positive_funding_earns_and_negative_pays():
    up = _run(_data(fund=1e-4), preset="zero").equity_gross.iloc[-1]
    dn = _run(_data(fund=-1e-4), preset="zero").equity_gross.iloc[-1]
    assert up > 100_000.0 > dn


def test_liquidation_detected_when_margin_thin():
    d = _data(n=60)
    d.perp.iloc[30:, :] *= 1.0
    spot = d.spot.copy(); perp = d.perp.copy()
    perp.iloc[30:] *= 5.0                       # perp (only) squeezes 5x: short leg blows through 0.5 margin
    r = h.simulate(h.CarryData(spot, perp, d.funding), "2020-01-01", str(d.spot.index[-1].date()), 0.5, "zero")
    assert r.liquidations >= 1


def test_liquidation_uses_adverse_excursion_from_open_not_close():
    # crash day: high far above close but price FALLS -> a short must not be flagged liquidated by high-vs-close arithmetic
    d = _data(n=40)
    spot = d.spot.copy(); perp = d.perp.copy()
    perp.iloc[20, perp.columns.get_loc("close")] = perp.iloc[20]["open"] * 0.5
    perp.iloc[20, perp.columns.get_loc("high")] = perp.iloc[20]["open"] * 1.02
    r = h.simulate(h.CarryData(spot, perp, d.funding), "2020-01-01", str(d.spot.index[-1].date()), 1.0, "zero")
    assert r.liquidations == 0
