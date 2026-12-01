"""Loaders for intraday spot candles (category `spot_intraday`).

Files live in data/spot_intraday/, UTC tz-aware index = bar OPEN time, one parquet per (venue, symbol, interval):
  binance_<SYMBOL>_<1h|1m>.parquet : open high low close volume quote_volume trades taker_buy_base taker_buy_quote
  <bitstamp|coinbase|bitfinex|okx>_<PAIR>_1h.parquet : open high low close volume (okx also vol_ccy, quote_volume)
  kraken_<PAIR>_1h_snap<YYYYMMDD>.parquet / gemini_*_snap*.parquet : short snapshots (720 / ~1450 bars), NOT history.
See data/manifest/spot_intraday.json for sources, licences, gaps, survivorship and look-ahead notes.

LOOK-AHEAD: bars are labelled by OPEN time; the bar's values are only known at open_time + interval. Use `.shift(1)`
(or `available_at()`) before using them as a signal for trading at open_time. Taker-buy columns are part of the bar.
SPLITS: the TEST split (>= 2024-01-01) is downloaded but must stay unseen; pass `end=` (e.g. cre.splits TRAIN end) when
exploring. Venue files drop the final, still-forming bar via COMPLETE_BEFORE.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from .. import ROOT

DATA_DIR = ROOT / "data" / "spot_intraday"
MANIFEST = ROOT / "data" / "manifest" / "spot_intraday.json"
# bars with open_time >= this were still forming when the REST venues were queried (retrieved 2026-12-01 ~17:xx UTC)
COMPLETE_BEFORE = pd.Timestamp("2026-12-01 17:00:00", tz="UTC")
VENUES = ("binance", "bitstamp", "coinbase", "bitfinex", "okx")
BINANCE_COLS = ["open", "high", "low", "close", "volume", "quote_volume", "trades", "taker_buy_base", "taker_buy_quote"]
OHLCV = ["open", "high", "low", "close", "volume"]
_FREQ = {"1h": pd.Timedelta(hours=1), "1m": pd.Timedelta(minutes=1)}


def _ts(x) -> Optional[pd.Timestamp]:
    if x is None:
        return None
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _slice(df: pd.DataFrame, start, end) -> pd.DataFrame:
    s, e = _ts(start), _ts(end)
    if s is not None:
        df = df[df.index >= s]
    if e is not None:
        df = df[df.index <= e]  # inclusive of the bar OPENED at `end`
    return df


def validate_candles(df: pd.DataFrame) -> pd.DataFrame:
    """UTC, sorted, unique index; OHLC columns present. Raises ValueError on violation."""
    if df.index.tz is None or str(df.index.tz) != "UTC":
        raise ValueError("index must be tz-aware UTC")
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise ValueError("index must be sorted and unique")
    miss = [c for c in OHLCV if c not in df.columns]
    if miss:
        raise ValueError(f"missing columns {miss}")
    return df


def list_series(data_dir: Path | None = None) -> pd.DataFrame:
    """Table of available files: venue, symbol, interval, snapshot flag, path."""
    d = Path(data_dir) if data_dir else DATA_DIR
    rows = []
    for p in sorted(d.glob("*.parquet")):
        parts = p.stem.split("_")
        rows.append({"venue": parts[0], "symbol": parts[1], "interval": parts[2], "snapshot": len(parts) > 3, "path": p})
    return pd.DataFrame(rows, columns=["venue", "symbol", "interval", "snapshot", "path"])


def load_binance(symbol: str = "BTCUSDT", interval: str = "1h", start=None, end=None, data_dir: Path | None = None) -> pd.DataFrame:
    """Binance spot klines incl. quote_volume, trades, taker_buy_base, taker_buy_quote. Taker sell = volume - taker_buy_base."""
    p = Path(data_dir or DATA_DIR) / f"binance_{symbol}_{interval}.parquet"
    if not p.exists():
        raise FileNotFoundError(p)
    return validate_candles(_slice(pd.read_parquet(p), start, end))


def load_venue(venue: str, pair: str, interval: str = "1h", start=None, end=None, data_dir: Path | None = None,
               drop_incomplete: bool = True) -> pd.DataFrame:
    """Hourly candles of a non-Binance venue (bitstamp btcusd -> pair 'BTCUSD'; coinbase 'BTC-USD'; bitfinex 'BTCUSD'; okx 'BTCUSDT')."""
    if venue == "binance":
        return load_binance(pair, interval, start, end, data_dir)
    p = Path(data_dir or DATA_DIR) / f"{venue}_{pair}_{interval}.parquet"
    if not p.exists():
        raise FileNotFoundError(p)
    df = pd.read_parquet(p)
    if drop_incomplete:
        df = df[df.index < COMPLETE_BEFORE]
    return validate_candles(_slice(df, start, end))


def load_snapshot(venue: str, pair: str, data_dir: Path | None = None) -> pd.DataFrame:
    """Latest short snapshot (kraken last 720 hourly bars, gemini ~1450 bars). Not a history source."""
    fs = sorted(Path(data_dir or DATA_DIR).glob(f"{venue}_{pair}_1h_snap*.parquet"))
    if not fs:
        raise FileNotFoundError(f"{venue} {pair}")
    return validate_candles(pd.read_parquet(fs[-1]))


def load_panel(symbols: Iterable[str], field: str = "close", interval: str = "1h", start=None, end=None,
               data_dir: Path | None = None) -> pd.DataFrame:
    """Wide (time x symbol) panel of one Binance field. Missing bars stay NaN (no forward fill); symbols are listed/delisted
    at different dates, so the panel is unbalanced (delisted pairs are kept, which reduces survivorship bias)."""
    cols = {}
    for s in symbols:
        try:
            cols[s] = load_binance(s, interval, start, end, data_dir)[field]
        except FileNotFoundError:
            continue
    return pd.DataFrame(cols).sort_index()


def multi_venue_close(base: str = "BTC", quote: str = "USD", start=None, end=None, data_dir: Path | None = None,
                      venues: Iterable[str] = VENUES) -> pd.DataFrame:
    """Hourly close of `base` on each venue for cross-venue comparison. quote in {'USD','EUR'}; Binance uses USDT for 'USD'
    and EUR for 'EUR'; okx uses USDT. Columns = venues that have the file. USDT != USD (basis not removed)."""
    names = {"binance": base + ("USDT" if quote == "USD" else "EUR"), "bitstamp": base + quote, "coinbase": f"{base}-{quote}",
             "bitfinex": base + quote, "okx": base + ("USDT" if quote == "USD" else "EUR")}
    out = {}
    for v in venues:
        try:
            out[v] = load_venue(v, names[v], "1h", start, end, data_dir)["close"]
        except FileNotFoundError:
            continue
    return pd.DataFrame(out).sort_index()


def available_at(df: pd.DataFrame, interval: str = "1h") -> pd.DatetimeIndex:
    """Time at which each bar's values are fully known (open_time + interval)."""
    return df.index + _FREQ[interval]


def find_gaps(df: pd.DataFrame, interval: str = "1h") -> pd.DataFrame:
    """Missing-bar runs: columns start (first missing open_time), n_missing."""
    step = _FREQ[interval]
    d = df.index.to_series().diff()
    big = d[d > step]
    return pd.DataFrame({"start": big.index - big + step, "n_missing": (big // step - 1).astype(int)}).reset_index(drop=True)


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())
