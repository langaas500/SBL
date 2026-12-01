"""Builds data/manifest/onchain.json from the files on disk (+ static source notes). Run after collect_onchain."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import pandas as pd

from .. import ROOT

OUT = ROOT / "data" / "onchain"
RAW = ROOT / "data" / "raw"
MAN = ROOT / "data" / "manifest" / "onchain.json"

SOURCES = {
    "coinmetrics": dict(
        url_pattern="https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=<a>&metrics=<m,..>&frequency=1d&start_time=2009-01-01&paging_from=start (catalog: /v4/catalog/metrics)",
        licence="CoinMetrics Community data: free, attribution required, non-commercial (CC BY-NC 4.0 per CoinMetrics community terms); no key. Redistribution of the raw data not allowed; keep local.",
        interval="1d (UTC day label, 00:00)", point_in_time="NO - current revised vintage. Exchange-flow/supply-on-exchange metrics carry '<metric>-status' (all 'flash' = preliminary/unreviewed, so they can still be restated). Entity-clustering based metrics (AdrBalCnt, exchange flows, MVRV via realized cap) are re-clustered retroactively.",
        publication_lag="Day D data completes ~1-3h after D 24:00 UTC (see AssetCompletionTime column); assume available D+1 00:00 UTC, use >=1 day lag, >=2 days for exchange-flow metrics. Backfilled history has no genuine historical publication time.",
        survivorship="Asset list = assets CoinMetrics currently covers; delisted/dead assets mostly absent (survivor-biased cross-section). BTC/ETH unaffected.",
        not_available="Realized cap, SOPR, NVT, supply distribution, hodl waves, NUPL not in community catalog (realized cap derivable as CapMrktCurUSD/CapMVRVCur; NVT derivable from CapMrktCurUSD and a USD transfer volume only where present). Community exchange-flow metrics exist for BTC and ETH only."),
    "coinmetrics_institutions": dict(
        url_pattern="https://community-api.coinmetrics.io/v4/timeseries/institution-metrics?institutions=grayscale&metrics=<prefix>_<field>&frequency=1d",
        licence="CoinMetrics Community (see above); Grayscale product data as relayed.",
        interval="1d", point_in_time="NO - revised vintage; shares outstanding / NAV are as reported by issuer, restatements possible.",
        publication_lag="Issuer data published after US close; assume D+1 (>=1 day lag).",
        survivorship="Only currently listed Grayscale products (closed/merged trusts absent).",
        not_available="NO spot-ETF daily flows for IBIT/FBTC/etc. (Farside 403 Cloudflare, SoSoValue/Coinglass need keys). Grayscale only; flows derivable from d(shares_outstanding)*NAV (approximation, not official flow)."),
    "blockchain_com": dict(
        url_pattern="https://api.blockchain.info/charts/<chart>?timespan=all&format=json&sampled=false",
        licence="blockchain.com charts API: free public, no key; ToS: attribution, no hammering (used >=6 s between calls); research use.",
        interval="native (daily for most; per-block for mempool/utxo/total-bitcoins) + daily last-value copy under daily/",
        point_in_time="NO for derived charts (USD-valued ones use their own price series; clustering-based n-unique-addresses revised). Raw block counts effectively final after ~6 confirmations.",
        publication_lag="~hours; use >=1 day lag.", survivorship="Bitcoin only (n/a).",
        not_available="bitcoin-days-destroyed and n-transactions-excluding-chains-longer-than-100 return 404."),
    "mempool_space": dict(
        url_pattern="https://mempool.space/api/v1/mining/{hashrate/all,blocks/fees/all,blocks/rewards/all,blocks/fee-rates/all,blocks/sizes-weights/all,hashrate/pools/all,difficulty-adjustments}, /api/v1/lightning/statistics/all",
        licence="mempool.space public API: free, open source project, no key; attribution appreciated; rate limited (1 req/s used).",
        interval="mostly daily (block-averaged), difficulty adjustments every 2016 blocks, lightning daily snapshots",
        point_in_time="Mostly YES (block-derived, only reorg-level revisions); USD fields use mempool's historical price table (revised).  Lightning statistics are node-graph snapshots (graph view is as seen by their node).",
        publication_lag="~minutes after block; daily aggregates complete after UTC day end.", survivorship="n/a",
        not_available="No per-day UTXO-age distribution."),
    "defillama": dict(
        url_pattern="https://stablecoins.llama.fi/{stablecoins,stablecoincharts/<chain|all>?stablecoin=<id>,stablecoinprices}; https://api.llama.fi/{v2/historicalChainTvl[/<chain>],protocol/<slug>,protocols,v2/chains,overview/{dexs,fees,open-interest}[/<chain>]}",
        licence="DefiLlama free public API (api.llama.fi, stablecoins.llama.fi): open data, attribution requested; paid-tier endpoints (bridges, pro) unreachable and not used. No key.",
        interval="1d (UTC day label)", point_in_time="NO - values recomputed retroactively when protocols/tokens are added, re-priced or re-classified (TVL, fees, volumes); stablecoin supply charts are revised for bridged-supply double counting. Look-ahead risk: HIGH for TVL/fees/DEX volume, MEDIUM for stablecoin supply.",
        publication_lag="Hours after UTC day end, but history is silently rewritten; use >=1 day lag, ideally >=2.",
        survivorship="Protocol TVL = top-250 protocols by TVL at collection date (survivor-biased: dead/rugged protocols with zero TVL drop out, early-era leaders partially missing); chain list = chains listed today. Stablecoins list includes depegged/dead coins still tracked (470 ids).",
        not_available="Bridges (402 paid), per-pool yield history (only a current snapshot exists keylessly; not collected), ETF flows."),
    "bitcoin_data": dict(
        url_pattern="https://bitcoin-data.com/v1/<indicator>",
        licence="bitcoin-data.com (BGeometrics) free tier: 10 req/h, 15 req/day, X-Data-Restricted history; attribution; used within limits, no key.",
        interval="1d", point_in_time="NO - indicators recomputed (realized-cap based) on current entity clustering.",
        publication_lag="free tier lags ~7 days (X-Data-Available-Until = collection date - 7d); real publication lag of the paid feed unknown, assume >=1-2 days.",
        survivorship="Bitcoin only.",
        not_available="History restricted to 2022-12-01..2026-11-24 -> never covers TRAIN; only 9 of ~20 candidate indicators fetched before the daily quota (others: re-run `collect_onchain bitcoin_data` on a later day)."),
}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def describe(p):
    d = pd.read_parquet(p)
    info = dict(rows=int(len(d)), cols=list(map(str, d.columns))[:60], n_cols=int(d.shape[1]),
                bytes=p.stat().st_size, sha256=sha256(p))
    idx = d.index
    if isinstance(idx, pd.DatetimeIndex) and len(idx):
        info["first"], info["last"] = str(idx.min()), str(idx.max())
        days = idx.normalize().unique()
        if len(days) > 1:
            full = pd.date_range(days.min(), days.max(), freq="D")
            info["missing_days"] = int(len(full.difference(days)))
    elif "time" in d.columns and len(d):
        info["first"], info["last"] = str(d["time"].min()), str(d["time"].max())
    return info


def main():
    files = {}
    for p in sorted(OUT.rglob("*.parquet")):
        files[str(p.relative_to(OUT))] = describe(p)
    by_src = {}
    for rel, i in files.items():
        top = rel.split("/")[0]
        by_src.setdefault(top, []).append((rel, i))
    sources = {}
    for src, items in by_src.items():
        meta = dict(SOURCES.get(src) or SOURCES.get("defillama" if src.startswith("defillama") else src, {}))
        firsts = [i["first"] for _, i in items if "first" in i]
        lasts = [i["last"] for _, i in items if "last" in i]
        meta.update(n_files=len(items), rows=sum(i["rows"] for _, i in items), bytes=sum(i["bytes"] for _, i in items),
                    first=min(firsts) if firsts else None, last=max(lasts) if lasts else None,
                    series_with_missing_days=sorted(r for r, i in items if i.get("missing_days", 0) > 0)[:80],
                    n_series_with_missing_days=sum(1 for _, i in items if i.get("missing_days", 0) > 0))
        sources[src] = meta
    raw_bytes = sum(p.stat().st_size for d in ("blockchain_com", "coinmetrics", "mempool_space", "defillama", "bitcoin_data") for p in (RAW / d).glob("*") if p.is_file())
    man = dict(
        category="onchain", collected_utc=str(datetime.now(timezone.utc)), collector="cre/datasets/collect_onchain.py",
        loader="cre/datasets/onchain.py", data_dir="data/onchain", raw_dir="data/raw/{coinmetrics,blockchain_com,mempool_space,defillama,bitcoin_data}",
        raw_bytes=raw_bytes,
        sources=sources,
        symbols_note="CoinMetrics: all assets with on-chain metrics (see files asset_<id>_1d); BTC/ETH have the richest set incl. exchange flows",
        unreachable=[
            "Glassnode API (401 key required; no keyless public chart JSON)",
            "Farside spot-ETF flows (403 Cloudflare challenge - not scraped)",
            "Etherscan (V1 deprecated, V2 needs key); beaconcha.in (401 key); Nasdaq Data Link BCHAIN (403)",
            "DefiLlama bridges / pro endpoints (402 paid)",
            "CoinGecko API (429 immediately on keyless ping from this IP)",
            "SOPR/NVT/realized-cap/supply-cohorts for ETH & alts (not offered keyless); BTC subset only via bitcoin-data.com restricted window",
            "Blockchair history (only current-day /stats keyless; bulk dumps not fetched)",
            "ETF flows for IBIT/FBTC/etc. (no keyless legal source found); only Grayscale trusts/ETFs via CoinMetrics",
        ],
        revision_summary=dict(
            point_in_time_YES=["mempool_space block-derived series (except USD columns)", "blockchain_com raw count/size charts (approx.)"],
            revised_NO_lookahead_risk=["coinmetrics (all)", "coinmetrics_institutions", "defillama (TVL, fees, volume, stablecoin supply)", "bitcoin_data", "blockchain_com USD/cluster charts"],
            default_rule="use cre.datasets.onchain.available_at(df, lag_days>=1); treat every series here as optimistic (revised) for backtests",
        ),
        survivorship_status="Mixed: BTC/ETH single assets (n/a); CoinMetrics asset list and DefiLlama protocol/chain lists are survivor-biased (current listings only).",
        test_split_note="Files include 2024-01-01+ rows (downloaded, unseen). Use end= in loaders.",
        files=files,
    )
    MAN.parent.mkdir(parents=True, exist_ok=True)
    MAN.write_text(json.dumps(man, indent=1, default=str))
    print("manifest", len(files), "files,", sum(i["bytes"] for i in files.values()) / 1e6, "MB")


if __name__ == "__main__":
    main()
