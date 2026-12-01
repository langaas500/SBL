import pandas as pd
import pytest

from cre.datasets import nok_fx_firi_kraken as d


def test_fx_basic():
    nb = d.usdnok("norges_bank")
    ecb = d.usdnok("ecb")
    assert nb.index.tz is not None and nb.index.is_monotonic_increasing and nb.index.is_unique
    assert nb.index[0] <= pd.Timestamp("1990-01-05", tz="UTC") and len(nb) > 9000
    j = nb.to_frame("nb").join(ecb.rename("ecb"), how="inner")
    assert len(j) > 6000
    assert ((j.nb / j.ecb - 1).abs() < 0.01).mean() > 0.99  # fixings agree to <1% on nearly all days
    assert 3 < nb.min() and nb.max() < 15


def test_fx_asof_no_lookahead():
    nb = d.usdnok()
    day = pd.Timestamp("2020-03-10", tz="UTC")
    v = d.fx_asof(nb, pd.DatetimeIndex([day]))
    assert v.iloc[0] == nb[nb.index < day].iloc[-1]


def test_bitstamp_and_derived_nok():
    b = d.load_bitstamp("BTCEUR", "1d")
    assert b.index.tz is not None and b.index.is_unique and (b.high >= b.low).all()
    nok = d.nok_price_from_eur("BTC", end="2021-12-31")
    assert nok.close.dropna().iloc[-1] > 100000  # NOK per BTC, sanity
    assert len(d.list_bitstamp("1d")) > 10


def test_kraken_snapshot_and_orderbook():
    k = d.load_kraken("XBTEUR", "1d")
    assert len(k) > 600 and k.index.tz is not None and (k.high >= k.low).all()
    t = d.snapshot_table()
    assert ("firi", "BTCNOK") in t.index and (t.spread_bps >= 0).all()
    assert d.load_orderbook_snapshot()["note"].startswith("SINGLE")


def test_fees_and_manifest():
    assert "RETRIEVED_UTC" in d.load_fee_text("firi_priser")
    m = d.manifest()
    assert m["category"] == "nok_fx_firi_kraken" and m["files"]
