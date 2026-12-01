"""Hourly OHLCV from public REST endpoints of Bitstamp, Coinbase Exchange, Bitfinex, OKX, Kraken (last 720 bars only), Gemini (recent).
Output: data/spot_intraday/<venue>_<PAIR>_1h.parquet (columns open high low close volume [trades|vwap]); write-once.
Usage: dl_venues.py VENUE PAIR[,PAIR]   Polite: sleep between calls, retries with backoff."""
import sys, time, json, hashlib
from pathlib import Path
import pandas as pd, requests
OUT = Path("/home/user/SBL/data/spot_intraday"); S = requests.Session()
H = 3600
def jget(url, params=None, tries=6, sleep=0.3):
    for i in range(tries):
        try:
            r = S.get(url, params=params, timeout=60)
            if r.status_code == 200:
                time.sleep(sleep); return r.json()
            if r.status_code in (429, 503): time.sleep(5 * (i + 1)); continue
            if r.status_code in (400, 404): return None
        except (requests.RequestException, ValueError): pass
        time.sleep(2 * (i + 1))
    return None
def save(venue, pair, df):
    df = df.sort_index(); df = df[~df.index.duplicated(keep="last")]
    out = OUT / f"{venue}_{pair}_1h.parquet"
    if out.exists(): print(venue, pair, "exists"); return
    df.to_parquet(str(out) + ".tmp", compression="zstd", compression_level=9); Path(str(out) + ".tmp").rename(out)
    print(venue, pair, len(df), df.index[0], df.index[-1], flush=True)
def idx(ts, unit): return pd.DatetimeIndex(pd.to_datetime(ts, unit=unit, utc=True), name="open_time")

def bitstamp(pair, start=1313000000):
    rows, t = [], start
    probe = list(range(start, int(time.time()), 90 * 86400))  # altcoins: early `start` returns empty, so probe forward
    while True:
        j = jget(f"https://www.bitstamp.net/api/v2/ohlc/{pair}/", {"step": H, "limit": 1000, "start": t}, sleep=0.25)
        d = (j or {}).get("data", {}).get("ohlc", []) if j else []
        if not d:
            if rows or not probe: break
            t = probe.pop(0); continue
        rows += d; nt = int(d[-1]["timestamp"]) + H
        if nt <= t or len(d) < 2: break
        t = nt
    df = pd.DataFrame(rows).astype(float); df.index = idx(df.pop("timestamp").astype("int64"), "s")
    save("bitstamp", pair.upper(), df[["open", "high", "low", "close", "volume"]])

def coinbase(pair, start="2015-07-20"):
    t0 = pd.Timestamp(start, tz="UTC"); end = pd.Timestamp.now(tz="UTC").floor("h"); step = pd.Timedelta(hours=300); rows = []
    t = t0
    while t < end:
        e = min(t + step, end)
        j = jget(f"https://api.exchange.coinbase.com/products/{pair}/candles",
                 {"granularity": H, "start": t.isoformat(), "end": e.isoformat()}, sleep=0.15)
        if j: rows += j
        t = e
    if not rows: print("coinbase", pair, "NO DATA"); return
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"]).astype(float)
    df.index = idx(df.pop("t").astype("int64"), "s"); save("coinbase", pair, df[["open", "high", "low", "close", "volume"]])

def bitfinex(pair, start=1364770800000):
    rows, t = [], start
    while True:
        j = jget(f"https://api-pub.bitfinex.com/v2/candles/trade:1h:t{pair}/hist", {"limit": 10000, "sort": 1, "start": t}, sleep=7)
        if not j: break
        rows += j; nt = j[-1][0] + H * 1000
        if len(j) < 2 or nt <= t: break
        t = nt
    df = pd.DataFrame(rows, columns=["t", "open", "close", "high", "low", "volume"]).astype(float)
    df.index = idx(df.pop("t").astype("int64"), "ms"); save("bitfinex", pair, df[["open", "high", "low", "close", "volume"]])

def okx(pair):
    rows, after = [], ""
    while True:
        p = {"instId": pair, "bar": "1H", "limit": 100}
        if after: p["after"] = after
        j = jget("https://www.okx.com/api/v5/market/history-candles", p, sleep=0.12)
        d = (j or {}).get("data", []) if j else []
        if not d: break
        rows += d; after = d[-1][0]
    df = pd.DataFrame(rows).iloc[:, :9]; df.columns = ["t", "open", "high", "low", "close", "volume", "vol_ccy", "quote_volume", "confirm"]
    df = df.astype(float); df = df[df.pop("confirm") == 1]
    df.index = idx(df.pop("t").astype("int64"), "ms"); save("okx", pair.replace("-", ""), df)

def kraken(pair):
    j = jget("https://api.kraken.com/0/public/OHLC", {"pair": pair, "interval": 60}, sleep=1.5)
    r = j["result"]; k = [x for x in r if x != "last"][0]
    df = pd.DataFrame(r[k], columns=["t", "open", "high", "low", "close", "vwap", "volume", "trades"]).astype(float)
    df = df.iloc[:-1]  # last bar is incomplete
    df.index = idx(df.pop("t").astype("int64"), "s"); df["trades"] = df["trades"].astype("int64")
    # snapshot name carries the retrieval date: raw snapshots must never be overwritten
    out = OUT / f"kraken_{pair}_1h_snap{pd.Timestamp.now(tz='UTC'):%Y%m%d}.parquet"
    if not out.exists(): df.to_parquet(out, compression="zstd"); print("kraken", pair, len(df), df.index[0], df.index[-1])

def gemini(pair):
    j = jget(f"https://api.gemini.com/v2/candles/{pair}/1hr", sleep=1)
    df = pd.DataFrame(j, columns=["t", "open", "high", "low", "close", "volume"]).astype(float)
    df.index = idx(df.pop("t").astype("int64"), "ms")
    out = OUT / f"gemini_{pair.upper()}_1h_snap{pd.Timestamp.now(tz='UTC'):%Y%m%d}.parquet"
    if not out.exists(): df.sort_index().to_parquet(out, compression="zstd"); print("gemini", pair, len(df), df.index.min(), df.index.max())

if __name__ == "__main__":
    fn = globals()[sys.argv[1]]
    for p in sys.argv[2].split(","):
        try: fn(p)
        except Exception as e: print(sys.argv[1], p, "FAILED", repr(e)[:200], flush=True)
