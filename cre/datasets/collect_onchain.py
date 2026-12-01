"""Collector for category `onchain` (public, keyless, read-only). Run: python -m cre.datasets.collect_onchain [stage ...]

Stages: coinmetrics, institutions, blockchain_com, mempool, defillama_stables, defillama_tvl, defillama_activity, bitcoin_data
Raw payloads are kept gzip'd in data/raw/<source>/<name>__<YYYYMMDD>.json.gz (never overwritten; an existing raw file of the
same day is reused). Processed per-series Parquet goes to data/onchain/<source>/... (UTC timestamps, 00:00 UTC day label).
Polite: per-host minimum interval + retries with backoff. No keys, no logins.
"""
from __future__ import annotations

import gzip
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from .. import ROOT

DATA = ROOT / "data"
OUT = DATA / "onchain"
RAW = DATA / "raw"
TODAY = datetime.now(timezone.utc).strftime("%Y%m%d")
UA = {"User-Agent": "research-data-collector/1.0"}

_SESS = requests.Session()
_LOCKS: dict[str, threading.Lock] = {}
_LAST: dict[str, float] = {}
MIN_INTERVAL = {
    "community-api.coinmetrics.io": 0.8, "api.blockchain.info": 6.0, "mempool.space": 1.0, "bitcoin-data.com": 400.0,
    "api.llama.fi": 0.35, "stablecoins.llama.fi": 0.35, "yields.llama.fi": 0.5,
}


