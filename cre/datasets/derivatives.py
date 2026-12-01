"""Loaders for the `derivatives` data category (perp funding, premium/mark/index klines, OI/long-short/taker metrics,
liquidation snapshots, implied-vol indices, option end-of-hour summaries, multi-venue funding histories).

Layout (data/derivatives/<series_dir>/<SYMBOL>.parquet, zstd, tz-aware UTC DatetimeIndex named ``time``):
  binance_um_funding/<SYM>        funding_rate per settlement (8h/4h/1h; ``funding_interval_hours``), ALL listed USD-M symbols (incl. delisted)
  binance_cm_funding/<SYM>        coin-margined funding
  binance_um_premiumIndexKlines_1h|_1d, binance_um_markPriceKlines_1h, binance_um_indexPriceKlines_1h, binance_um_klines_1d
                                  OHLC of premium index (fraction of index), mark price, index price; klines_1d = traded futures OHLCV
  binance_um_metrics_5m/<BTC,ETH> 5-minute snapshots: open interest (contracts / USD), top-trader & global long/short ratios, taker buy/sell vol ratio
  binance_um_metrics_1h/<SYM>     same fields, on-the-hour snapshots only (original timestamps) for ~21 more symbols (top-24 list)
  binance_cm_liquidationSnapshot  forced-order snapshots 2023-06..2024-10 (coin-margined contracts only; USD-M archive is empty)
  binance_bvol_index_1m           Binance BVOL implied-vol index, 1-minute last (2023-06-20..2026-11)
  binance_option_eohsummary       Binance options hourly chain summary w/ IV and greeks (2023-05..2023-10 only)
  deribit_funding, deribit_dvol_1d|_1h, deribit_futures_1d (perp + expired dated futures)
  hyperliquid_funding, okx_funding, okx_rubik_*, kraken_futures_funding, gate_funding, bitget_funding, dydx_funding,
  bitfinex_deriv_status, bybit_premium_index_1m (inverse BTC/ETH only, 2019-10..2020-03)

TIMESTAMP CONVENTIONS: kline-type series are indexed by bar OPEN time (value known only at close = index + interval).
Funding series are indexed by the funding SETTLEMENT time (the rate is known at/just before this time; the Binance rate
is *realised* at calc_time). Metrics are indexed by the snapshot ``create_time`` as printed by Binance (publication lag: files
appear next day; treat the value as available no earlier than index + 5min and in practice use lag>=1 bar).
LOOK-AHEAD: all exchange series are not revised after publication (point-in-time), except DVOL/BVOL which are recomputed index
values (assumed stable). No strategy returns are computed here. See data/manifest/derivatives.json for details.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "derivatives"
MANIFEST = ROOT / "data" / "manifest" / "derivatives.json"


def list_series() -> pd.DataFrame:
    """Table of (series_dir, symbol, path) for every stored parquet file."""
    rows = [(p.parent.name, p.stem, p) for p in sorted(DATA.glob("*/*.parquet"))]
    return pd.DataFrame(rows, columns=["series", "symbol", "path"])


def list_symbols(series: str) -> list[str]:
    return sorted(p.stem for p in (DATA / series).glob("*.parquet"))


def load_series(series: str, symbol: str, start=None, end=None) -> pd.DataFrame:
    """Generic loader; verifies the index is UTC, sorted, unique."""
    f = DATA / series / f"{symbol}.parquet"
    if not f.exists():
        raise FileNotFoundError(f"{series}/{symbol} not in data/derivatives (see list_series)")
    df = pd.read_parquet(f)
    if df.index.tz is None or str(df.index.tz) != "UTC":
        raise ValueError("stored index is not UTC")
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise ValueError("index not sorted/unique")
    if start is not None:
        df = df[df.index >= pd.Timestamp(start, tz="UTC") if pd.Timestamp(start).tzinfo is None else df.index >= pd.Timestamp(start)]
    if end is not None:
        df = df[df.index < pd.Timestamp(end, tz="UTC") if pd.Timestamp(end).tzinfo is None else df.index < pd.Timestamp(end)]
    return df


def load_funding(symbol: str = "BTCUSDT", venue: str = "binance_um", start=None, end=None) -> pd.Series:
    """Funding rate per settlement (fraction per interval, NOT annualised). venue: binance_um, binance_cm, deribit (interest_8h),
    hyperliquid (hourly), okx, gate, bitget, dydx, kraken_futures."""
    series = {"binance_um": "binance_um_funding", "binance_cm": "binance_cm_funding", "deribit": "deribit_funding",
              "hyperliquid": "hyperliquid_funding", "okx": "okx_funding", "gate": "gate_funding", "bitget": "bitget_funding",
              "dydx": "dydx_funding", "kraken": "kraken_futures_funding"}[venue]
    df = load_series(series, symbol, start, end)
    col = {"binance_um": "funding_rate", "binance_cm": "funding_rate", "deribit": "interest_8h", "hyperliquid": "fundingRate",
           "okx": "fundingRate", "gate": "funding_rate", "bitget": "fundingRate", "dydx": "rate",
           "kraken": "relativeFundingRate"}[venue]
    return df[col].rename("funding_rate")


def load_funding_panel(symbols, venue: str = "binance_um", start=None, end=None) -> pd.DataFrame:
    """Wide (time x symbol) funding panel; unbalanced (delisted symbols stay in with NaN afterwards)."""
    cols = {}
    for s in symbols:
        try:
            cols[s] = load_funding(s, venue, start, end)
        except FileNotFoundError:
            continue
    return pd.DataFrame(cols).sort_index()


def load_premium(symbol: str = "BTCUSDT", interval: str = "1h", start=None, end=None) -> pd.DataFrame:
    """Premium index klines (futures minus index, as fraction): open/high/low/close."""
    return load_series(f"binance_um_premiumIndexKlines_{interval}", symbol, start, end)[["open", "high", "low", "close"]]


def load_mark(symbol: str = "BTCUSDT", interval: str = "1h", start=None, end=None) -> pd.DataFrame:
    return load_series(f"binance_um_markPriceKlines_{interval}", symbol, start, end)[["open", "high", "low", "close"]]


def load_index_price(symbol: str = "BTCUSDT", interval: str = "1h", start=None, end=None) -> pd.DataFrame:
    return load_series(f"binance_um_indexPriceKlines_{interval}", symbol, start, end)[["open", "high", "low", "close"]]


def load_metrics(symbol: str = "BTCUSDT", start=None, end=None) -> pd.DataFrame:
    """Open interest (sum_open_interest in contracts, sum_open_interest_value in USD), long/short ratios, taker buy/sell volume ratio.
    5-minute for BTCUSDT/ETHUSDT, hourly snapshots for the other symbols."""
    for s in ("binance_um_metrics_5m", "binance_um_metrics_1h"):
        if (DATA / s / f"{symbol}.parquet").exists():
            return load_series(s, symbol, start, end)
    raise FileNotFoundError(symbol)


def load_dvol(currency: str = "BTC", interval: str = "1d", start=None, end=None) -> pd.DataFrame:
    """Deribit DVOL (30d implied vol index, % points) OHLC. Index = bar open."""
    return load_series(f"deribit_dvol_{interval}", currency, start, end)


def load_liquidations(symbol: str = "BTCUSD_PERP", start=None, end=None) -> pd.DataFrame:
    """Binance COIN-M forced-order snapshots (2023-06-25..2024-10). Event-level rows: side, price, average_price, quantities."""
    return load_series("binance_cm_liquidationSnapshot", symbol, start, end)


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())
