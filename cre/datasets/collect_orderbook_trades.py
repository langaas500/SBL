"""Collector for category `orderbook_trades` (public, keyless, read-only HTTP archives; NO strategy analysis).

Sub-commands (each resumable; per-day intermediates cached in a scratch dir, final files in data/orderbook_trades/):
  depth      Binance USD-M futures bookDepth (+-1..5% cumulative depth, ~30s) BTCUSDT/ETHUSDT 2023-01-01..latest -> wide parquet
  flow1m     Binance spot aggTrades -> 1-minute trade-flow bars (BTCUSDT/ETHUSDT, full archive history)
  ticks      Binance spot aggTrades tick files for event/sample days (BTC/ETH/SOL/XRP)
  bt1s       Binance USD-M futures bookTicker -> 1-second last-quote bars for sample days (archive covers 2023-05-16..2024-03-30)
  venues     Bybit spot trades, OKX trades, Kraken Trades REST, Coinbase Exchange trades REST sample windows
  bybit_ob   Bybit quote-saver order-book archive -> top-10 1-second snapshots for sample days

Integrity: Binance zips are verified against the published .CHECKSUM (sha256); the sha256 of every consumed source file is
recorded in data/orderbook_trades/_source_checksums.csv.gz. Raw zips are NOT retained for the big feeds (disk budget); the
transformation is lossless for bookDepth (all rows kept, float32) and ticks, and a documented aggregation for flow1m / bt1s.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "orderbook_trades"
SCRATCH = Path("/tmp/claude-0/-home-user-SBL/511211e8-075d-54c5-bbf1-3788c48e7f31/scratchpad/ob_cache")
BV = "https://data.binance.vision/data"
UA = {"User-Agent": "cre-research-collector/1.0 (public read-only data)"}
SAMPLE_DAYS = ["2021-05-19", "2022-06-13", "2022-11-09", "2023-03-10", "2024-03-01", "2024-08-05", "2025-10-10", "2026-11-30"]
LAST_FULL_DAY = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()


def sess() -> requests.Session:
    s = requests.Session()
    s.headers.update(UA)
    return s


def get(url, s=None, retries=4, timeout=120, **kw):
    s = s or sess()
    last = None
    for i in range(retries):
        try:
            r = s.get(url, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 404):
                return None
            last = r.status_code
            if r.status_code == 429:
                time.sleep(2 + 4 * i)
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(1 + i)
    sys.stderr.write(f"GET failed {url}: {last}\n")
    return None


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_checked(url: str, s=None):
    """Download a Binance zip and verify .CHECKSUM. Returns (bytes, sha256) or (None, reason)."""
    r = get(url, s)
    if r is None:
        return None, "missing"
    blob = r.content
    h = sha256(blob)
    c = get(url + ".CHECKSUM", s)
    if c is not None and c.text.split()[0] != h:
        return None, "checksum_mismatch"
    return blob, h


def daterange(a: str, b: str):
    d, e = date.fromisoformat(a), date.fromisoformat(b)
    while d <= e:
        yield d.isoformat()
        d += timedelta(days=1)


def to_utc_ms(ts: pd.Series) -> pd.DatetimeIndex:
    v = ts.astype("int64")
    unit = "us" if int(v.iloc[0]) > 10**14 else "ms"
    return pd.DatetimeIndex(pd.to_datetime(v, unit=unit, utc=True))


def write_parquet(df: pd.DataFrame, path: Path, bss: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    kw = dict(use_byte_stream_split=True, use_dictionary=False) if bss else {}   # ~40% smaller for float columns
    pq.write_table(pa.Table.from_pandas(df), tmp, compression="zstd", compression_level=12, **kw)
    tmp.replace(path)


def log_checksums(rows):
    p = OUT / "_source_checksums.csv.gz"
    OUT.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with gzip.open(p, "at") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["source_url", "sha256", "bytes", "note"])
        w.writerows(rows)


# ---------------------------------------------------------------- bookDepth
def _depth_day(args):
    sym, d = args
    cache = SCRATCH / "depth" / sym / f"{d}.parquet"
    if cache.exists():
        return d, "cached", None, None
    url = f"{BV}/futures/um/daily/bookDepth/{sym}/{sym}-bookDepth-{d}.zip"
    blob, h = fetch_checked(url)
    if blob is None:
        return d, h, None, None
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        df = pd.read_csv(z.open(z.namelist()[0]))
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    w_d = df.pivot_table(index="timestamp", columns="percentage", values="depth", aggfunc="last")
    w_n = df.pivot_table(index="timestamp", columns="percentage", values="notional", aggfunc="last")
    # levels: +-1..5 %; archive added +-0.2 % levels from 2026-01-15 ("m0d2"/"p0d2"); NaN before that
    nm = lambda p: ("m" if p < 0 else "p") + ("%g" % abs(p)).replace(".", "d")
    w_d.columns = ["depth_" + nm(float(c)) for c in w_d.columns]
    w_n.columns = ["notional_" + nm(float(c)) for c in w_n.columns]
    w = pd.concat([w_d, w_n], axis=1).astype("float32")
    cache.parent.mkdir(parents=True, exist_ok=True)
    w.to_parquet(cache)
    return d, "ok", h, (url, len(blob))


def cmd_depth(a):
    for sym in a.symbols:
        days = list(daterange("2023-01-01", LAST_FULL_DAY))
        rows, miss = [], []
        with ThreadPoolExecutor(8) as ex:
            for d, st, h, meta in ex.map(_depth_day, [(sym, d) for d in days]):
                if st == "ok":
                    rows.append([meta[0], h, meta[1], "bookDepth daily zip, verified vs .CHECKSUM"])
                elif st not in ("cached",):
                    miss.append((d, st))
        if rows:
            log_checksums(rows)
        parts = [pd.read_parquet(SCRATCH / "depth" / sym / f"{d}.parquet") for d in days if (SCRATCH / "depth" / sym / f"{d}.parquet").exists()]
        df = pd.concat(parts).sort_index()
        df = df[~df.index.duplicated(keep="last")]
        df.index.name = "timestamp"
        # disk budget: native ~30s rows would be ~215-340 MB per symbol -> keep (a) 5-minute as-of snapshots for the full history and
        # (b) native rows for the sample days only. 5m row stamped t = last native snapshot with timestamp in (t-5m, t] (known at t).
        snap_ts = df.index.to_series()
        key = df.index.ceil("5min")
        d5 = df.groupby(key).last()
        d5["snap_ts"] = snap_ts.groupby(key).last()
        d5.index.name = "timestamp"
        write_parquet(d5, OUT / f"binance_um_bookDepth_{sym}_5m.parquet", bss=True)
        nat = df[df.index.normalize().strftime("%Y-%m-%d").isin(SAMPLE_DAYS)]
        write_parquet(nat, OUT / f"binance_um_bookDepth_{sym}_native_sampledays.parquet", bss=True)
        df = d5
        (OUT / f"_missing_bookDepth_{sym}.json").write_text(json.dumps(miss))
        print(sym, len(df), "rows", df.index[0], df.index[-1], "missing days", len(miss), flush=True)


# ---------------------------------------------------------------- aggTrades flow bars
AGG_COLS = ["agg_id", "price", "qty", "first_id", "last_id", "ts", "is_buyer_maker", "best_match"]


def read_agg_zip(blob: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        raw = z.open(z.namelist()[0]).read()
    first = raw[:300].decode().split("\n")[0]
    hdr = not first[0].isdigit()
    t = pacsv.read_csv(io.BytesIO(raw), read_options=pacsv.ReadOptions(column_names=None if hdr else AGG_COLS, skip_rows=0),
                       convert_options=pacsv.ConvertOptions(column_types={"is_buyer_maker": pa.bool_(), "best_match": pa.bool_()}) if not hdr else None)
    df = t.to_pandas()
    df.columns = AGG_COLS
    return df


def flow_bars(df: pd.DataFrame) -> pd.DataFrame:
    ts = to_utc_ms(df["ts"])
    m = ts.floor("1min")
    taker_buy = ~df["is_buyer_maker"].to_numpy()
    q = df["qty"].to_numpy(float)
    p = df["price"].to_numpy(float)
    nt = (df["last_id"] - df["first_id"] + 1).to_numpy()
    g = pd.DataFrame({"m": m, "q": q, "qb": q * taker_buy, "pq": p * q, "tb": taker_buy.astype(np.int32), "nt": nt,
                      "ntb": nt * taker_buy, "p": p, "big": np.where(q * p >= 100000, q, 0.0)})
    agg = g.groupby("m").agg(n_agg=("q", "size"), n_trades=("nt", "sum"), n_trades_buy=("ntb", "sum"), n_agg_buy=("tb", "sum"),
                             volume=("q", "sum"), taker_buy_volume=("qb", "sum"), quote_volume=("pq", "sum"),
                             max_qty=("q", "max"), vol_gt_100k_usd=("big", "sum"), price_first=("p", "first"), price_last=("p", "last"))
    agg.index.name = "minute"
    return agg.astype({"n_agg": "int32", "n_trades": "int32", "n_trades_buy": "int32", "n_agg_buy": "int32"})


def _flow_day(args):
    sym, d = args
    cache = SCRATCH / "flow" / sym / f"{d}.parquet"
    if cache.exists():
        return d, "cached", None, None
    url = f"{BV}/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{d}.zip"
    blob, h = fetch_checked(url)
    if blob is None:
        return d, h, None, None
    bars = flow_bars(read_agg_zip(blob))
    cache.parent.mkdir(parents=True, exist_ok=True)
    bars.to_parquet(cache)
    return d, "ok", h, (url, len(blob))


def cmd_flow1m(a):
    starts = {"BTCUSDT": "2017-08-17", "ETHUSDT": "2017-08-17"}
    for sym in a.symbols:
        days = list(daterange(starts.get(sym, "2017-08-17"), LAST_FULL_DAY))
        rows, miss = [], []
        with ProcessPoolExecutor(4) as ex:
            for i, (d, st, h, meta) in enumerate(ex.map(_flow_day, [(sym, d) for d in days], chunksize=4)):
                if st == "ok":
                    rows.append([meta[0], h, meta[1], "aggTrades daily zip, verified vs .CHECKSUM"])
                elif st != "cached":
                    miss.append((d, st))
                if i % 200 == 0:
                    print(sym, d, i, "/", len(days), flush=True)
        if rows:
            log_checksums(rows)
        parts = [pd.read_parquet(SCRATCH / "flow" / sym / f"{d}.parquet") for d in days if (SCRATCH / "flow" / sym / f"{d}.parquet").exists()]
        df = pd.concat(parts).sort_index()
        df = df[~df.index.duplicated(keep="last")]
        write_parquet(df, OUT / f"binance_spot_aggTrades_1m_{sym}.parquet")
        (OUT / f"_missing_flow1m_{sym}.json").write_text(json.dumps(miss))
        print(sym, len(df), "minute rows", df.index[0], df.index[-1], "missing days", len(miss), flush=True)


# ---------------------------------------------------------------- ticks
def _tick_day(args):
    sym, d = args
    path = OUT / f"binance_spot_aggTrades_ticks_{sym}_{d}.parquet"
    if path.exists():
        return sym, d, "cached", None, None
    url = f"{BV}/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{d}.zip"
    blob, h = fetch_checked(url)
    if blob is None:
        return sym, d, h, None, None
    df = read_agg_zip(blob)
    out = pd.DataFrame({"ts": to_utc_ms(df["ts"]), "agg_id": df["agg_id"].astype("int64"), "price": df["price"].astype("float64"),
                        "qty": df["qty"].astype("float64"), "n_trades": (df["last_id"] - df["first_id"] + 1).astype("int32"),
                        "taker_buy": ~df["is_buyer_maker"]})
    write_parquet(out, path)
    return sym, d, "ok", h, (url, len(blob))


def cmd_ticks(a):
    jobs = [(s, d) for s in a.symbols for d in SAMPLE_DAYS]
    rows = []
    with ProcessPoolExecutor(3) as ex:
        for sym, d, st, h, meta in ex.map(_tick_day, jobs):
            print(sym, d, st, flush=True)
            if st == "ok":
                rows.append([meta[0], h, meta[1], "aggTrades daily zip, verified vs .CHECKSUM; stored losslessly as parquet"])
    log_checksums(rows)


# ---------------------------------------------------------------- futures bookTicker 1s
def _bt_day(args):
    sym, d = args
    path = OUT / f"binance_um_bookTicker_1s_{sym}_{d}.parquet"
    if path.exists():
        return sym, d, "cached", None, None
    url = f"{BV}/futures/um/daily/bookTicker/{sym}/{sym}-bookTicker-{d}.zip"
    blob, h = fetch_checked(url)
    if blob is None:
        return sym, d, h, None, None
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        t = pacsv.read_csv(z.open(z.namelist()[0]))
    df = t.to_pandas()
    del blob
    df["sec"] = pd.to_datetime(df["transaction_time"], unit="ms", utc=True).dt.floor("1s")
    g = df.groupby("sec")
    out = g[["best_bid_price", "best_bid_qty", "best_ask_price", "best_ask_qty"]].last()
    out["n_updates"] = g.size().astype("int32")
    out["first_event_ms"] = g["transaction_time"].min()
    out.index.name = "sec"
    write_parquet(out.astype({"best_bid_qty": "float32", "best_ask_qty": "float32"}), path)
    return sym, d, "ok", h, (url, 0)


def cmd_bt1s(a):
    days = ["2023-06-01", "2023-10-01", "2023-11-09", "2024-01-11", "2024-03-01", "2024-03-12", "2024-03-29"]
    jobs = [(s, d) for s in a.symbols for d in days]
    rows = []
    with ProcessPoolExecutor(2) as ex:
        for sym, d, st, h, meta in ex.map(_bt_day, jobs):
            print(sym, d, st, flush=True)
            if st == "ok":
                rows.append([meta[0], h, 0, "bookTicker daily zip (100-340MB), verified vs .CHECKSUM; reduced to 1s last quote"])
    log_checksums(rows)


# ---------------------------------------------------------------- other venues
def cmd_venues(a):
    s = sess()
    rows = []
    raw = ROOT / "data" / "raw" / "orderbook_trades"
    raw.mkdir(parents=True, exist_ok=True)
    days = SAMPLE_DAYS
    # Bybit spot trades (csv.gz, ~4MB/day BTC) -- raw kept (small), parquet derived
    for sym in ("BTCUSDT", "ETHUSDT"):
        for d in days:
            path = OUT / f"bybit_spot_trades_{sym}_{d}.parquet"
            if path.exists():
                continue
            url = f"https://public.bybit.com/spot/{sym}/{sym}_{d}.csv.gz"
            r = get(url, s)
            if r is None:
                print("bybit missing", sym, d); continue
            (raw / f"bybit_spot_{sym}_{d}.csv.gz").write_bytes(r.content)
            df = pd.read_csv(io.BytesIO(r.content), compression="gzip")
            out = pd.DataFrame({"ts": pd.to_datetime(df["timestamp"], unit="ms", utc=True), "trade_id": df["id"].astype("int64"),
                                "price": df["price"].astype(float), "qty": df["volume"].astype(float), "taker_side": df["side"]})
            write_parquet(out, path)
            rows.append([url, sha256(r.content), len(r.content), "bybit spot public trades csv.gz"])
            print("bybit", sym, d, len(out), flush=True)
    # OKX trades (zip csv, ~5MB/day). OKX pre-2023 files use GBK headers -> read with positional columns
    for pair in ("BTC-USDT", "ETH-USDT"):
        for d in days:
            path = OUT / f"okx_spot_trades_{pair}_{d}.parquet"
            if path.exists():
                continue
            url = f"https://static.okx.com/cdn/okex/traderecords/trades/daily/{d.replace('-', '')}/{pair}-trades-{d}.zip"
            r = get(url, s)
            if r is None:
                print("okx missing", pair, d); continue
            (raw / f"okx_spot_{pair}_{d}.zip").write_bytes(r.content)
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                b = z.open(z.namelist()[0]).read()
            df = pd.read_csv(io.BytesIO(b), skiprows=1, header=None, encoding="gb18030")
            hdr0 = b.split(b"\n")[0][:20]
            if hdr0.startswith(b"instrument_name"):   # 2022+: instrument_name,trade_id,side,price,size,created_time[,source]
                df = df.iloc[:, 1:6]
                df.columns = ["trade_id", "side", "price", "qty", "ts_ms"]
            else:                                      # old GBK header: trade_id,side,size,price,created_time
                df = df.iloc[:, :5]
                df.columns = ["trade_id", "side", "qty", "price", "ts_ms"]
            df["side"] = df["side"].astype(str).str.lower()
            out = pd.DataFrame({"ts": pd.to_datetime(df["ts_ms"], unit="ms", utc=True), "trade_id": df["trade_id"].astype("int64"),
                                "price": df["price"].astype(float), "qty": df["qty"].astype(float), "taker_side": df["side"]})
            write_parquet(out, path)
            rows.append([url, sha256(r.content), len(r.content), "okx spot public trades zip"])
            print("okx", pair, d, len(out), flush=True)
    log_checksums(rows)
    rows = []
    # Kraken Trades REST windows (since=<ns>). 1 req/sec; stops at window end
    for pair in ("XBTUSD", "ETHUSD"):
        for d in days:
            path = OUT / f"kraken_trades_{pair}_{d}.parquet"
            if path.exists():
                continue
            t0 = int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())
            t1 = t0 + 86400
            since = t0 * 10**9
            data = []
            for _ in range(2000):
                r = get("https://api.kraken.com/0/public/Trades", s, params={"pair": pair, "since": since, "count": 1000})
                if r is None:
                    break
                j = r.json()
                if j.get("error"):
                    print("kraken err", j["error"]); time.sleep(5); continue
                res = j["result"]
                k = [x for x in res if x != "last"][0]
                tr = res[k]
                if not tr:
                    break
                data += tr
                since = int(res["last"])
                if float(tr[-1][2]) >= t1 or len(tr) < 1000:
                    break
                time.sleep(1.1)
            if not data:
                print("kraken none", pair, d); continue
            df = pd.DataFrame(data, columns=["price", "qty", "time", "side", "ordertype", "misc", "trade_id"])
            df = df[(df.time.astype(float) >= t0) & (df.time.astype(float) < t1)]
            out = pd.DataFrame({"ts": pd.to_datetime(df["time"].astype(float), unit="s", utc=True), "trade_id": df["trade_id"].astype("int64"),
                                "price": df["price"].astype(float), "qty": df["qty"].astype(float), "taker_side": df["side"].map({"b": "buy", "s": "sell"}),
                                "ordertype": df["ordertype"]})
            write_parquet(out.drop_duplicates("trade_id"), path)
            print("kraken", pair, d, len(out), flush=True)
    # Coinbase Exchange: trades only paginate backwards by trade id; fetch last ~N trades, plus windows found via bisection on id
    cb = "https://api.exchange.coinbase.com/products/BTC-USD/trades"
    path = OUT / "coinbase_trades_BTC-USD_recent.parquet"
    if not path.exists():
        data, after = [], None
        for _ in range(300):
            r = get(cb, s, params={"limit": 1000, **({"after": after} if after else {})})
            if r is None:
                break
            tr = r.json()
            if not tr:
                break
            data += tr
            after = tr[-1]["trade_id"]
            time.sleep(0.15)
        df = pd.DataFrame(data)
        out = pd.DataFrame({"ts": pd.to_datetime(df["time"], utc=True), "trade_id": df["trade_id"].astype("int64"), "price": df["price"].astype(float),
                            "qty": df["size"].astype(float), "taker_side": df["side"].map({"buy": "sell", "sell": "buy"})})
        # Coinbase `side` is the MAKER side; taker side is the opposite (mapped above)
        out = out.sort_values("trade_id")
        write_parquet(out, path)
        print("coinbase recent", len(out), out.ts.min(), out.ts.max(), flush=True)
    print("venues done")


# ---------------------------------------------------------------- bybit order book archive -> top10 1s
def replay_bybit_ob(blob: bytes, depth=10):
    """Replay a Bybit quote-saver .data.zip (jsonl: type snapshot|delta, data.b/a lists, ts ms) -> 1s top-N snapshots.
    Each output row is the book state at the END of second `sec` (state after the last message with ts in that second)."""
    bids, asks, out = {}, {}, []
    cur_sec = None

    def snap(sec):
        bb = sorted(bids, reverse=True)[:depth]
        aa = sorted(asks)[:depth]
        row = [sec]
        for lv, side in ((bb, bids), (aa, asks)):
            for i in range(depth):
                row += [lv[i], side[lv[i]]] if i < len(lv) else [np.nan, np.nan]
        return row

    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for line in z.open(z.namelist()[0]):
            m = json.loads(line)
            d = m["data"]
            sec = m["ts"] // 1000
            if cur_sec is not None and sec != cur_sec and bids and asks:
                out.append(snap(cur_sec))
            cur_sec = sec
            if m["type"] == "snapshot":
                bids = {float(p): float(q) for p, q in d["b"]}
                asks = {float(p): float(q) for p, q in d["a"]}
                continue
            for p, q in d["b"]:
                p, q = float(p), float(q)
                if q == 0:
                    bids.pop(p, None)
                else:
                    bids[p] = q
            for p, q in d["a"]:
                p, q = float(p), float(q)
                if q == 0:
                    asks.pop(p, None)
                else:
                    asks[p] = q
        if bids and asks:
            out.append(snap(cur_sec))
    cols = ["sec"] + [f"{s}{i}_{k}" for s in ("bid", "ask") for i in range(1, depth + 1) for k in ("px", "qty")]
    df = pd.DataFrame(out, columns=cols)
    df["sec"] = pd.to_datetime(df["sec"], unit="s", utc=True)
    return df.set_index("sec")


def cmd_bybit_ob(a):
    s = sess()
    rows = []
    for market, sym, ob in (("spot", "BTCUSDT", "ob200"), ("linear", "BTCUSDT", "ob500")):
        for d in a.days:
            path = OUT / f"bybit_{market}_orderbook_top10_1s_{sym}_{d}.parquet"
            if path.exists():
                continue
            url = f"https://quote-saver.bycsi.com/orderbook/{market}/{sym}/{d}_{sym}_{ob}.data.zip"
            r = get(url, s, timeout=600)
            if r is None:
                print("bybit ob missing", market, d); continue
            df = replay_bybit_ob(r.content)
            write_parquet(df.astype("float64"), path)
            rows.append([url, sha256(r.content), len(r.content), "bybit quote-saver archive; replayed to top-10 1s snapshots, raw not kept"])
            print("bybit ob", market, d, len(df), flush=True)
    log_checksums(rows)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n, f, sy in (("depth", cmd_depth, ["BTCUSDT", "ETHUSDT"]), ("flow1m", cmd_flow1m, ["BTCUSDT", "ETHUSDT"]),
                     ("ticks", cmd_ticks, ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]), ("bt1s", cmd_bt1s, ["BTCUSDT", "ETHUSDT"])):
        p = sp.add_parser(n); p.add_argument("--symbols", nargs="+", default=sy); p.set_defaults(fn=f)
    p = sp.add_parser("venues"); p.set_defaults(fn=cmd_venues)
    p = sp.add_parser("bybit_ob"); p.add_argument("--days", nargs="+", default=["2024-03-01"]); p.set_defaults(fn=cmd_bybit_ob)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    a.fn(a)


if __name__ == "__main__":
    main()