def http_get(url: str, params=None, retries: int = 5, timeout: int = 120):
    host = url.split("/")[2]
    lock = _LOCKS.setdefault(host, threading.Lock())
    for k in range(retries):
        with lock:
            wait = MIN_INTERVAL.get(host, 0.5) - (time.time() - _LAST.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            _LAST[host] = time.time()
        try:
            r = _SESS.get(url, params=params, timeout=timeout, headers=UA)
        except requests.RequestException:
            time.sleep(2 ** k)
            continue
        if r.status_code == 200:
            return r
        if r.status_code in (404, 400, 401, 402, 403):
            return r  # permanent for our purposes; caller decides
        time.sleep(min(60, 3 * 2 ** k))
    return None


def save_raw(source: str, name: str, content: bytes) -> Path:
    d = RAW / source
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{name}__{TODAY}.json.gz"
    if not f.exists():
        with gzip.open(f, "wb", compresslevel=6) as fh:
            fh.write(content)
    return f


def fetch_json(source: str, name: str, url: str, params=None):
    """GET json; raw bytes archived; returns parsed json or None."""
    r = http_get(url, params)
    if r is None or r.status_code != 200:
        print(f"FAIL {source}/{name} {None if r is None else r.status_code}", flush=True)
        return None
    try:
        j = r.json()
    except ValueError:
        print(f"BADJSON {source}/{name}", flush=True)
        return None
    save_raw(source, name, r.content)
    return j


def write(df: pd.DataFrame, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    for c in df.columns:  # huge integers (hashrates) arrive as python ints of mixed size -> float64
        if df[c].dtype == object:
            try:
                df[c] = pd.to_numeric(df[c]).astype(float)
            except (ValueError, TypeError):
                pass
    df.to_parquet(path, compression="zstd")


def day_index(ts_seconds) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime(pd.Series(ts_seconds).astype("int64"), unit="s", utc=True)).normalize()


# ---------------------------------------------------------------- CoinMetrics
CM = "https://community-api.coinmetrics.io/v4"
CM_EXCLUDE = {"volume_reported_spot_usd_1d"}


def _cm_paged(url, params, source, name):
    rows, page = [], 0
    params = dict(params, page_size=10000, paging_from="start")
    while True:
        r = http_get(url, params)
        if r is None or r.status_code != 200:
            print(f"FAIL cm {name} page {page} {None if r is None else r.status_code}", flush=True)
            return None if not rows else rows
        j = r.json()
        save_raw(source, f"{name}_p{page}", r.content)
        rows += j["data"]
        nxt = j.get("next_page_url")
        if not nxt:
            return rows
        url, params, page = nxt, None, page + 1


def stage_coinmetrics():
    cat = http_get(f"{CM}/catalog/metrics").json()["data"]
    save_raw("coinmetrics", "catalog_metrics", json.dumps(cat).encode())
    per_asset: dict[str, list[str]] = {}
    for m in cat:
        if m["metric"] in CM_EXCLUDE:
            continue
        for f in m["frequencies"]:
            if f["frequency"] == "1d":
                for a in f["assets"]:
                    per_asset.setdefault(a, []).append(m["metric"])
    # drop assets that only have the 4 generic market metrics (pure price series are covered by spot_daily_wide)
    generic = {"CapMrktEstUSD", "PriceUSD", "ReferenceRate", "ReferenceRateBTC", "ReferenceRateETH", "ReferenceRateEUR",
               "ReferenceRateUSD"}
    todo = {a: ms for a, ms in per_asset.items() if set(ms) - generic}
    print(f"coinmetrics: {len(todo)} assets with on-chain metrics (of {len(per_asset)})", flush=True)

    def one(item):
        a, ms = item
        f = OUT / "coinmetrics" / f"asset_{a}_1d.parquet"
        if f.exists():
            return a, "skip"
        rows = _cm_paged(f"{CM}/timeseries/asset-metrics",
                         dict(assets=a, metrics=",".join(ms), frequency="1d", start_time="2009-01-01"),
                         "coinmetrics", f"asset_{a}")
        if not rows:
            return a, "empty"
        d = pd.DataFrame(rows).drop(columns=["asset"])
        t = pd.to_datetime(d.pop("time"), utc=True)
        d.index = pd.DatetimeIndex(t).normalize().rename("time")
        for c in d.columns:
            if c.endswith("-status") or c.endswith("-status-time") or c.endswith("CompletionTime"):
                continue
            d[c] = pd.to_numeric(d[c], errors="coerce")
        write(d.sort_index(), f)
        return a, len(d)

    with ThreadPoolExecutor(3) as ex:
        for a, n in ex.map(one, sorted(todo.items())):
            print("cm asset", a, n, flush=True)


def stage_institutions():
    cat = http_get(f"{CM}/catalog/institution-metrics").json()["data"]
    names = sorted(m["metric"] for m in cat)
    prods = sorted({n.rsplit("_", 1)[0] if n.endswith(("_market_price", "_total_assets")) else None for n in names} - {None})
    # group metrics by product prefix: <prefix>_<field>; field set is fixed
    fields = ("coin_per_share", "market_price", "net_asset_value", "shares_outstanding", "total_assets")
    groups: dict[str, list[str]] = {}
    for n in names:
        for fld in fields:
            if n.endswith("_" + fld):
                groups.setdefault(n[: -len(fld) - 1], []).append(n)
    for p, ms in sorted(groups.items()):
        f = OUT / "coinmetrics_institutions" / f"grayscale_{p}_1d.parquet"
        if f.exists():
            continue
        rows = _cm_paged(f"{CM}/timeseries/institution-metrics",
                         dict(institutions="grayscale", metrics=",".join(ms), frequency="1d", start_time="2009-01-01"),
                         "coinmetrics", f"inst_{p}")
        if not rows:
            print("inst empty", p, flush=True)
            continue
        d = pd.DataFrame(rows).drop(columns=["institution"])
        d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("time"), utc=True)).normalize().rename("time")
        d = d.apply(pd.to_numeric, errors="coerce").sort_index()
        d.columns = [c[len(p) + 1:] for c in d.columns]
        write(d, f)
        print("inst", p, len(d), flush=True)


# ---------------------------------------------------------------- blockchain.com
BC_CHARTS = ["market-price", "market-cap", "trade-volume", "total-bitcoins", "avg-block-size", "n-transactions",
             "n-transactions-total", "n-transactions-excluding-popular", "n-transactions-excluding-chains-longer-than-100",
             "n-unique-addresses", "hash-rate", "difficulty", "miners-revenue", "transaction-fees", "transaction-fees-usd",
             "cost-per-transaction-percent", "cost-per-transaction", "estimated-transaction-volume",
             "estimated-transaction-volume-usd", "output-volume", "mempool-count", "mempool-growth", "mempool-size",
             "utxo-count", "median-confirmation-time", "avg-confirmation-time", "blocks-size", "n-orphaned-blocks",
             "transactions-per-second", "my-wallet-n-users", "bitcoin-days-destroyed"]


