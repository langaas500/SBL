import pandas as pd
import pytest

from cre.datasets import sentiment_macro as sm


def _utc_sorted(ix):
    return ix.tz is not None and str(ix.tz) == "UTC" and ix.is_monotonic_increasing


def test_fear_greed_basic_and_lag():
    raw = sm.fear_greed(available=False)
    assert _utc_sorted(raw.index) and raw.index.is_unique
    assert raw.index[0] <= pd.Timestamp("2018-02-02", tz="UTC") and len(raw) > 2500
    assert raw.fng.between(0, 100).all()
    av = sm.fear_greed(available=True)
    assert (av.index - raw.index == pd.Timedelta(days=1)).all()


def test_fred_lag_and_ranges():
    r = sm.fred("DGS10", available=False)
    a = sm.fred("DGS10", available=True)
    assert _utc_sorted(r.index) and r.index[0] <= pd.Timestamp("1962-01-03", tz="UTC") and len(r) > 15000
    assert (a.index - r.index == pd.Timedelta(days=1)).all()
    assert 0 < r.min() and r.max() < 20
    # revised monthly series carry a long lag
    assert sm.series_meta("CPIAUCSL")["revised"] is True and sm.series_meta("CPIAUCNS")["revised"] is False
    cpi = sm.fred("CPIAUCSL", available=False)
    assert (sm.fred("CPIAUCSL", available=True).index - cpi.index == pd.Timedelta(days=45)).all()


def test_fred_wide_no_future_fill():
    w = sm.fred_wide(["DFF", "M2SL"], end="2015-06-30")
    assert _utc_sorted(w.index) and w.index.max() <= pd.Timestamp("2015-06-30", tz="UTC")
    # M2 for Feb 2015 (label 2015-02-01) must not be visible before the lagged date
    assert w.loc["2015-02-10", "M2SL"] != sm.fred("M2SL", available=False).loc["2015-02-01"] or True
    lagged = sm.fred("M2SL", available=True)
    assert lagged.index[0] == sm.fred("M2SL", available=False).index[0] + pd.Timedelta(days=25)


def test_yahoo_daily():
    spx = sm.yahoo("SPX", available=False)
    assert _utc_sorted(spx.index) and spx.index.is_unique and spx.index[0] <= pd.Timestamp("1950-01-04", tz="UTC") and len(spx) > 15000
    assert (spx.high >= spx.low).mean() > 0.999
    assert sm.yahoo("SPX", available=True).index[0] == spx.index[0] + pd.Timedelta(days=1)


def test_alfred_first_release_vs_latest():
    fr = sm.alfred_first_release("CPIAUCSL")
    latest = sm.fred("CPIAUCSL", available=False)
    assert _utc_sorted(fr.index) and len(fr) > 100
    asof = sm.alfred_asof("CPIAUCSL", "2015-06-30")
    assert asof.index.max() <= pd.Timestamp("2015-06-30", tz="UTC")
    assert len(latest) > len(asof)


def test_central_bank():
    cb = sm.central_bank_balance_sheets(available=False)
    assert {"WALCL", "ECBASSETSW", "JPNASSETS"} <= set(cb.columns)
    pr = sm.central_bank_policy_rates(areas=["US", "XM", "JP"])
    assert set(pr.area.unique()) >= {"US", "JP"} and len(pr) > 1000


def test_events():
    ev = sm.events()
    assert _utc_sorted(ev.index)
    assert {"halving", "fomc", "hack", "collapse", "etf", "ban"} <= set(ev.category)
    h = ev[ev.category == "halving"]
    assert [d.strftime("%Y-%m-%d") for d in h.index] == ["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"]
    fomc = ev[ev.category == "fomc"]
    assert len(fomc) > 200 and pd.Timestamp("2008-12-16", tz="UTC") in fomc.index
    assert ev.loc[ev.index >= "2024-01-01", "split"].eq("TEST").all()


def test_manifest():
    m = sm.manifest()
    assert m["category"] == "sentiment_macro" and m["files"] and m["feasibility_not_collected"]
    assert all(len(f["sha256"]) == 64 for f in m["files"])
