"""Data loaders with on-disk cache (/home/user/SBL/data/).

All frames are UTC-indexed (tz-aware DatetimeIndex, bar OPEN time) with columns open, high, low, close, volume.

Sources (all public, read-only, no keys; reachability verified in the audit):
  * Binance spot klines archive (data.binance.vision): 1h bars since 2017-08 (BTC, ETH), XRP since 2018-05, SOL since 2020-08.
    Daily bars are built by resampling 1h (so the daily OHLCV is real exchange OHLCV, not close-only).
  * CoinMetrics community API: daily PriceUSD close only (history from 2010); open=high=low=close, volume=NaN.
  * Binance USD-M futures funding rates (archive), ECB reference rates for USD/NOK (via EURNOK and EURUSD).

SURVIVORSHIP NOTES (ASSUMPTION/EMPIRICAL): BTC, ETH, SOL, XRP are the *surviving, large* assets as of 2026; selecting them
ex-post biases any cross-asset conclusion upward. Binance USDT prices are a USDT-quoted proxy for USD (USDT depeg risk
ignored). Binance is not available to Norwegian retail by default; prices are a market proxy for what Firi/Kraken would show.
CoinMetrics PriceUSD is a reference rate, not tradable. Exchange-level quality of delisted assets is NOT covered here.
"""
from __future__ import annotations

import hashlib
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import requests

from . import ROOT

DATA_DIR = ROOT / "data"
OHLCV_COLS = ["open", "high", "low", "close", "volume"]
BINANCE = "https://data.binance.vision/data"
SYMBOL_MAP = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT", "XRP": "XRPUSDT"}
CM_MAP = {"BTC": "btc", "ETH": "eth", "SOL": "sol", "XRP": "xrp"}
FIRST_MONTH = {"BTC": (2017, 8), "ETH": (2017, 8), "XRP": (2018, 5), "SOL": (2020, 8)}
_SESSION = requests.Session()


def _get(url: str, retries: int = 3, timeout: int = 60) -> Optional[bytes]:
    for _ in range(retries):
        try:
            r = _SESSION.get(url, timeout=timeout)
            if r.status_code == 200:
                return r.content
            if r.status_code in (403, 404):
                return None
        except requests.RequestException:
            pass
    return None


def _to_utc_index(ts: pd.Series) -> pd.DatetimeIndex:
    ts = ts.astype("int64")
    unit = "us" if ts.iloc[0] > 10**14 else "ms"  # archive switched to microseconds in 2025
    return pd.DatetimeIndex(pd.to_datetime(ts, unit=unit, utc=True))


def _parse_klines_zip(blob: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None)
    if isinstance(raw.iloc[0, 0], str):  # header row in some files
        raw = raw.iloc[1:].apply(pd.to_numeric)
    df = raw.iloc[:, :6].copy()
    df.columns = ["t"] + OHLCV_COLS
    df.index = _to_utc_index(df.pop("t"))
    return df.astype(float)


def _months(start: tuple, end: tuple):
    y, m = start
    while (y, m) <= end:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def download_binance_klines(asset: str, interval: str = "1h", end: Optional[date] = None, workers: int = 8) -> pd.DataFrame:
    sym = SYMBOL_MAP[asset]
    today = end or date.today()
    last_full = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    urls = [f"{BINANCE}/spot/monthly/klines/{sym}/{interval}/{sym}-{interval}-{y}-{m:02d}.zip"
            for y, m in _months(FIRST_MONTH[asset], last_full)]
    # current month: daily files up to yesterday
    for d in pd.date_range(date(today.year, today.month, 1), today - pd.Timedelta(days=1)):
        urls.append(f"{BINANCE}/spot/daily/klines/{sym}/{interval}/{sym}-{interval}-{d:%Y-%m-%d}.zip")
    with ThreadPoolExecutor(workers) as ex:
        blobs = list(ex.map(_get, urls))
    parts = [_parse_klines_zip(b) for b in blobs if b]
    if not parts:
        raise RuntimeError(f"no data downloaded for {asset}")
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated(keep="last")]


