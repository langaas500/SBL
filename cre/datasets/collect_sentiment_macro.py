"""Downloader for category `sentiment_macro` (raw layer). Public, unauthenticated, read-only endpoints only.

Raw payloads are written ONCE to data/raw/sentiment_macro/<source>/<name>__<UTCstamp>.<ext>.gz and never overwritten.
Processing into parquet is done by `build_sentiment_macro.py`. Polite: few workers, small sleeps, retries with backoff.
Usage: python -m cre.datasets.collect_sentiment_macro <step> [<step>...]   steps: fng fred alfred yahoo bis fomc hn wiki misc
"""
from __future__ import annotations

import gzip
import sys
import time
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .. import ROOT

RAW = ROOT / "data" / "raw" / "sentiment_macro"
UA = "Mozilla/5.0 (academic research; read-only; low rate)"
S = requests.Session()


def get(url, params=None, retries=4, timeout=60, sleep=0.3, ua=None):
    for a in range(retries):
        try:
            r = S.get(url, params=params, timeout=timeout, headers={"User-Agent": ua} if ua else None)
            if r.status_code == 200:
                time.sleep(sleep)
                return r
            if r.status_code in (404, 400, 401, 403):
                return r
            time.sleep(3 * (a + 1))
        except requests.RequestException:
            time.sleep(3 * (a + 1))
    return None


def save_raw(source, name, content, ext):
    d = RAW / source
    d.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    p = d / f"{name}__{stamp}.{ext}.gz"
    b = content if isinstance(content, bytes) else content.encode()
    p.write_bytes(gzip.compress(b, 6))
    return p


def have(source, name):
    d = RAW / source
    return d.exists() and any(d.glob(f"{name}__*"))


FRED_IDS = """DFF FEDFUNDS DFEDTARU DFEDTARL DFEDTAR DGS10 DGS2 DGS3MO DGS1 DGS5 DGS30 DGS20 DGS7 DGS3 DGS6MO DTB3 DPRIME T10Y2Y T10Y3M T10YIE T5YIE T5YIFR DFII10
M2SL M2NS WM2NS M1SL BOGMBASE TOTRESNS DTWEXBGS DTWEXAFEGS DTWEXEMEGS DTWEXM TWEXB DEXUSEU DEXJPUS DEXNOUS DEXUSUK DEXCHUS DEXCAUS DEXSZUS DEXKOUS DEXINUS DEXMXUS DEXBZUS DEXUSAL
VIXCLS VXNCLS OVXCLS GVZCLS RVXCLS VXVCLS SP500 NASDAQCOM NASDAQ100 DJIA NIKKEI225 CPIAUCSL CPIAUCNS CPILFESL PCEPI PCEPILFE UNRATE PAYEMS ICSA CCSA LNS11300060 UMCSENT HOUST INDPRO GDP GDPC1
WALCL WSHOSHO WSHOMCB WLRRAL WRESBAL WTREGEN RRPONTSYD H41RESPPALGTRFNWW ECBASSETSW JPNASSETS BAMLH0A0HYM2 BAMLC0A0CM BAMLC0A4CBBB
DCOILWTICO DCOILBRENTEU DHHNGSP PALLFNFINDEXQ PCOPPUSDM POILBREUSDM STLFSI4 NFCI ANFCI SOFR IUDSOIA USEPUINDXD USEPUINDXM TEDRATE MORTGAGE30US USREC RECPROUSM156N
CBBTCUSD CBETHUSD ECBDFR ECBMLFR ECBMRRFR IRSTCI01NOM156N IRLTLT01NOM156N CP0000EZ19M086NEST""".split()

ALFRED_IDS = ["CPIAUCSL", "CPILFESL", "PAYEMS", "UNRATE", "M2SL", "PCEPI", "INDPRO", "GDPC1"]

