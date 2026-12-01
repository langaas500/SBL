"""Loaders for category `nok_fx_firi_kraken` (NOK FX, EUR/USD crypto venues, Firi/Kraken/Bitstamp live samples, fee text).

Files live in data/nok_fx_firi_kraken/{fx,bitstamp,kraken,firi,snapshots,fees}/; raw payloads in data/raw/<source>/ (gzip).
Manifest: data/manifest/nok_fx_firi_kraken.json (sources, licences, gaps, look-ahead notes).

LOOK-AHEAD / TIMING (read before use)
  * FX: Norges Bank and ECB daily fixings are 14:15 CET concertation rates, published the same afternoon; the index is the
    fixing DATE (00:00 UTC label). The value is NOT known at 00:00 UTC of that date: use `fx_asof()` (previous fixing) for
    anything timestamped before ~14:30 CET. Fixings are not revised (ECB may correct, rare).
  * Candles (bitstamp/kraken): index = bar OPEN time (UTC); values known at open + interval. Still-forming last bar is dropped.
  * Kraken files are SNAPSHOTS of the API's rolling window (720 bars), NOT long history. Firi trades = last 1000 trades only.
  * Order-book/ticker snapshot = ONE time-stamped sample (2026-12-01 ~17:56 UTC), never a spread time series.
  * `nok_price_from_eur()` is a DERIVED synthetic NOK price (EUR price x ECB EURNOK), not a tradable Firi price.
TEST split (>= 2024-01-01) is downloaded but must stay unseen: pass `end=` when exploring.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Optional

import pandas as pd

from .. import ROOT

DATA_DIR = ROOT / "data" / "nok_fx_firi_kraken"
MANIFEST = ROOT / "data" / "manifest" / "nok_fx_firi_kraken.json"


def _ts(x):
    if x is None:
        return None
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _slice(df, start, end):
    s, e = _ts(start), _ts(end)
    if s is not None:
        df = df[df.index >= s]
    if e is not None:
        df = df[df.index <= e]
    return df


def load_norges_bank(cur: str = "USD", start=None, end=None) -> pd.Series:
    """Norges Bank daily NOK per 1 unit of `cur` (USD, EUR, GBP, SEK, DKK, CHF). 1990-01-02.. Index = fixing date."""
    df = pd.read_parquet(DATA_DIR / "fx" / f"norges_bank_{cur.upper()}NOK_daily.parquet")
    return _slice(df, start, end)["nok_per_unit"].rename(f"nb_{cur.upper()}NOK")


def load_ecb(cur: str = "NOK", start=None, end=None) -> pd.Series:
    """ECB reference rate: units of `cur` per 1 EUR (NOK, USD, GBP, SEK, DKK, CHF). 1999-01-04.. Index = fixing date."""
    df = pd.read_parquet(DATA_DIR / "fx" / f"ecb_EUR{cur.upper()}_daily.parquet")
    return _slice(df, start, end)["per_eur"].rename(f"ecb_EUR{cur.upper()}")


def usdnok(source: str = "norges_bank", start=None, end=None) -> pd.Series:
    """USD/NOK daily fixing. source: 'norges_bank' (direct) or 'ecb' (EURNOK / EURUSD cross)."""
    if source == "norges_bank":
        return load_norges_bank("USD", start, end).rename("usdnok")
    if source == "ecb":
        s = (load_ecb("NOK") / load_ecb("USD")).dropna().rename("usdnok")
        return _slice(s, start, end)
    raise ValueError(source)


def eurnok(source: str = "norges_bank", start=None, end=None) -> pd.Series:
    s = load_norges_bank("EUR") if source == "norges_bank" else load_ecb("NOK")
    return _slice(s, start, end).rename("eurnok")


def fx_asof(fx: pd.Series, when: pd.DatetimeIndex) -> pd.Series:
    """Look-ahead-safe FX: for each timestamp in `when` return the latest fixing from a STRICTLY EARLIER calendar date."""
    when = pd.DatetimeIndex(when)
    shifted = fx.copy()
    shifted.index = shifted.index + pd.Timedelta(days=1)  # fixing of day D usable from D+1 00:00 UTC
    return shifted.reindex(shifted.index.union(when)).ffill().reindex(when)


def load_bitstamp(pair: str = "BTCEUR", interval: str = "1d", start=None, end=None) -> pd.DataFrame:
    """Bitstamp OHLCV (full history of the pair; EUR/USD quote). pair e.g. BTCEUR, ETHEUR, BTCUSD. interval '1d' or '1h'."""
    p = DATA_DIR / "bitstamp" / f"bitstamp_{pair.upper()}_{interval}.parquet"
    return _slice(pd.read_parquet(p), start, end)


def list_bitstamp(interval: str = "1d") -> list:
    return sorted(Path(x).name.split("_")[1] for x in glob.glob(str(DATA_DIR / "bitstamp" / f"bitstamp_*_{interval}.parquet")))


def load_kraken(pair: str = "XBTEUR", interval: str = "1d", snap: Optional[str] = None) -> pd.DataFrame:
    """Kraken OHLC SNAPSHOT (720 bars of the API window: 1d ~2y, 1h ~30d, 15m ~7.5d, 1m ~12h). Not long history."""
    pat = str(DATA_DIR / "kraken" / f"kraken_{pair.upper()}_{interval}_snap{snap or '*'}.parquet")
    files = sorted(glob.glob(pat))
    if not files:
        raise FileNotFoundError(pat)
    return pd.read_parquet(files[-1])


def load_firi_trades(market: str = "BTCNOK") -> pd.DataFrame:
    """Last 1000 public Firi trades at snapshot time (type bid/ask = taker side as reported, amount, price, total)."""
    files = sorted(glob.glob(str(DATA_DIR / "firi" / f"firi_{market.upper()}_trades_last1000_snap*.parquet")))
    if not files:
        raise FileNotFoundError(market)
    return pd.read_parquet(files[-1])


def load_orderbook_snapshot() -> dict:
    """Single time-stamped spread/depth sample (Firi, Kraken, Bitstamp) as dict; see keys 'retrieved_utc', 'venues'."""
    files = sorted(glob.glob(str(DATA_DIR / "snapshots" / "orderbook_spread_depth_*.json")))
    return json.loads(Path(files[-1]).read_text())


def snapshot_table() -> pd.DataFrame:
    snap = load_orderbook_snapshot()
    rows = [dict(venue=v, market=m, **d) for v, ms in snap["venues"].items() for m, d in ms.items()]
    return pd.DataFrame(rows).set_index(["venue", "market"])


def load_fee_text(name: str = "firi_priser") -> str:
    """Saved public fee page text (first lines carry SOURCE / RETRIEVED_UTC)."""
    return (DATA_DIR / "fees" / f"{name}.txt").read_text()


def nok_price_from_eur(base: str = "BTC", fx_source: str = "ecb", start=None, end=None) -> pd.DataFrame:
    """DERIVED daily NOK close = Bitstamp {base}EUR close x EURNOK fixing of the bar's own date minus one day (no look-ahead:
    fixing from a strictly earlier date). Not a tradable price; Firi spreads/liquidity differ (see snapshot)."""
    px = load_bitstamp(f"{base}EUR", "1d")
    fx = eurnok(fx_source)
    rate = fx_asof(fx, px.index + pd.Timedelta(days=1))  # known at bar close; uses fixings dated <= bar date
    out = px[["open", "high", "low", "close", "volume"]].copy()
    r = pd.Series(rate.values, index=px.index)
    for c in ["open", "high", "low", "close"]:
        out[c] = px[c] * r
    return _slice(out, start, end)


def manifest() -> dict:
    return json.loads(MANIFEST.read_text())