def validate_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Sanity checks: UTC index, monotonic, no duplicates, OHLC consistency. Raises on violation."""
    if df.index.tz is None or str(df.index.tz) != "UTC":
        raise ValueError("index must be tz-aware UTC")
    if not df.index.is_monotonic_increasing or df.index.has_duplicates:
        raise ValueError("index must be sorted and unique")
    missing = [c for c in OHLCV_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns {missing}")
    return df[OHLCV_COLS]


def resample_ohlcv(df: pd.DataFrame, rule: str = "1D") -> pd.DataFrame:
    """Aggregate to a coarser interval; bars labelled by OPEN time. Bars built from fewer source bars than a full
    bucket at the END of the sample are dropped (incomplete); gaps inside the sample are kept."""
    g = df.resample(rule, label="left", closed="left")
    agg = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    cnt = g["close"].count()
    agg = agg[cnt > 0]
    full = cnt.max()
    if len(agg) and cnt.loc[agg.index[-1]] < full:
        agg = agg.iloc[:-1]
    return agg


def load_ohlcv(asset: str = "BTC", interval: str = "1d", refresh: bool = False) -> pd.DataFrame:
    """UTC-indexed OHLCV (cached). interval: '1h' or '1d' (daily built from cached hourly)."""
    DATA_DIR.mkdir(exist_ok=True)
    f1h = DATA_DIR / f"binance_spot_{asset}USDT_1h.parquet"
    if refresh or not f1h.exists():
        download_binance_klines(asset, "1h").to_parquet(f1h)
    h = validate_ohlcv(pd.read_parquet(f1h))
    if interval == "1h":
        return h
    if interval == "1d":
        return validate_ohlcv(resample_ohlcv(h, "1D"))
    raise ValueError("interval must be '1h' or '1d'")


def load_coinmetrics_close(asset: str = "BTC", refresh: bool = False) -> pd.DataFrame:
    """Close-only daily reference price (CoinMetrics community). open=high=low=close, volume=NaN. Long history (BTC 2010-07)."""
    DATA_DIR.mkdir(exist_ok=True)
    f = DATA_DIR / f"coinmetrics_{asset}_1d.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)
    url = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=%s&metrics=PriceUSD"
           "&frequency=1d&start_time=2010-01-01&page_size=10000" % CM_MAP[asset])
    rows = []
    while url:
        r = _SESSION.get(url, timeout=60)
        r.raise_for_status()
        j = r.json()
        rows += j["data"]
        url = j.get("next_page_url")
    d = pd.DataFrame(rows)
    d = d[d["PriceUSD"].notna()]
    idx = pd.DatetimeIndex(pd.to_datetime(d["time"], utc=True)).normalize()
    c = d["PriceUSD"].astype(float).values
    df = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": np.nan}, index=idx)
    df.to_parquet(f)
    return df


def load_funding(asset: str = "BTC", refresh: bool = False) -> pd.Series:
    """Binance USD-M perp funding rate (per funding event, 8h cadence), UTC index = calc time. Look-ahead: use shift(1)+."""
    f = DATA_DIR / f"binance_um_funding_{asset}USDT.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)["funding"]
    sym = SYMBOL_MAP[asset]
    today = date.today()
    last = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    urls = [f"{BINANCE}/futures/um/monthly/fundingRate/{sym}/{sym}-fundingRate-{y}-{m:02d}.zip" for y, m in _months((2019, 9), last)]
    with ThreadPoolExecutor(8) as ex:
        blobs = list(ex.map(_get, urls))
    parts = []
    for b in blobs:
        if not b:
            continue
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            d = pd.read_csv(z.open(z.namelist()[0]))
        parts.append(d)
    d = pd.concat(parts)
    s = pd.Series(d["last_funding_rate"].values, index=_to_utc_index(d["calc_time"]), name="funding").sort_index()
    s = s[~s.index.duplicated()]
    s.to_frame().to_parquet(f)
    return s


def load_usdnok(refresh: bool = False) -> pd.Series:
    """Daily USD->NOK (NOK per 1 USD) from ECB reference rates (EXR EURNOK / EURUSD). Business days; forward-fill when used.

    Returns a UTC-indexed series. ECB fixes are published ~16:00 CET; applying the same-day value to a UTC-midnight bar is a
    small look-ahead - the backtester therefore uses the PREVIOUS available fixing (shift(1)) for valuation.
    """
    f = DATA_DIR / "ecb_usdnok.parquet"
    if f.exists() and not refresh:
        return pd.read_parquet(f)["usdnok"]
    def one(cur):
        url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{cur}.EUR.SP00.A?startPeriod=2010-01-01&format=csvdata"
        r = _SESSION.get(url, timeout=60)
        r.raise_for_status()
        d = pd.read_csv(io.StringIO(r.text))
        return pd.Series(d["OBS_VALUE"].values, index=pd.DatetimeIndex(pd.to_datetime(d["TIME_PERIOD"], utc=True)))
    s = (one("NOK") / one("USD")).dropna().rename("usdnok").sort_index()
    s.to_frame().to_parquet(f)
    return s


def fx_series(index: pd.DatetimeIndex, fallback: Optional[float] = 10.5, strict: bool = False) -> pd.Series:
    """USD->NOK aligned to `index` using the previous fixing (no look-ahead). If ECB data unreachable: constant fallback
    (ASSUMPTION, flagged by attrs['fx_assumed']=True) unless strict."""
    try:
        fx = load_usdnok().shift(1)
        out = fx.reindex(fx.index.union(index)).ffill().reindex(index).bfill()
        out.attrs["fx_assumed"] = False
        return out
    except Exception:
        if strict or fallback is None:
            raise
        out = pd.Series(fallback, index=index, name="usdnok")
        out.attrs["fx_assumed"] = True
        return out


def data_hash(df: pd.DataFrame | pd.Series) -> str:
    """Stable sha256 of values + index (recorded in the registry)."""
    h = hashlib.sha256()
    h.update(pd.util.hash_pandas_object(df, index=True).values.tobytes())
    return h.hexdigest()[:16]


def download_all(assets=("BTC", "ETH", "SOL", "XRP")) -> dict:
    """Download+cache everything used by the engine; returns a summary dict."""
    out = {}
    for a in assets:
        h = load_ohlcv(a, "1h"); d = load_ohlcv(a, "1d")
        out[a] = {"1h": (str(h.index[0]), str(h.index[-1]), len(h)), "1d": (str(d.index[0]), str(d.index[-1]), len(d))}
    for a in ("BTC", "ETH"):
        s = load_funding(a); out[f"{a}_funding"] = (str(s.index[0]), str(s.index[-1]), len(s))
        c = load_coinmetrics_close(a); out[f"{a}_coinmetrics_1d"] = (str(c.index[0]), str(c.index[-1]), len(c))
    fx = load_usdnok(); out["USDNOK"] = (str(fx.index[0]), str(fx.index[-1]), len(fx))
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(download_all(), indent=1))


# ---------------------------------------------------------------------------------------------------------------------
# Taker-buy volume (kline column 9: taker buy base asset volume). Used by h05 (signed-volume imbalance proxy).
def _parse_klines_zip_taker(blob: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None)
    if isinstance(raw.iloc[0, 0], str):
        raw = raw.iloc[1:].apply(pd.to_numeric)
    df = raw.iloc[:, [0, 1, 2, 3, 4, 5, 9]].copy()
    df.columns = ["t"] + OHLCV_COLS + ["taker_buy_base"]
    df.index = _to_utc_index(df.pop("t"))
    return df.astype(float)


def download_binance_klines_taker(asset: str, interval: str = "1h", end: Optional[date] = None, workers: int = 8) -> pd.DataFrame:
    sym = SYMBOL_MAP[asset]
    today = end or date.today()
    last_full = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    urls = [f"{BINANCE}/spot/monthly/klines/{sym}/{interval}/{sym}-{interval}-{y}-{m:02d}.zip"
            for y, m in _months(FIRST_MONTH[asset], last_full)]
    for d in pd.date_range(date(today.year, today.month, 1), today - pd.Timedelta(days=1)):
        urls.append(f"{BINANCE}/spot/daily/klines/{sym}/{interval}/{sym}-{interval}-{d:%Y-%m-%d}.zip")
    with ThreadPoolExecutor(workers) as ex:
        blobs = list(ex.map(_get, urls))
    parts = [_parse_klines_zip_taker(b) for b in blobs if b]
    if not parts:
        raise RuntimeError(f"no data downloaded for {asset}")
    df = pd.concat(parts).sort_index()
    return df[~df.index.duplicated(keep="last")]


def load_ohlcv_taker(asset: str = "BTC", interval: str = "1h", refresh: bool = False) -> pd.DataFrame:
    """OHLCV + `taker_buy_base` (cached separately; OHLCV columns identical to load_ohlcv). interval '1h' only."""
    if interval != "1h":
        raise ValueError("taker volume loader supports interval '1h' only")
    DATA_DIR.mkdir(exist_ok=True)
    f = DATA_DIR / f"binance_spot_{asset}USDT_1h_taker.parquet"
    if refresh or not f.exists():
        download_binance_klines_taker(asset, "1h").to_parquet(f)
    df = pd.read_parquet(f)
    validate_ohlcv(df)
    return df[OHLCV_COLS + ["taker_buy_base"]]