YAHOO = {"^GSPC": "SPX", "^NDX": "NDX", "^IXIC": "IXIC", "^DJI": "DJI", "^RUT": "RUT", "^VIX": "VIX", "^TNX": "TNX_10y_yield_x10",
         "GC=F": "GOLD_FUT", "SI=F": "SILVER_FUT", "CL=F": "WTI_FUT", "HG=F": "COPPER_FUT", "DX-Y.NYB": "DXY", "EURUSD=X": "EURUSD",
         "USDNOK=X": "USDNOK", "USDJPY=X": "USDJPY", "^FTSE": "FTSE100", "^N225": "N225", "^GDAXI": "DAX", "^STOXX50E": "STOXX50",
         "^OSEAX": "OSEAX", "GLD": "GLD", "SPY": "SPY", "QQQ": "QQQ", "TLT": "TLT", "HYG": "HYG", "UUP": "UUP", "GBTC": "GBTC",
         "IBIT": "IBIT", "FBTC": "FBTC", "ETHE": "ETHE", "MSTR": "MSTR", "COIN": "COIN", "BITO": "BITO", "BTC-USD": "BTCUSD_yahoo",
         "ETH-USD": "ETHUSD_yahoo", "^MOVE": "MOVE", "^SKEW": "SKEW"}


def step_fng():
    r = get("https://api.alternative.me/fng/", {"limit": 0, "format": "json", "date_format": ""})
    save_raw("alternative_me", "fng_full", r.content, "json")


def step_fred():
    def f(i):
        if have("fred", i):
            return i, "skip"
        r = get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": i})
        if r is not None and r.status_code == 200 and r.text.startswith("observation_date"):
            save_raw("fred", i, r.content, "csv")
            return i, "ok"
        return i, getattr(r, "status_code", "ERR")
    with ThreadPoolExecutor(4) as ex:
        for i, s in ex.map(f, FRED_IDS):
            print("fred", i, s, flush=True)


def step_alfred():
    """Monthly real-time snapshots (vintage_date = last day of month) from 2010-01. Each snapshot: last 4y of observations."""
    months = []
    y, m = 2010, 1
    today = dt.date.today()
    while (y, m) <= (today.year, today.month):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        last = dt.date(ny, nm, 1) - dt.timedelta(days=1)
        if last < today:
            months.append(last)
        y, m = ny, nm
    jobs = [(sid, v) for sid in ALFRED_IDS for v in months]

    def f(j):
        sid, v = j
        name = f"{sid}_{v:%Y%m%d}"
        if have("alfred", name):
            return 1
        cosd = dt.date(v.year - 4, v.month, 1)
        r = get("https://alfred.stlouisfed.org/graph/alfredgraph.csv", {"id": sid, "vintage_date": v.isoformat(), "cosd": cosd.isoformat()}, sleep=0.15)
        if r is not None and r.status_code == 200 and r.text.startswith("observation_date"):
            save_raw("alfred", name, r.content, "csv")
            return 1
        print("alfred fail", name, getattr(r, "status_code", "ERR"), flush=True)
        return 0
    with ThreadPoolExecutor(4) as ex:
        n = sum(ex.map(f, jobs))
    print("alfred ok", n, "of", len(jobs))


def step_yahoo():
    for sym, nm in YAHOO.items():
        if have("yahoo", nm + "_d1full"):
            continue
        r = None  # NOTE: range=max silently coarsens to monthly/quarterly bars; explicit period1/period2 gives true daily
        for a in range(5):
            r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(sym)}",
                    {"period1": -2208988800, "period2": int(time.time()), "interval": "1d", "events": "div,split"}, retries=1, ua="Mozilla/5.0 (research-bot; contact: none)")
            if r is not None and r.status_code == 200:
                break
            time.sleep(10 * (a + 1))
        if r is not None and r.status_code == 200:
            save_raw("yahoo", nm + "_d1full", r.content, "json")
            print("yahoo ok", sym, len(r.content), flush=True)
        else:
            print("yahoo FAIL", sym, getattr(r, "status_code", "ERR"), flush=True)
        time.sleep(3)


