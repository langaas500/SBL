import pandas as pd
import pytest

from cre.datasets import derivatives as dv

pytestmark = pytest.mark.skipif(not (dv.DATA / "binance_um_funding").exists(), reason="derivatives data not downloaded")


def _utc_sorted(d):
    assert str(d.index.tz) == "UTC" and d.index.is_monotonic_increasing and not d.index.has_duplicates


def test_funding_btc():
    f = dv.load_funding("BTCUSDT")
    _utc_sorted(f)
    assert f.index[0] < pd.Timestamp("2020-02-01", tz="UTC") and len(f) > 6000
    assert f.abs().max() < 0.05  # per-interval funding is a small fraction


def test_funding_panel_includes_delisted():
    syms = dv.list_symbols("binance_um_funding")
    assert len(syms) > 300
    p = dv.load_funding_panel(syms[:5])
    assert p.shape[1] >= 1


def test_premium_mark_index_consistency():
    pr = dv.load_premium("BTCUSDT", "1h")
    mk = dv.load_mark("BTCUSDT", "1h")
    ix = dv.load_index_price("BTCUSDT", "1h")
    _utc_sorted(pr)
    assert (mk.high >= mk.low - 1e-9).all()
    j = mk.close.to_frame("m").join(ix.close.rename("i"), how="inner").dropna()
    assert ((j.m / j.i - 1).abs() < 0.05).mean() > 0.99


def test_metrics_oi():
    m = dv.load_metrics("BTCUSDT")
    _utc_sorted(m)
    assert {"sum_open_interest", "sum_open_interest_value", "sum_taker_long_short_vol_ratio"} <= set(m.columns)
    assert (m.sum_open_interest.dropna() >= 0).all() and (m.sum_open_interest == 0).mean() < 0.01  # a few zero glitches in the archive


def test_dvol_range():
    d = dv.load_dvol("BTC", "1d")
    _utc_sorted(d)
    assert d.close.between(10, 300).all()


def test_manifest_has_hashes():
    m = dv.load_manifest()
    assert m["category"] == "derivatives" and m["files"]
    assert all(len(v["sha256"]) == 64 for v in m["files"].values())
