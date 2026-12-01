import pandas as pd
import pytest

from cre.datasets import spot_daily_wide as sd

pytestmark = pytest.mark.skipif(not (sd.DATA / "universe").exists(), reason="data not downloaded")


def test_sources_nonempty():
    assert len(sd.list_symbols("coinmetrics")) > 500
    assert "BTCUSDT" in sd.list_symbols("binance")


def test_coinmetrics_btc_utc_sorted():
    d = sd.load_coinmetrics("btc")
    assert str(d.index.tz) == "UTC" and d.index.is_monotonic_increasing and not d.index.has_duplicates
    assert d["PriceUSD"].dropna().iloc[0] < 1  # 2010 prices


def test_binance_ohlc_consistent():
    d = sd.load_ohlcv("binance", "BTCUSDT")
    assert (d.high >= d[["open", "close"]].max(axis=1) - 1e-9).mean() > 0.999
    assert (d.low <= d[["open", "close"]].min(axis=1) + 1e-9).mean() > 0.999
    assert d.index.is_unique


def test_universe_pit_and_lag():
    u = sd.load_universe_daily()
    assert (u.groupby("time").rank_core.max() <= 150).all()
    a = sd.universe_at("2022-01-01", n=20)
    assert len(a) == 20 and "btc" in a and "luna" not in a[:5]
    # the lagged read must come from 2021-12-31
    row = u[(u.time == "2021-12-31") & (u.rank_core <= 20)].sort_values("rank_core").asset.tolist()
    assert a == row


def test_dead_assets_present():
    u = sd.load_universe_daily()
    last = u.groupby("asset").time.max()
    assert (last < pd.Timestamp("2026-06-01", tz="UTC")).sum() > 20  # delisted/dead assets are retained


def test_wide_close_panel():
    p = sd.load_close(["btc", "eth", "ltc"])
    assert list(p.columns) == ["btc", "eth", "ltc"] and p.index.is_monotonic_increasing