def step_bis():
    for flow, key, nm in [("WS_CBPOL", "M.", "cbpol_monthly_all")]:
        if have("bis", nm):
            continue
        r = get(f"https://stats.bis.org/api/v1/data/{flow}/{key}", {"format": "csv"}, timeout=180)
        print("bis", nm, getattr(r, "status_code", "ERR"), len(r.content) if r is not None else 0, flush=True)
        if r is not None and r.status_code == 200:
            save_raw("bis", nm, r.content, "csv")
    r = get("https://data.norges-bank.no/api/data/IR/B.KPRA..?format=csv&startPeriod=1990-01-01&bom=include")
    print("norges policy", getattr(r, "status_code", "ERR"))
    if r is not None and r.status_code == 200:
        save_raw("norges_bank", "policy_rate_KPRA", r.content, "csv")


def step_fomc():
    r = get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
    save_raw("federalreserve", "fomccalendars", r.content, "html")
    for y in range(2000, 2021):
        r = get(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm")
        if r is not None and r.status_code == 200:
            save_raw("federalreserve", f"fomchistorical{y}", r.content, "html")
        else:
            print("fomc hist fail", y, getattr(r, "status_code", "ERR"))


def step_hn():
    """Weekly count of Hacker News stories matching a keyword (Algolia public API, hitsPerPage=0 -> nbHits only)."""
    import json
    start = dt.datetime(2009, 1, 1, tzinfo=dt.timezone.utc)
    end = dt.datetime.now(dt.timezone.utc)
    weeks = []
    t = start
    while t < end:
        weeks.append(t)
        t += dt.timedelta(days=7)
    for kw in ["bitcoin", "ethereum", "crypto"]:
        if have("hackernews", kw):
            continue

        def f(w):
            a, b = int(w.timestamp()), int((w + dt.timedelta(days=7)).timestamp())
            r = get("https://hn.algolia.com/api/v1/search_by_date", {"query": kw, "tags": "story", "hitsPerPage": 0,
                                                                     "numericFilters": f"created_at_i>={a},created_at_i<{b}"}, sleep=0.1)
            return (w.date().isoformat(), r.json().get("nbHits") if r is not None and r.status_code == 200 else None)
        with ThreadPoolExecutor(4) as ex:
            rows = list(ex.map(f, weeks))
        save_raw("hackernews", kw, json.dumps(rows), "json")
        print("hn", kw, len(rows), sum(v is None for _, v in rows), flush=True)


def step_wiki():
    for art in ["Bitcoin", "Cryptocurrency", "Ethereum", "Bitcoin_Cash"]:
        if have("wikimedia", art):
            continue
        for a in range(6):
            r = get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{art}/daily/20150701/20261130", retries=1, ua="sbl-research-script/0.1 (low-rate; read-only)")
            if r is not None and r.status_code == 200:
                save_raw("wikimedia", art, r.content, "json")
                print("wiki ok", art, flush=True)
                break
            print("wiki retry", art, getattr(r, "status_code", "ERR"), flush=True)
            time.sleep(20 * (a + 1))
        time.sleep(5)


def step_misc():
    r = get("https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv")
    if r is not None and r.status_code == 200:
        save_raw("github_datasets", "gold_prices_monthly", r.content, "csv")
    r = get("https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv")
    if r is not None and r.status_code == 200:
        save_raw("github_datasets", "sp500_shiller_monthly", r.content, "csv")
    r = get("https://huggingface.co/api/datasets", {"search": "bitcoin", "limit": 40, "full": "false"})
    if r is not None and r.status_code == 200:
        save_raw("huggingface", "search_bitcoin", r.content, "json")
    r = get("https://huggingface.co/api/datasets", {"search": "crypto sentiment", "limit": 40})
    if r is not None and r.status_code == 200:
        save_raw("huggingface", "search_crypto_sentiment", r.content, "json")


if __name__ == "__main__":
    for s in sys.argv[1:]:
        print("== step", s, flush=True)
        globals()["step_" + s]()
