import numpy as np
import pandas as pd
import pytest

from cre.datasets import spot_intraday as si


def _mk(n=100, start="2020-01-01", step="1h", extra=True, drop=()):
    idx = pd.date_range(start, periods=n, freq=step, tz="UTC", name="open_time")
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    df = pd.DataFrame({"open": np.r_[c[0], c[:-1]], "high": c * 1.01, "low": c * 0.99, "close": c, "volume": rng.uniform(1, 2, n)}, index=idx)
    if extra:
        df["quote_volume"] = df.volume * c
        df["trades"] = 10
        df["taker_buy_base"] = df.volume * 0.4
        df["taker_buy_quote"] = df.quote_volume * 0.4
    return df.drop(index=idx[list(drop)])


@pytest.fixture
def ddir(tmp_path):
    _mk().to_parquet(tmp_path / "binance_BTCUSDT_1h.parquet")
    _mk(drop=[10, 11]).to_parquet(tmp_path / "binance_ETHUSDT_1h.parquet")
    _mk(extra=False).to_parquet(tmp_path / "bitstamp_BTCUSD_1h.parquet")
    _mk(extra=False, n=3, start="2026-12-01 15:00").to_parquet(tmp_path / "coinbase_BTC-USD_1h.parquet")
    return tmp_path


def test_load_binance_columns_and_utc(ddir):
    df = si.load_binance("BTCUSDT", "1h", data_dir=ddir)
    assert str(df.index.tz) == "UTC" and set(si.BINANCE_COLS) <= set(df.columns)
    assert (df.taker_buy_base <= df.volume).all()


def test_slice_and_end_inclusive(ddir):
    df = si.load_binance("BTCUSDT", "1h", start="2020-01-01 05:00", end="2020-01-01 10:00", data_dir=ddir)
    assert df.index[0] == pd.Timestamp("2020-01-01 05:00", tz="UTC") and df.index[-1] == pd.Timestamp("2020-01-01 10:00", tz="UTC")


def test_missing_file_raises(ddir):
    with pytest.raises(FileNotFoundError):
        si.load_binance("NOPEUSDT", "1h", data_dir=ddir)


def test_gaps_detected(ddir):
    g = si.find_gaps(si.load_binance("ETHUSDT", "1h", data_dir=ddir))
    assert len(g) == 1 and g.n_missing.iloc[0] == 2 and g.start.iloc[0] == pd.Timestamp("2020-01-01 10:00", tz="UTC")


def test_panel_keeps_nan_no_ffill(ddir):
    p = si.load_panel(["BTCUSDT", "ETHUSDT", "MISSING"], data_dir=ddir)
    assert list(p.columns) == ["BTCUSDT", "ETHUSDT"] and p["ETHUSDT"].isna().sum() == 2


def test_multi_venue_and_incomplete_bar_dropped(ddir):
    m = si.multi_venue_close("BTC", "USD", data_dir=ddir)
    assert set(m.columns) == {"binance", "bitstamp", "coinbase"}
    cb = si.load_venue("coinbase", "BTC-USD", data_dir=ddir)
    assert cb.index.max() < si.COMPLETE_BEFORE and len(cb) == 2  # bars at 15:00,16:00 kept; 17:00 dropped


def test_available_at_is_open_plus_interval(ddir):
    df = si.load_binance("BTCUSDT", "1h", data_dir=ddir)
    assert (si.available_at(df) - df.index == pd.Timedelta(hours=1)).all()


def test_validate_rejects_naive_and_duplicates():
    df = _mk(extra=False)
    with pytest.raises(ValueError):
        si.validate_candles(df.tz_localize(None))
    with pytest.raises(ValueError):
        si.validate_candles(pd.concat([df, df.iloc[:1]]).sort_index())


def test_list_series(ddir):
    t = si.list_series(ddir)
    assert set(t.venue) == {"binance", "bitstamp", "coinbase"} and len(t) == 4


@pytest.mark.skipif(not (si.DATA_DIR / "binance_BTCUSDT_1h.parquet").exists(), reason="real data not downloaded")
def test_real_btc_hourly_sane():
    df = si.load_binance("BTCUSDT", "1h", end="2023-12-31 23:00")
    assert df.index[0] < pd.Timestamp("2017-09-01", tz="UTC") and len(df) > 50000
    assert (df.taker_buy_base <= df.volume * (1 + 1e-9)).all() and (df.trades >= 0).all()
