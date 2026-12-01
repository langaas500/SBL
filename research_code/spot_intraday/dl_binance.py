"""Download Binance spot klines from data.binance.vision (public, CC0-like open archive) -> per-symbol parquet.
Usage: dl_binance.py INTERVAL SYMBOL[,SYMBOL...] [--raw]   (--raw keeps the monthly zips under data/raw/binance_vision)
Write-once: existing output parquet is never overwritten. Per-source-file sha256 saved in <out>.sources.json."""
import hashlib, io, json, re, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd, requests

ROOT = Path("/home/user/SBL")
OUT = ROOT / "data/spot_intraday"; RAW = ROOT / "data/raw/binance_vision"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BASE = "https://data.binance.vision/"
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trades",
        "taker_buy_base", "taker_buy_quote", "ignore"]
S = requests.Session()

def get(url, tries=5):
    for i in range(tries):
        try:
            r = S.get(url, timeout=90)
            if r.status_code == 200: return r.content
            if r.status_code in (403, 404): return None
        except requests.RequestException: pass
        time.sleep(1.5 * (i + 1))
    return None

def list_keys(prefix):
    keys, marker = [], ""
    while True:
        for i in range(5):
            try:
                t = S.get(S3, params={"prefix": prefix, "marker": marker, "max-keys": 1000}, timeout=60).text; break
            except requests.RequestException: time.sleep(2)
        keys += [k for k in re.findall(r"<Key>([^<]+)</Key>", t) if k.endswith(".zip")]
        if "<IsTruncated>true" in t: marker = keys[-1] if keys else ""
        else: break
    return keys

def parse(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        raw = pd.read_csv(z.open(z.namelist()[0]), header=None)
    if isinstance(raw.iloc[0, 0], str): raw = raw.iloc[1:].apply(pd.to_numeric)
    raw = raw.iloc[:, :11]; raw.columns = COLS[:11]
    ts = raw["open_time"].astype("int64")
    unit = "us" if ts.iloc[0] > 10**14 else "ms"   # archive switched to microseconds in 2025
    idx = pd.DatetimeIndex(pd.to_datetime(ts, unit=unit, utc=True), name="open_time")
    df = raw.drop(columns=["open_time", "close_time"]).astype("float64"); df.index = idx
    df["trades"] = df["trades"].astype("int64")
    return df

def run(interval, sym, keep_raw):
    out = OUT / f"binance_{sym}_{interval}.parquet"
    if out.exists(): return sym, "exists"
    mk = list_keys(f"data/spot/monthly/klines/{sym}/{interval}/")
    last = max(mk).split("-")[-2:] if mk else None
    dk = list_keys(f"data/spot/daily/klines/{sym}/{interval}/")
    if mk:  # only daily files after last full month
        lm = re.search(r"(\d{4}-\d{2})\.zip", max(mk)).group(1)
        dk = [k for k in dk if re.search(r"(\d{4}-\d{2})-\d{2}\.zip", k).group(1) > lm]
    keys = mk + dk
    parts, srcs = [], []
    for k in keys:
        b = get(BASE + k)
        if b is None: srcs.append({"key": k, "error": "unreachable"}); continue
        srcs.append({"key": k, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)})
        if keep_raw:
            p = RAW / k.replace("data/", "", 1)
            if not p.exists(): p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
        parts.append(parse(b))
    if not parts: return sym, "nodata"
    df = pd.concat(parts).sort_index(); df = df[~df.index.duplicated(keep="last")]
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(str(out) + ".tmp", compression="zstd", compression_level=9); Path(str(out) + ".tmp").rename(out)
    json.dump(srcs, open(str(out).replace(".parquet", ".sources.json"), "w"))
    return sym, f"{len(df)} rows"

if __name__ == "__main__":
    interval = sys.argv[1]; syms = sys.argv[2].split(","); raw = "--raw" in sys.argv
    w = int(sys.argv[sys.argv.index("--w") + 1]) if "--w" in sys.argv else 8
    with ThreadPoolExecutor(w) as ex:
        for s, r in ex.map(lambda s: run(interval, s, raw), syms): print(s, r, flush=True)
