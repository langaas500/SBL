"""Raw -> processed builder for `sentiment_macro`. Reads data/raw/sentiment_macro (never modified), writes
data/sentiment_macro/<group>/<name>.parquet (zstd) + data/manifest/sentiment_macro.json. Idempotent (rewrites processed only)."""
from __future__ import annotations

import glob
import gzip
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .. import ROOT
from .sentiment_macro_events import EVENTS
from .sentiment_macro_meta import FRED_META, YAHOO_META

RAW = ROOT / "data" / "raw" / "sentiment_macro"
OUT = ROOT / "data" / "sentiment_macro"
MAN = ROOT / "data" / "manifest" / "sentiment_macro.json"
files_meta: list[dict] = []


def latest_raw(source, name):
    c = sorted(glob.glob(str(RAW / source / f"{name}__*")))
    return Path(c[-1]) if c else None


def rd(p):
    return gzip.open(p).read()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(df, group, name, **meta):
    d = OUT / group
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name}.parquet"
    df.to_parquet(p, compression="zstd")
    idx = df.index
    files_meta.append(dict(path=str(p.relative_to(ROOT)), group=group, name=name, rows=int(len(df)),
                           first=str(idx.min()) if len(df) and not isinstance(idx, pd.RangeIndex) else None,
                           last=str(idx.max()) if len(df) and not isinstance(idx, pd.RangeIndex) else None,
                           sha256=sha(p), size_bytes=p.stat().st_size, **meta))
    return p


def utc(idx):
    return pd.DatetimeIndex(pd.to_datetime(idx)).tz_localize("UTC") if pd.DatetimeIndex(pd.to_datetime(idx)).tz is None else idx


def build_fng():
    p = latest_raw("alternative_me", "fng_full")
    j = json.loads(rd(p))
    df = pd.DataFrame(j["data"])
    df["ts"] = pd.to_datetime(df["timestamp"].astype("int64"), unit="s", utc=True)
    df = df.set_index("ts").sort_index()
    out = pd.DataFrame({"fng": df["value"].astype(float), "fng_class": df["value_classification"]})
    out.index.name = "date"
    write(out, "fng", "alternative_me_fng_1d", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p))
    return out


def build_fred():
    for sid, meta in FRED_META.items():
        p = latest_raw("fred", sid)
        if p is None:
            continue
        df = pd.read_csv(io.BytesIO(rd(p)))
        df.columns = ["date", "value"]
        df["value"] = pd.to_numeric(df["value"], errors="coerce")  # '.' = missing
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize("UTC")
        df = df.set_index("date").sort_index()
        nmiss = int(df["value"].isna().sum())
        df = df.dropna()
        write(df, "fred", sid, raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), missing_dropped=nmiss, **meta)


def build_alfred():
    for sid in sorted({Path(f).name.split("_")[0] for f in glob.glob(str(RAW / "alfred" / "*"))}):
        rows = []
        fl = sorted(glob.glob(str(RAW / "alfred" / f"{sid}_*")))
        for f in fl:
            v = re.search(r"_(\d{8})__", Path(f).name).group(1)
            df = pd.read_csv(io.BytesIO(rd(f)))
            df.columns = ["obs_date", "value"]
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            df["vintage"] = pd.Timestamp(v)
            rows.append(df.dropna())
        if not rows:
            continue
        pan = pd.concat(rows, ignore_index=True)
        pan["obs_date"] = pd.to_datetime(pan["obs_date"])
        pan["obs_date"] = pan["obs_date"].dt.tz_localize("UTC")
        pan["vintage"] = pan["vintage"].dt.tz_localize("UTC")
        pan = pan.sort_values(["obs_date", "vintage"]).reset_index(drop=True)
        write(pan.set_index("vintage", drop=False).rename_axis("idx"), "alfred", f"{sid}_monthly_vintages",
              n_snapshots=len(fl), note="long panel: obs_date, vintage (month-end snapshot date, UTC), value; value is as known on the vintage date")


