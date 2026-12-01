"""Loaders for category `sentiment_macro` (sentiment, macro, central-bank, cross-asset daily, attention proxies, event table).

Files: data/sentiment_macro/{fng,fred,alfred,yahoo,bis,gold,equity_long,attention,events}/*.parquet (all UTC DatetimeIndex).
Raw payloads: data/raw/sentiment_macro/<source>/ (gzip, immutable). Manifest: data/manifest/sentiment_macro.json.

LOOK-AHEAD RULES (read before use)
  * Index = observation LABEL (date the value refers to), NOT the date it became public. Use `available=True` (default for
    `fred`, `fred_wide`, `yahoo`) to shift the index forward by a conservative publication lag (see sentiment_macro_meta.FRED_META)
    so the value is stamped with a date on which it is safe to trade on. Set available=False only for descriptive work.
  * REVISED series (CPIAUCSL, PAYEMS, M2SL, GDP, NFCI, STLFSI4, EPU, ...): the FRED files hold the LATEST vintage (fetched 2026-12-01)
    = look-ahead. For point-in-time use `alfred_first_release()` / `alfred_asof()` (monthly snapshot panel, 2010+) or NSA series.
  * USREC is a hindsight label (NBER announces months later). Never a feature.
  * Fear & Greed (alternative.me): methodology changed over time and history is vendor-recomputed: treat as revised/unaudited.
  * Events: see sentiment_macro_events.py; only FOMC rows are fetched/verified. The TEST split (>= 2024-01-01) is present in files;
    pass end= when exploring.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from .. import ROOT
from .sentiment_macro_meta import FRED_META, YAHOO_META

DATA_DIR = ROOT / "data" / "sentiment_macro"
MANIFEST = ROOT / "data" / "manifest" / "sentiment_macro.json"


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


def _read(group, name):
    p = DATA_DIR / group / f"{name}.parquet"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing; run python -m cre.datasets.build_sentiment_macro")
    return pd.read_parquet(p)


def list_series(group: Optional[str] = None) -> list[str]:
    groups = [group] if group else [p.name for p in DATA_DIR.iterdir() if p.is_dir()]
    return sorted(f"{g}/{p.stem}" for g in groups for p in (DATA_DIR / g).glob("*.parquet"))


def manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def fear_greed(start=None, end=None, available: bool = True) -> pd.DataFrame:
    """alternative.me Crypto Fear & Greed daily (2018-02-01+). columns fng (0-100), fng_class. available=True shifts +1 day."""
    df = _read("fng", "alternative_me_fng_1d")
    if available:
        df = df.copy()
        df.index = df.index + pd.Timedelta(days=1)
    return _slice(df, start, end)


def fred(series: str, start=None, end=None, available: bool = True) -> pd.Series:
    """FRED series as float Series (latest vintage!). available=True adds the conservative publication lag to the index."""
    df = _read("fred", series)["value"].rename(series)
    if available:
        df = df.copy()
        df.index = df.index + pd.Timedelta(days=FRED_META[series]["lag_days_conservative"])
    return _slice(df, start, end)


def fred_wide(series: Iterable[str], start=None, end=None, available: bool = True, ffill: bool = True) -> pd.DataFrame:
    """Daily (UTC) wide frame of several FRED series, forward-filled onto the union daily grid after applying lags."""
    cols = [fred(s, available=available) for s in series]
    out = pd.concat(cols, axis=1, sort=True)
    out = out[~out.index.duplicated(keep="last")]
    if ffill:
        out = out.resample("D").last().ffill()
    return _slice(out, start, end)


def series_meta(series: str) -> dict:
    return FRED_META[series] if series in FRED_META else YAHOO_META[series]


def yahoo(name: str, start=None, end=None, available: bool = True) -> pd.DataFrame:
    """Yahoo daily OHLCV(+adjclose), index = session date (00:00 UTC). available=True shifts +1 day (close known after session)."""
    df = _read("yahoo", name)
    if available:
        df = df.copy()
        df.index = df.index + pd.Timedelta(days=1)
    return _slice(df, start, end)


def alfred_vintages(series: str) -> pd.DataFrame:
    """Long panel of monthly real-time snapshots (columns obs_date, vintage, value)."""
    return _read("alfred", f"{series}_monthly_vintages").reset_index(drop=True)


def alfred_first_release(series: str) -> pd.Series:
    """Value of each observation as first seen in a month-end snapshot, indexed by the SNAPSHOT date (when it was known).
    Granularity is monthly: a value first published mid-month is stamped with that month's last day (conservative)."""
    v = alfred_vintages(series).sort_values(["obs_date", "vintage"])
    first = v.groupby("obs_date", as_index=False).first()
    return first.set_index("vintage")["value"].rename(series + "_first").sort_index()


def alfred_asof(series: str, asof) -> pd.Series:
    """Series as known at the latest snapshot <= asof (index = obs_date)."""
    v = alfred_vintages(series)
    t = _ts(asof)
    v = v[v["vintage"] <= t]
    if v.empty:
        raise ValueError("no snapshot before asof")
    return v[v["vintage"] == v["vintage"].max()].set_index("obs_date")["value"].rename(series)


def central_bank_policy_rates(areas: Optional[Iterable[str]] = None, start=None, end=None) -> pd.DataFrame:
    """BIS WS_CBPOL monthly policy rates, long format (area, policy_rate)."""
    df = _read("bis", "cbpol_monthly_all")
    if areas is not None:
        df = df[df.area.isin(list(areas))]
    return _slice(df, start, end)


def central_bank_balance_sheets(start=None, end=None, available: bool = True) -> pd.DataFrame:
    """Fed (WALCL), ECB (ECBASSETSW), BoJ (JPNASSETS) total assets, native currencies/units (USD mn, EUR mn, JPY 100mn) - NOT FX-converted."""
    return fred_wide(["WALCL", "ECBASSETSW", "JPNASSETS"], start, end, available)


def gold_monthly(start=None, end=None) -> pd.DataFrame:
    return _slice(_read("gold", "gold_monthly_1833"), start, end)


def attention(name: str, start=None, end=None) -> pd.DataFrame:
    """name e.g. 'hackernews_bitcoin_weekly' or 'wikipedia_pageviews_Bitcoin_1d'."""
    return _slice(_read("attention", name), start, end)


def events(category: Optional[str] = None, start=None, end=None) -> pd.DataFrame:
    df = _read("events", "events")
    if category:
        df = df[df.category == category]
    return _slice(df, start, end)