def stage_blockchain_com():
    for n in BC_CHARTS:
        f = OUT / "blockchain_com" / f"{n}.parquet"
        if f.exists():
            continue
        j = fetch_json("blockchain_com", n, f"https://api.blockchain.info/charts/{n}",
                       dict(timespan="all", format="json", sampled="false", cors="true"))
        if not j or not j.get("values"):
            print("bc skip", n, flush=True)
            continue
        d = pd.DataFrame(j["values"])
        s = pd.Series(d["y"].values, index=pd.DatetimeIndex(pd.to_datetime(d["x"], unit="s", utc=True)), name=n)
        s = s[~s.index.duplicated(keep="last")].sort_index()
        # native granularity may be sub-daily (per block): also store a daily aggregate
        daily = s.groupby(s.index.normalize()).last().rename(n)
        native = pd.DataFrame({n: s})
        write(native, f)  # as published (timestamps in UTC)
        write(daily.to_frame(), OUT / "blockchain_com" / "daily" / f"{n}.parquet")
        print("bc", n, len(s), s.index.min(), s.index.max(), flush=True)


# ---------------------------------------------------------------- mempool.space
def stage_mempool():
    base = "https://mempool.space/api/v1"
    jobs = {
        "hashrate_difficulty": f"{base}/mining/hashrate/all",
        "block_fees": f"{base}/mining/blocks/fees/all",
        "block_rewards": f"{base}/mining/blocks/rewards/all",
        "block_fee_rates": f"{base}/mining/blocks/fee-rates/all",
        "block_sizes_weights": f"{base}/mining/blocks/sizes-weights/all",
        "pool_hashrate": f"{base}/mining/hashrate/pools/all",
        "difficulty_adjustments": f"{base}/mining/difficulty-adjustments",
        "lightning_statistics": f"{base}/lightning/statistics/all",
    }
    for name, url in jobs.items():
        f = OUT / "mempool_space" / f"{name}.parquet"
        if f.exists():
            continue
        j = fetch_json("mempool_space", name, url)
        if j is None:
            continue
        if name == "hashrate_difficulty":
            h = pd.DataFrame(j["hashrates"]); dd = pd.DataFrame(j["difficulty"])
            h.index = day_index(h.pop("timestamp")); h = h.rename(columns={"avgHashrate": "hashrate_hs"}).astype(float)
            dd.index = pd.DatetimeIndex(pd.to_datetime(dd.pop("time"), unit="s", utc=True))
            write(h, f); write(dd, OUT / "mempool_space" / "difficulty_steps.parquet")
        elif name == "block_sizes_weights":
            a = pd.DataFrame(j["sizes"]).set_index("timestamp").add_prefix("size_")
            b = pd.DataFrame(j["weights"]).set_index("timestamp").add_prefix("weight_")
            d = a.join(b, how="outer", lsuffix="", rsuffix="_w")
            d.index = pd.DatetimeIndex(pd.to_datetime(d.index, unit="s", utc=True))
            write(d, f)
        elif name == "difficulty_adjustments":
            d = pd.DataFrame(j, columns=["timestamp", "height", "difficulty", "change_ratio"])
            d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp"), unit="s", utc=True))
            write(d.sort_index(), f)
        elif name == "lightning_statistics":
            d = pd.DataFrame(j)
            d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("added"), unit="s", utc=True))
            write(d.sort_index(), f)
        elif name == "pool_hashrate":
            d = pd.DataFrame(j)
            d["timestamp"] = pd.to_datetime(d["timestamp"], unit="s", utc=True)
            write(d.set_index("timestamp"), f)
        else:
            d = pd.DataFrame(j)
            d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("timestamp"), unit="s", utc=True))
            write(d, f)
        print("mempool", name, flush=True)
    j = fetch_json("mempool_space", "pools_all", f"{base}/mining/pools/all")


# ---------------------------------------------------------------- DefiLlama
SC = "https://stablecoins.llama.fi"
LL = "https://api.llama.fi"


def _sc_frame(j) -> pd.DataFrame:
    d = pd.DataFrame(j)
    idx = day_index(d["date"].astype("int64"))
    out = pd.DataFrame(index=idx)
    for c in ("totalCirculating", "totalCirculatingUSD", "totalMintedUSD", "totalUnreleased", "totalBridgedToUSD"):
        if c in d:
            out[c] = [ (v or {}).get("peggedUSD", float("nan")) if isinstance(v, dict) else float("nan") for v in d[c]]
    return out[~out.index.duplicated(keep="last")]