def build_yahoo():
    for nm, meta in YAHOO_META.items():
        p = latest_raw("yahoo", nm + "_d1full")
        if p is None:
            continue
        j = json.loads(rd(p))["chart"]["result"][0]
        q = j["indicators"]["quote"][0]
        ts = pd.to_datetime(j["timestamp"], unit="s", utc=True)
        df = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]}, index=ts)
        adj = j["indicators"].get("adjclose")
        if adj:
            df["adjclose"] = adj[0]["adjclose"]
        df.index = df.index.normalize()  # session date, 00:00 UTC label (session open hours are same UTC date for these symbols)
        df.index.name = "date"
        df = df[~df.index.duplicated(keep="last")].dropna(subset=["close"]).sort_index()
        fetched = pd.Timestamp(re.search(r"__(\d{8})T", p.name).group(1), tz="UTC")
        n0 = len(df)
        df = df[df.index < fetched]  # drop the still-forming session of the fetch day
        write(df, "yahoo", nm, raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), yahoo_symbol=j["meta"]["symbol"], dropped_incomplete_last_bar=n0 - len(df), **meta)


def build_bis():
    for nm in ["cbpol_monthly_all"]:
        p = latest_raw("bis", nm)
        if p is None:
            continue
        df = pd.read_csv(io.BytesIO(rd(p)), usecols=["FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE"], low_memory=False)
        df["TIME_PERIOD"] = pd.to_datetime(df["TIME_PERIOD"], errors="coerce")
        df = df.dropna(subset=["TIME_PERIOD", "OBS_VALUE"])
        df["TIME_PERIOD"] = df["TIME_PERIOD"].dt.tz_localize("UTC")
        df = df.rename(columns={"REF_AREA": "area", "TIME_PERIOD": "date", "OBS_VALUE": "policy_rate"}).drop(columns="FREQ")
        df = df.set_index("date").sort_index()
        write(df, "bis", nm, raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), n_areas=int(df.area.nunique()),
              lag_days_conservative=35 if "monthly" in nm else 2, revised=False,
              note="BIS central bank policy rates (WS_CBPOL); long format area/policy_rate; monthly = average/end of month as BIS defines; licence: BIS terms (free use with attribution)")
    p = latest_raw("norges_bank", "policy_rate_KPRA")
    if p is not None:
        df = pd.read_csv(io.BytesIO(rd(p)), sep=";")
        write(df, "bis", "norges_bank_policy_rate_raw", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p))


def build_github():
    p = latest_raw("github_datasets", "gold_prices_monthly")
    if p is not None:
        df = pd.read_csv(io.BytesIO(rd(p)))
        df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize("UTC")
        df = df.set_index("Date").rename(columns={"Price": "gold_usd_oz"})
        write(df, "gold", "gold_monthly_1833", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), lag_days_conservative=45, revised=False,
              source_url="https://github.com/datasets/gold-prices", note="monthly average, World-Bank/Measuring Worth style compilation; pre-1968 official price fixed. Check upstream licence (datasets.io: PDDL for pipeline, source data CC-BY?)")
    p = latest_raw("github_datasets", "sp500_shiller_monthly")
    if p is not None:
        df = pd.read_csv(io.BytesIO(rd(p)))
        df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize("UTC")
        df = df.set_index("Date")
        write(df, "equity_long", "sp500_shiller_monthly", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), lag_days_conservative=45, revised=True,
              source_url="https://github.com/datasets/s-and-p-500", note="Robert Shiller monthly S&P composite, dividends, earnings, CPI, long rate, CAPE; earnings/CPI are revised/interpolated (NOT point-in-time)")


