"""Loaders for on-chain / derivatives-as-signal series (h08). All public, keyless, cached in data/ (git-ignored).

Sources (reachability verified): CoinMetrics community API (FlowInExUSD, FlowOutExUSD, AdrActCnt, CapMVRVCur), alternative.me
Fear&Greed, Binance USD-M archive `metrics` (open interest, 5-min snapshots, since 2020-09-01).
Liquidations: DATA-BLOCKED (archive 404, fapi HTTP 451, Bybit 403).
Every loader returns a daily series indexed by the UTC date the value REFERS TO; the publication lag is applied by the caller
(see hypotheses/h08). CoinMetrics history is the CURRENT revised vintage (no point-in-time vintages reachable): ASSUMPTION/limitation.
"""
from __future__ import annotations

import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
import requests

from . import ROOT
from .data import DATA_DIR, SYMBOL_MAP, _get

CM_METRICS = ["AdrActCnt", "CapMVRVCur", "FlowInExUSD", "FlowOutExUSD"]
_CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"


def load_coinmetrics_onchain(asset: str = "BTC", refresh: bool = False) -> pd.DataFrame:
    DATA_DIR.mkdir(exist_ok=True)
    f = DATA_DIR / f"coinmetrics_onchain_{asset}_1d.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)
    cols = {}
    for m in CM_METRICS:
        url, rows = None, []
        params = dict(assets=asset.lower(), metrics=m, frequency="1d", start_time="2010-01-01", page_size=10000)
        r = requests.get(_CM, params=params, timeout=60); r.raise_for_status(); j = r.json()
        rows += j["data"]
        while j.get("next_page_url"):
            r = requests.get(j["next_page_url"], timeout=60); r.raise_for_status(); j = r.json(); rows += j["data"]
        d = pd.DataFrame(rows)
        idx = pd.DatetimeIndex(pd.to_datetime(d["time"], utc=True)).normalize()
        cols[m] = pd.Series(d[m].astype(float).values, index=idx)
    df = pd.DataFrame(cols).sort_index()
    df.to_parquet(f)
    return df


def load_fear_greed(refresh: bool = False) -> pd.Series:
    DATA_DIR.mkdir(exist_ok=True)
    f = DATA_DIR / "fear_greed_1d.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)["fng"]
    r = requests.get("https://api.alternative.me/fng/?limit=0&format=json", timeout=60); r.raise_for_status()
    d = r.json()["data"]
    idx = pd.DatetimeIndex(pd.to_datetime([int(x["timestamp"]) for x in d], unit="s", utc=True)).normalize()
    s = pd.Series([float(x["value"]) for x in d], index=idx, name="fng").sort_index()
    s = s[~s.index.duplicated()]
    s.to_frame().to_parquet(f)
    return s


def _oi_day(args):
    sym, d = args
    b = _get(f"https://data.binance.vision/data/futures/um/daily/metrics/{sym}/{sym}-metrics-{d:%Y-%m-%d}.zip", retries=3)
    if not b:
        return None
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        x = pd.read_csv(z.open(z.namelist()[0]))
    if x.empty:
        return None
    last = x.iloc[-1]
    return pd.Timestamp(d, tz="UTC"), float(last["sum_open_interest"]), float(last["sum_open_interest_value"])


def load_open_interest(asset: str = "BTC", refresh: bool = False) -> pd.DataFrame:
    """Daily last 5-min snapshot of the UTC day: columns oi_coins, oi_usd (index = the day it refers to)."""
    DATA_DIR.mkdir(exist_ok=True)
    f = DATA_DIR / f"binance_um_oi_{asset}USDT_1d.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)
    sym = SYMBOL_MAP[asset]
    days = pd.date_range("2020-09-01", date.today() - pd.Timedelta(days=1)).date
    with ThreadPoolExecutor(12) as ex:
        out = [o for o in ex.map(_oi_day, [(sym, d) for d in days]) if o]
    df = pd.DataFrame(out, columns=["t", "oi_coins", "oi_usd"]).set_index("t").sort_index()
    df.to_parquet(f)
    return df
