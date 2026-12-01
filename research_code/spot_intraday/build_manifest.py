"""Builds data/manifest/spot_intraday.json from the files on disk (descriptive stats + sha256 only; no strategy analysis)."""
import hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path("/home/user/SBL"); D = ROOT / "data/spot_intraday"
sys.path.insert(0, str(ROOT))
from cre.datasets.spot_intraday import COMPLETE_BEFORE

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest()

files = []
for p in sorted(D.glob("*.parquet")):
    parts = p.stem.split("_"); venue, sym, itv = parts[0], parts[1], parts[2]; snap = len(parts) > 3
    df = pd.read_parquet(p); step = pd.Timedelta(hours=1) if itv == "1h" else pd.Timedelta(minutes=1)
    ix = df.index; d = ix.to_series().diff().dropna(); miss = (d // step - 1)[d > step]
    e = {"file": p.name, "venue": venue, "symbol": sym, "interval": itv, "snapshot": snap, "rows": int(len(df)),
         "first": str(ix[0]), "last": str(ix[-1]), "sha256": sha(p), "bytes": p.stat().st_size,
         "missing_bars": int(miss.sum()), "gap_runs": int(len(miss)), "largest_gap_bars": int(miss.max()) if len(miss) else 0,
         "columns": list(df.columns)}
    q = {}
    q["dup_or_unsorted"] = bool(ix.has_duplicates or not ix.is_monotonic_increasing)
    q["bad_ohlc_rows"] = int(((df.high < df[["open", "close"]].max(axis=1) - 1e-12) | (df.low > df[["open", "close"]].min(axis=1) + 1e-12)).sum())
    q["nonpositive_price_rows"] = int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    q["zero_volume_rows"] = int((df.volume == 0).sum())
    if "taker_buy_base" in df: q["taker_gt_volume_rows"] = int((df.taker_buy_base > df.volume * (1 + 1e-9) + 1e-12).sum())
    e["quality"] = q
    sj = p.with_suffix(".sources.json")
    if sj.exists():
        s = json.loads(sj.read_text()); e["source_zip_count"] = len(s); e["source_zip_unreachable"] = sum("error" in x for x in s)
        e["source_zips_sha256_file"] = sj.name
    files.append(e)

def agg(venue): 
    f = [x for x in files if x["venue"] == venue]
    return {"files": len(f), "rows": sum(x["rows"] for x in f)}
man = {
 "category": "spot_intraday", "built_utc": str(pd.Timestamp.now(tz="UTC")), "timestamps": "UTC, bar OPEN time (tz-aware)",
 "complete_before_utc": str(COMPLETE_BEFORE) + "  (REST venues queried ~2026-12-01 17:xx UTC; loader drops bars opening at/after this)",
 "sources": {
  "binance": {"url_pattern": "https://data.binance.vision/data/spot/{monthly|daily}/klines/{SYMBOL}/{1h|1m}/{SYMBOL}-{1h|1m}-{YYYY-MM[-DD]}.zip (+ S3 listing https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=...)",
     "licence": "Binance Data Collection (data.binance.vision) is published for public download; Binance ToS/market-data terms apply - treat as research use only, no redistribution assumed. Not verified as an open licence.",
     "columns": "open high low close volume quote_volume trades taker_buy_base taker_buy_quote (close_time and 'ignore' dropped; open_time unit ms before 2025, us from 2025: handled per file)",
     "per_file_source_sha256": "<file>.sources.json next to each parquet lists every source zip with sha256; raw zips kept for 1h core majors in data/raw/binance_vision/spot/ (1m and non-core 1h zips not retained, re-fetchable)"},
  "bitstamp": {"url_pattern": "https://www.bitstamp.net/api/v2/ohlc/{pair}/?step=3600&limit=1000&start=", "licence": "public API, Bitstamp ToS; research use", "note": "no trade count/taker data; empty hours are filled by the API with flat carried-forward price and zero volume (counted in zero_volume_rows)"},
  "coinbase": {"url_pattern": "https://api.exchange.coinbase.com/products/{pair}/candles?granularity=3600&start=&end=", "licence": "public Coinbase Exchange market data, Coinbase ToS; research use", "note": "hours without trades are omitted (appear as gaps)"},
  "bitfinex": {"url_pattern": "https://api-pub.bitfinex.com/v2/candles/trade:1h:t{pair}/hist", "licence": "public API, Bitfinex ToS; research use", "note": "hours without trades omitted"},
  "okx": {"url_pattern": "https://www.okx.com/api/v5/market/history-candles?instId=&bar=1H", "licence": "public API, OKX ToS; research use", "note": "only confirmed (closed) candles kept; extra cols vol_ccy, quote_volume"},
  "kraken": {"url_pattern": "https://api.kraken.com/0/public/OHLC?pair=&interval=60", "licence": "public API, Kraken ToS", "note": "API returns only the latest 720 bars (30 days): snapshot files dated by retrieval; deep history would need Trades endpoint or Kraken's manual OHLCVT download (not collected)"},
  "gemini": {"url_pattern": "https://api.gemini.com/v2/candles/{pair}/1hr", "licence": "public API, Gemini ToS", "note": "~1450 recent bars only: snapshot"}},
 "venue_summary": {v: agg(v) for v in sorted({x["venue"] for x in files})},
 "total_files": len(files), "total_bytes": sum(x["bytes"] for x in files),
 "survivorship_bias": "Binance: ALL USDT-quoted symbols ever listed in the archive (delisted ones such as BEAR/BULL leveraged tokens, LUNA-era coins, BNB-related etc. are included where the archive still holds them) were downloaded, which mitigates but does not eliminate survivorship bias: the archive may omit some fully purged symbols, and symbols that were re-listed under a new ticker (MATIC->POL, FTM->S) are separate series. Venue (Bitstamp/Coinbase/Bitfinex/OKX) pair lists are hand-picked large survivors (selected ex-post) -> biased upward for cross-asset conclusions. 'Core majors' list was chosen with hindsight.",
 "point_in_time_vs_revised": "Candles are point-in-time exchange prints; the archive is generated after the fact, so late-reported trades/corrections are possible but not observed. No revisions tracked. Binance 1h files in the 2017-2018 period could differ marginally from live data.",
 "publication_lag": "Binance monthly zips appear in the first days of the next month (daily zips next day); a bar is known only at open_time + interval. REST venues: real-time, last forming bar dropped.",
 "look_ahead_risk": "Bars are labelled by OPEN time. Trading on a bar's close must use next bar open. Taker-buy columns belong to the same bar (known only at bar end). USDT is not USD (no depeg adjustment). TEST period (>=2024-01-01) is included in files but must stay unseen.",
 "known_gaps": "See per-file missing_bars/largest_gap_bars. Binance spot had maintenance windows (e.g. 2018-02, 2019-05, 2020-..); gaps are not forward-filled. Non-Binance venues have thin-market gaps in early years.",
 "unreachable": ["api.binance.com REST (HTTP 451 geo-block; archive on data.binance.vision used instead)", "Bybit REST (CloudFront geo-block)", "Kraken deep hourly history: OHLC endpoint caps at 720 bars; full Trades history / OHLCVT bulk zip not collected (huge / not an API)", "Gemini: only ~1450 recent bars", "Binance 5m not stored (derivable from 1m for BTC/ETH; 1h only for others)", "Binance 1m only for BTCUSDT and ETHUSDT (size)", "Binance archive for 2026-12-01 not yet published at retrieval: Binance series end 2026-11-30 23:00 UTC"],
 "validation": {"binance_1m_vs_1h": "1m resampled to 1h reproduces 1h close/volume/trades exactly for BTCUSDT 2022-03 (max close diff 0, volume rel diff 2e-16, trades diff 0)", "cross_venue_btc_usd_2022": "hourly close vs Binance BTCUSDT: median abs diff bps bitstamp 4.2, coinbase 3.3, bitfinex 5.0, okx 0.9; 99th pct 24/24/20/4 bps (USDT-USD basis not removed)", "cross_venue_hours_2022": "binance/bitstamp/coinbase/okx 8760 of 8760, bitfinex 8756"},
 "duplicates_of_other_data": "data/binance_spot_*_1h.parquet (pre-existing, 5 cols) is a subset of binance_<SYM>_1h here; kept untouched.", "files": files}
(ROOT / "data/manifest").mkdir(exist_ok=True)
(ROOT / "data/manifest/spot_intraday.json").write_text(json.dumps(man, indent=1))
print(man["venue_summary"], man["total_files"], man["total_bytes"] / 1e6, "MB")