def build_attention():
    for kw in ["bitcoin", "ethereum", "crypto"]:
        p = latest_raw("hackernews", kw)
        if p is None:
            continue
        rows = json.loads(rd(p))
        df = pd.DataFrame(rows, columns=["week_start", f"hn_{kw}_stories"])
        df["week_start"] = pd.to_datetime(df["week_start"]).dt.tz_localize("UTC")
        df = df.set_index("week_start")
        write(df, "attention", f"hackernews_{kw}_weekly", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), lag_days_conservative=8, revised=False,
              source_url="https://hn.algolia.com/api", note="weekly count of HN stories matching keyword (Algolia nbHits, hitsPerPage=0); week [start, start+7d); counts can drift as items are deleted/flagged")
    for art in ["Bitcoin", "Cryptocurrency", "Ethereum", "Bitcoin_Cash"]:
        p = latest_raw("wikimedia", art)
        if p is None:
            continue
        items = json.loads(rd(p))["items"]
        df = pd.DataFrame({"views": [i["views"] for i in items]},
                          index=pd.to_datetime([i["timestamp"][:8] for i in items], format="%Y%m%d", utc=True))
        df.index.name = "date"
        write(df, "attention", f"wikipedia_pageviews_{art}_1d", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), lag_days_conservative=1, revised=False,
              source_url="https://wikimedia.org/api/rest_v1/", note="en.wikipedia all-access user daily views; day D complete after 00:00 UTC D+1")


def build_news():
    p = latest_raw("huggingface", "edaschau_bitcoin_news_BTC_match_title")
    if p is None:
        return
    df = pd.read_csv(p, usecols=["time_unix", "title", "url", "source", "title_matches"], compression="gzip", low_memory=False)
    df["time"] = pd.to_datetime(df["time_unix"], unit="s", utc=True)
    df = df.drop(columns="time_unix").dropna(subset=["time", "title"]).sort_values("time").drop_duplicates(["title", "time"]).set_index("time")
    write(df, "attention", "yahoo_finance_bitcoin_news_titles", raw=str(p.relative_to(ROOT)), raw_sha256=sha(p), lag_days_conservative=0, revised=False,
          source_url="https://huggingface.co/datasets/edaschau/bitcoin_news", licence="OpenRAIL (HF card); articles scraped from Yahoo Finance by third party, copyright of publishers: use titles/metadata only, do not redistribute text",
          note="titles with BTC/bitcoin/crypto keyword in TITLE; article bodies dropped; timestamp = publication time UTC; coverage uneven (scraped), survivorship: only still-online articles")


