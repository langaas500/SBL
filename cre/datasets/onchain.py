"""Loaders for category `onchain` (CoinMetrics community on-chain, Grayscale products, blockchain.com, mempool.space,
DefiLlama stablecoins / TVL / DEX volume / fees, bitcoin-data.com free tier).

Files: data/onchain/<source>/...parquet (raw gzip payloads in data/raw/<source>/). Manifest: data/manifest/onchain.json.
Collector: cre/datasets/collect_onchain.py.

LOOK-AHEAD / TIMING (read before use)
  * Index = UTC day LABEL (00:00 UTC) the value refers to. Flow/count metrics cover that whole day; stock metrics (supply, caps,
    MVRV, balances) are the END-of-day state. None is known at 00:00 UTC of the label day: use `available_at(df, lag_days)`
    (shifts the index to label + 1 day + lag) before joining with anything traded that day. Default lag 1 day; for revised
    sources prefer >= 2 days.
  * CoinMetrics community, DefiLlama, blockchain.com, bitcoin-data.com: CURRENT REVISED VINTAGE. No point-in-time vintages are
    reachable (DefiLlama TVL is re-computed when protocols/tokens are re-priced or added; CoinMetrics re-labels addresses/entities
    and fixes data - `<metric>-status` columns show 'flash' (preliminary) vs 'reviewed'). All results using these are exposed to
    look-ahead by revision: ASSUMPTION, unknown magnitude.
  * Price-derived series (PriceUSD, caps, MVRV, ROI, USD-denominated flows/fees) embed the same-day close.
  * TEST split (>= 2024-01-01) is downloaded but must stay unseen: pass `end=` when exploring.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from .. import ROOT

DATA_DIR = ROOT / "data" / "onchain"
MANIFEST = ROOT / "data" / "manifest" / "onchain.json"


def _ts(x):
    if x is None:
        return None
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _slice(df, start=None, end=None):
    s, e = _ts(start), _ts(end)
    if s is not None:
        df = df[df.index >= s]
    if e is not None:
        df = df[df.index <= e]
    return df


def available_at(obj, lag_days: int = 1):
    """Re-index a day-labelled frame/series to the time its value can be assumed known: label + 1 day + lag_days."""
    out = obj.copy()
    out.index = out.index + pd.Timedelta(days=1 + lag_days)
    return out


def _read(rel: str) -> pd.DataFrame:
    f = DATA_DIR / rel
    if not f.exists():
        raise FileNotFoundError(f"{f} (see data/manifest/onchain.json for what exists)")
    return pd.read_parquet(f)


def list_series(source: str) -> list[str]:
    """Names (file stems) available under data/onchain/<source>[/sub]."""
    d = DATA_DIR / source
    return sorted(p.stem for p in d.glob("*.parquet")) if d.exists() else []


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())


# ---------------------------------------------------------------- CoinMetrics community
def load_coinmetrics_asset(asset: str = "btc", metrics: Optional[Iterable[str]] = None, start=None, end=None,
                           with_status: bool = False) -> pd.DataFrame:
    """All CoinMetrics community daily metrics for one asset (lower-case id: btc, eth, usdt, ...). REVISED vintage.
    BTC/ETH include AdrActCnt, TxCnt, TxTfrCnt, FeeTotNtv, HashRate, BlkCnt, IssTotNtv/USD, SplyCur, CapMrktCurUSD, CapMVRVCur,
    ROI30d/1yr, SplyExNtv/USD + FlowIn/OutEx* (BTC/ETH only), SplyExpFut10yr, AdrBalCnt (see manifest for per-asset columns).
    Realized cap = CapMrktCurUSD / CapMVRVCur (derived). NOT available keyless: SOPR, NVT, supply distribution cohorts."""
    df = _read(f"coinmetrics/asset_{asset.lower()}_1d.parquet")
    if not with_status:
        df = df[[c for c in df.columns if not (c.endswith("-status") or c.endswith("-status-time"))]]
    if metrics is not None:
        df = df[list(metrics)]
    return _slice(df, start, end)


def list_coinmetrics_assets() -> list[str]:
    return [s[len("asset_"):-len("_1d")] for s in list_series("coinmetrics")]


def load_coinmetrics_panel(metric: str, assets: Optional[Iterable[str]] = None, start=None, end=None) -> pd.DataFrame:
    """One metric across assets (columns = asset id). Assets lacking the metric are skipped."""
    cols = {}
    for a in (assets or list_coinmetrics_assets()):
        try:
            d = load_coinmetrics_asset(a)
        except FileNotFoundError:
            continue
        if metric in d:
            cols[a] = d[metric]
    return _slice(pd.DataFrame(cols).sort_index(), start, end)


def realized_cap(asset: str = "btc", start=None, end=None) -> pd.Series:
    d = load_coinmetrics_asset(asset, ["CapMrktCurUSD", "CapMVRVCur"])
    return _slice((d["CapMrktCurUSD"] / d["CapMVRVCur"]).rename("realized_cap_usd"), start, end)


def load_grayscale(product: str = "gbtc", start=None, end=None) -> pd.DataFrame:
    """Grayscale trust/ETF product daily: coin_per_share, market_price, net_asset_value, shares_outstanding, total_assets.
    NOT a full ETF flow dataset (only Grayscale products; no IBIT/FBTC flows keyless). Premium/discount = market_price/NAV-1."""
    return _slice(_read(f"coinmetrics_institutions/grayscale_{product.lower()}_1d.parquet"), start, end)


def list_grayscale_products() -> list[str]:
    return [s[len("grayscale_"):-len("_1d")] for s in list_series("coinmetrics_institutions")]


# ---------------------------------------------------------------- blockchain.com / mempool.space
def load_blockchain_com(chart: str, daily: bool = True, start=None, end=None) -> pd.Series:
    """blockchain.com chart (BTC). daily=True: last native value per UTC day. Revised vintage. e.g. n-transactions, hash-rate."""
    rel = f"blockchain_com/{'daily/' if daily else ''}{chart}.parquet"
    return _slice(_read(rel), start, end)[chart]


def load_mempool(name: str, start=None, end=None) -> pd.DataFrame:
    """mempool.space mining stats: hashrate_difficulty, block_fees, block_rewards, block_fee_rates, block_sizes_weights,
    pool_hashrate, difficulty_adjustments, difficulty_steps, lightning_statistics. (Block-derived, small reorg-only revisions.)"""
    return _slice(_read(f"mempool_space/{name}.parquet"), start, end)


# ---------------------------------------------------------------- DefiLlama
def load_stablecoin_total(start=None, end=None) -> pd.DataFrame:
    """All stablecoins, all chains: totalCirculating / totalCirculatingUSD (USD)."""
    return _slice(_read("defillama/stablecoins/total_all.parquet"), start, end)


def load_stablecoin(symbol_or_id: str, start=None, end=None) -> pd.DataFrame:
    """One stablecoin (all chains). symbol e.g. 'USDT','USDC','DAI' or DefiLlama id. Pegged units + USD value."""
    s = str(symbol_or_id).upper()
    for f in sorted((DATA_DIR / "defillama" / "stablecoins").glob("coin_*.parquet")):
        _, cid, sym = f.stem.split("_", 2)
        if s in (cid, sym.upper()):
            return _slice(pd.read_parquet(f), start, end)
    raise FileNotFoundError(symbol_or_id)


def load_stablecoin_chain(chain: str, symbol: Optional[str] = None, start=None, end=None) -> pd.DataFrame:
    """Stablecoin supply on one chain; symbol 'USDT'/'USDC' for per-coin (top-20 chains only)."""
    name = f"{symbol.upper()}_{chain}" if symbol else f"chain_{chain}"
    return _slice(_read(f"defillama/stablecoins_by_chain/{name}.parquet"), start, end)


def load_stablecoin_prices(coin: Optional[str] = None) -> pd.DataFrame:
    """Long frame (time, coin, price) of DefiLlama stablecoin prices; coin filter optional (depeg analysis)."""
    d = _read("defillama/stablecoins/_prices_long.parquet")
    return d[d["coin"] == coin] if coin else d


def load_tvl(chain: Optional[str] = None, protocol: Optional[str] = None, start=None, end=None) -> pd.Series:
    """DeFi TVL (USD). chain=None & protocol=None -> all chains total. Revised vintage; top-250 protocols only (survivorship:
    protocol list is as of collection date, hacked/dead protocols with 0 TVL may still be listed, delisted ones are absent)."""
    if protocol:
        d = _read(f"defillama/tvl_protocols/{protocol}.parquet")["tvl_usd"]
    elif chain:
        d = _read(f"defillama/tvl_by_chain/{chain}.parquet")["tvl"]
    else:
        d = _read("defillama/tvl/total_all_chains.parquet")["tvl"]
    return _slice(d.to_frame(), start, end).iloc[:, 0]


def load_defillama_activity(kind: str = "dexs", chain: str = "ALL", start=None, end=None) -> pd.Series:
    """Daily USD: kind in dexs (volume), fees, revenue, open-interest (chain='ALL' only)."""
    return _slice(_read(f"defillama/activity_{kind}/{chain}.parquet"), start, end)["usd"]


# ---------------------------------------------------------------- bitcoin-data.com (restricted free tier)
def load_bitcoin_data(name: str, start=None, end=None) -> pd.DataFrame:
    """bitcoin-data.com (BGeometrics) free tier: mvrv, sopr, nupl, realized-price, ... History RESTRICTED to a rolling window
    (2022-12-01 .. ~1 week before collection); never covers TRAIN fully. Revised vintage (indicators recomputed)."""
    return _slice(_read(f"bitcoin_data/{name}.parquet"), start, end)
