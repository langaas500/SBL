"""Tests for cre.datasets.onchain loaders (skip if data not downloaded). Structure/quality only; no strategy returns."""
import pandas as pd
import pytest

from cre.datasets import onchain as oc

pytestmark = pytest.mark.skipif(not (oc.DATA_DIR / "coinmetrics").exists(), reason="onchain data not downloaded")
END = "2023-12-31"  # keep TEST split unseen


def _utc_daily(idx):
    assert isinstance(idx, pd.DatetimeIndex) and str(idx.tz) == "UTC"
    assert idx.is_monotonic_increasing and idx.is_unique


def test_coinmetrics_btc_eth():
    for a, first in (("btc", "2010-01-01"), ("eth", "2016-01-01")):
        d = oc.load_coinmetrics_asset(a, end=END)
        _utc_daily(d.index)
        assert d.index.max() <= pd.Timestamp(END, tz="UTC")
        for c in ("AdrActCnt", "TxCnt", "CapMVRVCur", "FlowInExUSD", "HashRate" if a == "btc" else "FeeTotNtv"):
            assert c in d.columns
        assert d["AdrActCnt"].dropna().index.min() < pd.Timestamp(first, tz="UTC") + pd.Timedelta(days=2000)
        assert (d["AdrActCnt"].dropna() >= 0).all()
    assert len(oc.list_coinmetrics_assets()) > 100


def test_realized_cap_and_available_at():
    rc = oc.realized_cap("btc", end=END).dropna()
    assert len(rc) > 2000 and (rc > 0).all()
    s = oc.load_coinmetrics_asset("btc", ["TxCnt"], end=END)["TxCnt"]
    assert (oc.available_at(s, 1).index - s.index == pd.Timedelta(days=2)).all()


def test_stablecoins_and_tvl():
    tot = oc.load_stablecoin_total(end=END)
    _utc_daily(tot.index)
    assert tot["totalCirculatingUSD"].dropna().iloc[-1] > 1e10
    usdt = oc.load_stablecoin("USDT", end=END)
    assert usdt["totalCirculatingUSD"].dropna().iloc[-1] > 1e9
    tvl = oc.load_tvl(end=END)
    _utc_daily(tvl.index)
    assert tvl.dropna().iloc[-1] > 1e9
    assert oc.load_tvl(chain="Ethereum", end=END).dropna().iloc[-1] > 1e9


def test_blockchain_com_and_mempool():
    s = oc.load_blockchain_com("n-transactions", end=END)
    _utc_daily(s.index)
    assert s.dropna().max() > 1e5
    h = oc.load_mempool("hashrate_difficulty", end=END)
    assert h["hashrate_hs"].dropna().iloc[-1] > 1e17


def test_grayscale_and_manifest():
    g = oc.load_grayscale("gbtc", end=END)
    assert {"market_price", "net_asset_value", "shares_outstanding"} <= set(g.columns)
    m = oc.load_manifest()
    assert m["category"] == "onchain" and m["files"] and "unreachable" in m
    for rel in list(m["files"])[:5]:
        assert (oc.DATA_DIR / rel).exists()