def parse_fomc():
    """Return list of (year, decision_date Timestamp, kind, flag_sep, src). Decision day = LAST day of the meeting."""
    MN = {m: i + 1 for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
    MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
    def txt(p):
        t = rd(p).decode("utf8", "ignore")
        t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
    def mi(x):
        return MN[x[:3]]
    rows = []
    p = latest_raw("federalreserve", "fomccalendars")
    if p is not None:
        t = txt(p)
        secs = sorted((m.start(), int(m.group(1))) for m in re.finditer(r"(\d{4}) FOMC Meetings", t))
        for k, (s0, y) in enumerate(secs):
            e = secs[k + 1][0] if k + 1 < len(secs) else len(t)
            seg = t[s0:e]
            for m in re.finditer(r"(" + MON + r")(?:/(" + MON + r"))? (\d{1,2})(?:-(\d{1,2}))?(\*?) Statement", seg):
                m1, m2, d1, d2, star = m.groups()
                endm = mi(m2) if m2 else mi(m1)
                endd = int(d2 or d1)
                rows.append((y, pd.Timestamp(year=y, month=endm, day=endd), "scheduled", bool(star), "fomccalendars"))
    for y in range(2000, 2021):
        p = latest_raw("federalreserve", f"fomchistorical{y}")
        if p is None:
            continue
        t = txt(p)
        for m in re.finditer(r"(" + MON + r") (\d{1,2})(?:-(?:(" + MON + r") )?(\d{1,2}))?(?: \((unscheduled|cancelled|notation vote)\))? (Meeting|Conference Call|- " + str(y) + r")", t):
            m1, d1, m2, d2, tag, kind = m.groups()
            if tag == "cancelled":
                continue
            endm = mi(m2) if m2 else mi(m1)
            endd = int(d2 or d1)
            uns = tag in ("unscheduled", "notation vote") or kind == "Conference Call"
            rows.append((y, pd.Timestamp(year=y, month=endm, day=endd), "unscheduled" if uns else "scheduled", False, f"fomchistorical{y}"))
    return rows


def build_events():
    ev = pd.DataFrame(EVENTS, columns=["date", "category", "name", "assets", "description", "source_url"])
    ev["date"] = pd.to_datetime(ev["date"]).dt.tz_localize("UTC")
    ev["verified"] = "memory"
    ev["split"] = np.where(ev["date"] >= pd.Timestamp("2024-01-01", tz="UTC"), "TEST", np.where(ev["date"] >= pd.Timestamp("2022-01-01", tz="UTC"), "VALIDATION", "TRAIN"))
    # FOMC
    f, seen = [], set()
    for y, dec, kind, sep, src in parse_fomc():
        if dec in seen:
            continue
        seen.add(dec)
        f.append(dict(date=dec.tz_localize("UTC"), category="fomc", name=f"FOMC decision ({kind}{', SEP/dot-plot' if sep else ''})", assets="ALL",
                      description="decision day = last meeting day; statement ~14:00 ET (18:00-19:00 UTC); 2027 rows are the published future calendar",
                      source_url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", verified="fetched", split=None))
    fo = pd.DataFrame(f)
    if len(fo):
        fo["split"] = np.where(fo["date"] >= pd.Timestamp("2024-01-01", tz="UTC"), "TEST", np.where(fo["date"] >= pd.Timestamp("2022-01-01", tz="UTC"), "VALIDATION", "TRAIN"))
    out = pd.concat([ev, fo], ignore_index=True).sort_values("date").reset_index(drop=True)
    out["announced_before_event"] = out["category"].isin(["fomc", "halving"])  # scheduled events are known in advance; others are surprises
    out = out.set_index("date")
    write(out, "events", "events", n_fomc=int(len(fo)), note="see sentiment_macro_events.py docstring; fomc rows parsed from federalreserve.gov (fetched); other rows from memory")
    out.reset_index().to_csv(OUT / "events" / "events.csv", index=False)
    return out


def build_manifest():
    import datetime as dt
    groups = {}
    for f in files_meta:
        groups.setdefault(f["group"], []).append(f)
    m = dict(
        category="sentiment_macro", built_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        timezone="UTC; index = observation/session LABEL (not publication time); see per-file lag_days_conservative",
        split_policy="TRAIN <=2021-12-31, VALIDATION 2022-2023, TEST >=2024-01-01: files include TEST rows (downloaded, unanalysed). No backtests run.",
        sources=[
            dict(name="alternative.me Crypto Fear & Greed", url="https://api.alternative.me/fng/?limit=0&format=json", licence="free API, attribution to alternative.me required; commercial use needs permission (their API page)", pit="NOT audited: vendor can recompute history; methodology (volatility, momentum/volume, social, dominance, trends) changed", lag="published ~00:00 UTC for that day; use +1d"),
            dict(name="FRED fredgraph.csv", url="https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>", licence="FRED public data; underlying owner terms apply (S&P, ICE BofA, CBOE, Nasdaq, Nikkei, UMich, Freddie Mac restricted for redistribution: keep local, do not republish)", pit="latest vintage = revised for CPIAUCSL, PAYEMS, M2SL, GDP, NFCI etc.; see revised flag per file", lag="per-series lag_days_conservative"),
            dict(name="ALFRED real-time snapshots", url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=<SERIES>&vintage_date=<YYYY-MM-DD>&cosd=<start>", licence="same as FRED", pit="point-in-time at monthly snapshot granularity (month-end vintage_date, 4y window, 2010-01+): values are as published then", lag="snapshot-date stamping is conservative by up to one month"),
            dict(name="Yahoo Finance chart endpoint (unofficial)", url="https://query1.finance.yahoo.com/v8/finance/chart/<SYM>?range=max&interval=1d&events=div,split", licence="Yahoo ToS: personal use; no redistribution; unofficial, can break; single low-rate pass", pit="OHLC not revised except split/dividend adjustment (adjclose)", lag="session close; +1d"),
            dict(name="BIS central bank policy rates (WS_CBPOL)", url="https://stats.bis.org/api/v1/data/WS_CBPOL/M.?format=csv", licence="BIS: free use with attribution", pit="rates are facts; monthly average", lag="~35d conservative"),
            dict(name="Norges Bank policy rate (raw, unprocessed CSV)", url="https://data.norges-bank.no/api/data/IR/B.KPRA..?format=csv", licence="NLOD 2.0 (Norwegian open licence)", pit="facts", lag="announced on decision day"),
            dict(name="datasets/gold-prices, datasets/s-and-p-500 (GitHub)", url="https://github.com/datasets", licence="check each datapackage.json (pipeline PDDL; upstream data attribution)", pit="Shiller series interpolated/revised; gold monthly average", lag="45d"),
            dict(name="Hacker News Algolia search counts", url="https://hn.algolia.com/api/v1/search_by_date", licence="public API, rate limited; content owned by posters (only counts stored)", pit="counts drift with deletions", lag="8d"),
            dict(name="Wikimedia pageviews REST", url="https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/...", licence="CC0 data; UA policy applies", pit="stable after finalisation", lag="1d"),
            dict(name="HuggingFace edaschau/bitcoin_news (Yahoo Finance news)", url="https://huggingface.co/datasets/edaschau/bitcoin_news", licence="OpenRAIL; text copyright publishers; only titles/metadata kept", pit="scraped later: survivorship of still-online articles", lag="publication time"),
            dict(name="Federal Reserve FOMC calendars", url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (+fomchistorical<YYYY>.htm)", licence="US federal government work, public domain", pit="schedule known in advance; unscheduled meetings only known when held", lag="0 (decision day)"),
        ],
        feasibility_not_collected=[
            dict(item="Google Trends", status="not collected", reason="no official public API (alpha only, key/approval); unofficial endpoints (pytrends) need cookie/token dance, violate ToS and are 429-prone; trends.google.com/trends/api/explore returned HTTP 400 unauthenticated. Also Trends is re-sampled each query (indexed 0-100 per request, sampling noise) = unfit as a point-in-time feature. Wikipedia pageviews + HN counts used as attention proxies."),
            dict(item="Reddit (API / Pushshift / PRAW)", status="unreachable", reason="www.reddit.com/.json -> HTTP 403 from egress; api.pushshift.io -> 307 (auth-gated since 2023); official API needs OAuth app (login) = out of scope. HF SocialGrep/reddit-r-bitcoin-data-for-jun-2022 (CC-BY-4.0) is one month only (loader script, no data files)."),
            dict(item="GDELT (doc API, v2 files)", status="unreachable", reason="api.gdeltproject.org tunnel closed by egress proxy (ws_closed_mid_exchange); data.gdeltproject.org lastupdate.txt reachable (200) so raw 15-min files could be fetched, but 2015+ full history is TBs: not feasible within budget"),
            dict(item="Stooq CSV (SPX, NDX, gold, DXY)", status="unreachable", reason="stooq.com tunnel closed by egress proxy"),
            dict(item="CNN Fear&Greed (stocks)", status="unreachable", reason="production.dataviz.cnn.io -> HTTP 418 (bot block)"),
            dict(item="CoinMarketCap Fear&Greed", status="unreachable", reason="api.coinmarketcap.com data-api path -> 404/HTML"),
            dict(item="Bank of England balance sheet / IADB", status="unreachable", reason="bankofengland.co.uk IADB csv endpoint -> 302 to ErrorPage"),
            dict(item="ECB SDMX balance sheet (ILM)", status="partial", reason="data-api.ecb.europa.eu key guessed wrong (404); covered instead by FRED ECBASSETSW weekly"),
            dict(item="CBOE VIX_History.csv", status="redirect", reason="cdn.cboe.com -> 307; VIX covered by FRED VIXCLS (1990+) and Yahoo ^VIX"),
            dict(item="Spot gold daily (LBMA)", status="unreachable", reason="FRED GOLDAMGBD228NLBM/GOLDPMGBD228NLBM removed (HTTP 404, licence); use Yahoo GC=F futures (2000+, roll-adjusted), GLD ETF (2004+) and monthly 1833+ series. World Bank PGOLDUSDM also 404"),
            dict(item="Kaggle datasets", status="unreachable", reason="download needs login/API key"),
            dict(item="Coingecko API", status="rate-limited", reason="HTTP 429 from shared egress IP; existing data/raw/coingecko holds earlier pulls"),
            dict(item="S&P 500 / DJIA long history on FRED", status="licence-truncated", reason="FRED returns only ~10y (from 2016-12); long history from Yahoo ^GSPC/^DJI"),
            dict(item="ICE BofA credit spreads long history", status="licence-truncated", reason="FRED returns only from 2023-12"),
            dict(item="Wikipedia REST/action API for event verification", status="rate-limited", reason="HTTP 429; event dates (non-FOMC) come from memory and are flagged verified=memory"),
        ],
        survivorship="Macro/index series: indices are rebuilt constituents-at-the-time (index-level survivorship handled by the index provider); ETF/stock series (GBTC, IBIT, MSTR, COIN...) are current survivors only; delisted funds absent. News/HN counts: only still-online items. Event table: hand-picked, hindsight-selected.",
        known_gaps=["FRED daily series are missing on US holidays (no forward-fill applied in files); fred_wide() forward-fills when asked",
                    "Yahoo ^OSEAX not available (404); Yahoo futures continuous series = Yahoo roll method",
                    "ALFRED snapshots exist for CPIAUCSL, CPILFESL, PAYEMS, UNRATE, M2SL, PCEPI, INDPRO, GDPC1 only; PCEPI 2012-12..2013-04 and GDPC1 2011-03 snapshots returned 404 (series not yet in ALFRED then)",
                    "Validation: all files UTC, monotonic, unique index. WTI_FUT contains the real negative settle of 2020-04-20; Yahoo returns >40% daily moves for VIX (real), ETHE/MSTR/ETHUSD/GBTC/MOVE/TNX/USDNOK single spikes (inspect before use; MSTR/ETHE/GBTC fund-structure moves). Raw yahoo *_d1 files (range=max) are SUPERSEDED coarse (monthly/quarterly) bars kept for audit only; processed data use *_d1full (period1=1900)",
                    "Last Yahoo bar of fetch day (2026-12-01, session still open) is dropped",
                    "Fear&Greed starts 2018-02-01 (vendor), earlier history does not exist",
                    "BIS policy rates monthly only; daily set not fetched (size/timeouts)",
                    "Central bank balance sheets: Fed, ECB, BoJ only (BoE unreachable; PBoC/SNB not attempted)"],
        files=files_meta,
        groups={g: dict(n_files=len(v), rows=sum(x["rows"] for x in v), size_bytes=sum(x["size_bytes"] for x in v)) for g, v in groups.items()},
    )
    MAN.parent.mkdir(parents=True, exist_ok=True)
    json.dump(m, open(MAN, "w"), indent=1, default=str)


if __name__ == "__main__":
    import sys
    steps = sys.argv[1:] or ["fng", "fred", "alfred", "yahoo", "bis", "github", "attention", "news", "events"]
    for s in steps:
        print("build", s, flush=True)
        {"fng": build_fng, "fred": build_fred, "alfred": build_alfred, "yahoo": build_yahoo, "bis": build_bis,
         "github": build_github, "attention": build_attention, "news": build_news, "events": build_events}[s]()
    (MAN.parent).mkdir(parents=True, exist_ok=True)
    if not sys.argv[1:]:
        build_manifest()
