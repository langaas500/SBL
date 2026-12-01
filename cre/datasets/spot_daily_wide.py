"""Loaders for the `spot_daily_wide` data category (wide daily crypto spot panel incl. dead/delisted assets).

Layout (all under data/spot_daily_wide/, zstd Parquet, tz-aware UTC DatetimeIndex named ``time``, one file per series):
  coinmetrics/<asset>.parquet   CoinMetrics community daily: PriceUSD, ReferenceRateUSD, CapMrktEstUSD, CapMrktCurUSD, SplyCur,
                                volume_reported_spot_usd_1d (close-only reference prices, NOT OHLC; ~3500 assets, many dead)
  binance/<SYMBOL>.parquet      data.binance.vision 1d klines (spot, USDT/BUSD/USDC quoted, incl. delisted): real OHLCV + quote_volume
  coinbase/<PRODUCT>.parquet    Coinbase Exchange 1d candles (OHLCV)
  bitstamp/<pair>.parquet       Bitstamp 1d OHLCV
  kraken/<ALTNAME>.parquet      Kraken 1d OHLCV (+vwap,count); API only serves the most recent 720 days
  coingecko/<id>.parquet        CoinGecko last-365-days price/market_cap/volume for the current top-200 (snapshot, survivors only)
  universe/pit_top150_daily.parquet   point-in-time universe: top-150 by market cap per day (cleaned: no stables/wrapped/testnets/dups)
  universe/mcap_panel_long.parquet    full long panel (price, mcap, volume, flags) for all CoinMetrics assets with a market cap

Bar convention: every index value is the bar OPEN time (UTC midnight of the day the bar covers), EXCEPT CoinMetrics, whose
``time`` is the day label of an end-of-day value; see manifest `alignment_check` for the measured relation to Binance closes.

LOOK-AHEAD: the universe on day t uses mcap at day t's close. To pick tradable assets for day t+1 use ``universe_at(t, lag_days=1)``
(default) which reads the table as of the previous day. CoinMetrics values are revised/backfilled data (not strictly point in time).
No strategy returns are computed here.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional, Sequence

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "spot_daily_wide"
MANIFEST = ROOT / "data" / "manifest" / "spot_daily_wide.json"
SOURCES = ("coinmetrics", "binance", "coinbase", "bitstamp", "kraken", "coingecko")
OHLCV = ["open", "high", "low", "close", "volume"]


def list_symbols(source: str) -> list[str]:
    """Symbols (file stems) available for a source."""
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    return sorted(p.stem for p in (DATA / source).glob("*.parquet"))


def load_series(source: str, symbol: str) -> pd.DataFrame:
    """Raw per-symbol frame as stored (UTC DatetimeIndex 'time')."""
    f = DATA / source / f"{symbol}.parquet"
    if not f.exists():
        raise FileNotFoundError(f"{source}/{symbol} not in data/spot_daily_wide (see list_symbols)")
    df = pd.read_parquet(f)
    if df.index.tz is None or str(df.index.tz) != "UTC":
        raise ValueError("stored index is not UTC")
    return df


def load_ohlcv(source: str, symbol: str) -> pd.DataFrame:
    """open/high/low/close/volume for an exchange source (binance, coinbase, bitstamp, kraken)."""
    if source in ("coinmetrics", "coingecko"):
        raise ValueError("coinmetrics/coingecko are close-only; use load_close()")
    return load_series(source, symbol)[OHLCV]


def load_coinmetrics(asset: str) -> pd.DataFrame:
    return load_series("coinmetrics", asset)


def load_close(assets: Optional[Sequence[str]] = None, source: str = "coinmetrics", start=None, end=None) -> pd.DataFrame:
    """Wide close panel (index=time, columns=symbol). coinmetrics: PriceUSD filled by ReferenceRateUSD."""
    assets = list(assets) if assets is not None else list_symbols(source)
    cols = {}
    for a in assets:
        try:
            d = load_series(source, a)
        except FileNotFoundError:
            continue
        if source == "coinmetrics":
            s = d["PriceUSD"].fillna(d["ReferenceRateUSD"]) if "ReferenceRateUSD" in d else d["PriceUSD"]
        elif source == "coingecko":
            s = d["price"]
        else:
            s = d["close"]
        cols[a] = s
    out = pd.DataFrame(cols).sort_index()
    if start is not None:
        out = out.loc[pd.Timestamp(start, tz="UTC") if pd.Timestamp(start).tz is None else pd.Timestamp(start):]
    if end is not None:
        out = out.loc[: pd.Timestamp(end, tz="UTC") if pd.Timestamp(end).tz is None else pd.Timestamp(end)]
    return out


def load_universe_daily() -> pd.DataFrame:
    """Point-in-time top-150 table: columns time, asset, name, rank_core, rank_incl_stables, mcap, mcap_src, price, volume_usd."""
    return pd.read_parquet(DATA / "universe" / "pit_top150_daily.parquet")


def load_mcap_panel() -> pd.DataFrame:
    return pd.read_parquet(DATA / "universe" / "mcap_panel_long.parquet")


def universe_at(date, n: int = 100, lag_days: int = 1) -> list[str]:
    """Assets in the top-n (cleaned ranking) as known at the close of ``date - lag_days``; so the list is usable on ``date``.
    Raises if the table has fewer than n assets that day (early years: CoinMetrics coverage is thin)."""
    t = pd.Timestamp(date)
    t = (t.tz_localize("UTC") if t.tz is None else t.tz_convert("UTC")).normalize() - pd.Timedelta(days=lag_days)
    u = load_universe_daily()
    s = u[(u["time"] == t) & (u["rank_core"] <= n)].sort_values("rank_core")
    if s.empty:
        raise ValueError(f"no universe row for {t.date()}")
    return s["asset"].tolist()


def manifest() -> dict:
    return json.loads(MANIFEST.read_text())