def stage_defillama_stables():
    lst = fetch_json("defillama", "stablecoins_list", f"{SC}/stablecoins", dict(includePrices="true"))
    assets = lst["peggedAssets"]
    meta = pd.DataFrame([{k: v for k, v in a.items() if not isinstance(v, (dict, list))} for a in assets])
    write(meta, OUT / "defillama" / "stablecoins" / "_list_snapshot.parquet")
    j = fetch_json("defillama", "stablecoincharts_all", f"{SC}/stablecoincharts/all")
    write(_sc_frame(j), OUT / "defillama" / "stablecoins" / "total_all.parquet")
    chains = [c["name"] for c in lst["chains"]] if lst.get("chains") and isinstance(lst["chains"][0], dict) else lst["chains"]

    def coin(a):
        f = OUT / "defillama" / "stablecoins" / f"coin_{a['id']}_{a['symbol'].replace('/', '_')}.parquet"
        if f.exists():
            return
        j = fetch_json("defillama", f"stablecoincharts_all_id{a['id']}", f"{SC}/stablecoincharts/all", dict(stablecoin=a["id"]))
        if j:
            write(_sc_frame(j), f)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(coin, assets))
    print("stable coins done", len(assets), flush=True)

    def chain_total(c):
        f = OUT / "defillama" / "stablecoins_by_chain" / f"chain_{c.replace('/', '_')}.parquet"
        if f.exists():
            return
        j = fetch_json("defillama", f"stablecoincharts_chain_{c}", f"{SC}/stablecoincharts/{requests.utils.quote(c)}")
        if j:
            write(_sc_frame(j), f)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(chain_total, chains))
    # USDT / USDC per chain for the 20 largest chains by total circulating
    top = sorted(chains, key=lambda c: -(lambda f: pd.read_parquet(f)["totalCirculatingUSD"].dropna().iloc[-1]
                                         if f.exists() and len(pd.read_parquet(f)["totalCirculatingUSD"].dropna()) else 0)(
        OUT / "defillama" / "stablecoins_by_chain" / f"chain_{c}.parquet"))[:20]
    for sid, sym in (("1", "USDT"), ("2", "USDC")):
        for c in top:
            f = OUT / "defillama" / "stablecoins_by_chain" / f"{sym}_{c}.parquet"
            if f.exists():
                continue
            j = fetch_json("defillama", f"stablecoincharts_{sym}_{c}", f"{SC}/stablecoincharts/{requests.utils.quote(c)}", dict(stablecoin=sid))
            if j:
                write(_sc_frame(j), f)
    # stablecoin prices history (depeg detection)
    j = fetch_json("defillama", "stablecoinprices", f"{SC}/stablecoinprices")
    if j:
        rows = []
        for e in j:
            ts = pd.Timestamp(int(e["date"]), unit="s", tz="UTC") if e["date"] else None
            for k, v in e["prices"].items():
                rows.append((ts, k, v))
        d = pd.DataFrame(rows, columns=["time", "coin", "price"])
        d = d[d["time"].notna()]
        write(d, OUT / "defillama" / "stablecoins" / "_prices_long.parquet")


def stage_defillama_tvl():
    j = fetch_json("defillama", "historicalChainTvl", f"{LL}/v2/historicalChainTvl")
    d = pd.DataFrame(j); d.index = day_index(d.pop("date"))
    write(d, OUT / "defillama" / "tvl" / "total_all_chains.parquet")
    ch = fetch_json("defillama", "chains_snapshot", f"{LL}/v2/chains")
    write(pd.DataFrame(ch), OUT / "defillama" / "tvl" / "_chains_snapshot.parquet")
    names = [c["name"] for c in ch]

    def chain(c):
        f = OUT / "defillama" / "tvl_by_chain" / f"{c.replace('/', '_')}.parquet"
        if f.exists():
            return
        j = fetch_json("defillama", f"chainTvl_{c}", f"{LL}/v2/historicalChainTvl/{requests.utils.quote(c)}")
        if j:
            d = pd.DataFrame(j); d.index = day_index(d.pop("date"))
            write(d, f)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(chain, names))
    print("chain tvl done", len(names), flush=True)
    prots = fetch_json("defillama", "protocols_snapshot", f"{LL}/protocols")
    meta = pd.DataFrame([{k: v for k, v in p.items() if not isinstance(v, (dict, list))} for p in prots])
    write(meta, OUT / "defillama" / "tvl" / "_protocols_snapshot.parquet")
    top = sorted([p for p in prots if p.get("tvl")], key=lambda p: -p["tvl"])[:250]

    def prot(p):
        f = OUT / "defillama" / "tvl_protocols" / f"{p['slug']}.parquet"
        if f.exists():
            return
        j = fetch_json("defillama", f"protocol_{p['slug']}", f"{LL}/protocol/{p['slug']}")
        if j and j.get("tvl"):
            d = pd.DataFrame(j["tvl"]); d.index = day_index(d.pop("date"))
            write(d.rename(columns={"totalLiquidityUSD": "tvl_usd"}), f)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(prot, top))
    print("protocol tvl done", len(top), flush=True)


def stage_defillama_activity():
    kinds = {"dexs": ("dailyVolume", None), "fees": ("dailyFees", "dailyFees"), "revenue": ("dailyRevenue", "dailyRevenue"),
             "open-interest": (None, None)}
    chains = pd.read_parquet(OUT / "defillama" / "tvl" / "_chains_snapshot.parquet").sort_values("tvl", ascending=False)["name"].tolist()[:40]
    for kind, (_, dt) in kinds.items():
        endpoint = "fees" if kind == "revenue" else kind
        params = dict(excludeTotalDataChartBreakdown="true")
        if dt:
            params["dataType"] = dt
        for c in [None] + chains:
            if kind == "open-interest" and c:
                continue
            f = OUT / "defillama" / f"activity_{kind}" / f"{c or 'ALL'}.parquet"
            if f.exists():
                continue
            url = f"{LL}/overview/{endpoint}" + (f"/{requests.utils.quote(c)}" if c else "")
            j = fetch_json("defillama", f"overview_{kind}_{c or 'ALL'}", url, params)
            if j and j.get("totalDataChart"):
                d = pd.DataFrame(j["totalDataChart"], columns=["t", "usd"])
                d.index = day_index(d.pop("t"))
                write(d, f)
        print("activity", kind, flush=True)


# ---------------------------------------------------------------- bitcoin-data.com (BGeometrics free tier; hard rate limits)
BG = ["mvrv", "sopr", "nupl", "realized-price", "mvrv-zscore", "puell-multiple", "nvts", "sth-sopr", "lth-sopr",
      "sth-realized-price", "lth-realized-price", "supply-in-profit", "reserve-risk", "hodl-waves", "active-addresses",
      "exchange-netflow-btc", "miner-reserves", "realized-cap", "sth-mvrv", "lth-mvrv"]


def stage_bitcoin_data():
    """Free tier: 10 req/hour, 15/day, history restricted (X-Data-Restricted). One call per name per run; honours remaining."""
    MIN_INTERVAL["bitcoin-data.com"] = 2.0
    for n in BG:
        f = OUT / "bitcoin_data" / f"{n}.parquet"
        if f.exists():
            continue
        r = http_get(f"https://bitcoin-data.com/v1/{n}", retries=1)
        if r is None:
            print("bg fail", n); continue
        rem_h = int(r.headers.get("X-RateLimit-Remaining-Hour", 0)); rem_d = int(r.headers.get("X-RateLimit-Remaining-Day", 0))
        if r.status_code != 200:
            print("bg", n, r.status_code, "rem", rem_h, rem_d, flush=True)
            if r.status_code == 429 or rem_h <= 0 or rem_d <= 0:
                break
            continue
        save_raw("bitcoin_data", n, r.content)
        j = r.json()
        d = pd.DataFrame(j)
        d.index = pd.DatetimeIndex(pd.to_datetime(d.pop("d"), utc=True)).normalize()
        d = d.drop(columns=["unixTs"], errors="ignore")
        write(d, f)
        print("bg", n, len(d), d.index.min(), d.index.max(), "restricted_until", r.headers.get("X-Data-Available-Until"),
              "rem", rem_h, rem_d, flush=True)
        if rem_h <= 1 or rem_d <= 1:
            break


STAGES = {"coinmetrics": stage_coinmetrics, "institutions": stage_institutions, "blockchain_com": stage_blockchain_com,
          "mempool": stage_mempool, "defillama_stables": stage_defillama_stables, "defillama_tvl": stage_defillama_tvl,
          "defillama_activity": stage_defillama_activity, "bitcoin_data": stage_bitcoin_data}

if __name__ == "__main__":
    for s in (sys.argv[1:] or list(STAGES)):
        print("== stage", s, flush=True)
        STAGES[s]()
