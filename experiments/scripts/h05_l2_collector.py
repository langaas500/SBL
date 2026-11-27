"""Forward L2 order-book collector (DESIGN + SMOKE-TEST SCRIPT). Public, keyless, read-only market data only.

Why: historical spot L2/L1 book data is not obtainable (see experiments/results/h05_orderbook_imbalance.md). The only way to get
a true book-imbalance series for the spot market is to record it going forward. This script records, per second, from the
partial-depth stream of the public market-data host:
    ts_ms, best_bid, best_ask, bid_qty_top1, ask_qty_top1, I1, I5, I20
with I_L = (sum bid qty top L - sum ask qty top L) / (sum bid qty top L + sum ask qty top L)  (size-weighted imbalance, in [-1,1]).
Modes: `ws` (wss://data-stream.binance.vision/ws/<sym>@depth20@100ms, needs `pip install websockets`) or `rest`
(poll GET https://data-api.binance.vision/api/v3/depth?limit=20 once per second; works without extra packages).
Hard safety cap: --seconds <= 600 (it is a smoke test; a real collector would run for months as a service, with rotation to
daily parquet files, reconnect/backoff, gap flags and a clock-skew check; none of that is exercised here).
No API key, no order endpoints, no account endpoints. Output: a CSV under data/l2_forward/ (git-ignored via data/).
Example: PYTHONPATH=. python3 experiments/scripts/h05_l2_collector.py --symbol BTCUSDT --seconds 20 --mode rest
Look-ahead rule for later use: an imbalance row stamped t may only inform positions from t+latency onwards.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
REST = "https://data-api.binance.vision/api/v3/depth"
WS = "wss://data-stream.binance.vision/ws/{sym}@depth20@100ms"
COLS = ["ts_ms", "best_bid", "best_ask", "bid_qty1", "ask_qty1", "I1", "I5", "I20"]


def features(bids, asks, ts_ms):
    b = [(float(p), float(q)) for p, q in bids]; a = [(float(p), float(q)) for p, q in asks]

    def imb(L):
        sb = sum(q for _, q in b[:L]); sa = sum(q for _, q in a[:L])
        return (sb - sa) / (sb + sa) if sb + sa > 0 else 0.0
    return [ts_ms, b[0][0], a[0][0], b[0][1], a[0][1], imb(1), imb(5), imb(20)]


def run_rest(sym, seconds, rows):
    end = time.time() + seconds; s = requests.Session()
    while time.time() < end:
        t0 = time.time()
        r = s.get(REST, params={"symbol": sym, "limit": 20}, timeout=10); r.raise_for_status()
        j = r.json(); rows.append(features(j["bids"], j["asks"], int(t0 * 1000)))
        time.sleep(max(0.0, 1.0 - (time.time() - t0)))


async def _ws(sym, seconds, rows):
    import websockets
    end = time.time() + seconds; last = 0
    async with websockets.connect(WS.format(sym=sym.lower()), open_timeout=15) as w:
        while time.time() < end:
            j = json.loads(await asyncio.wait_for(w.recv(), timeout=10))
            now = int(time.time() * 1000)
            if now - last >= 1000:           # downsample to ~1 Hz
                rows.append(features(j["bids"], j["asks"], now)); last = now


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT"); ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--mode", choices=["ws", "rest"], default="rest")
    a = ap.parse_args()
    if not 1 <= a.seconds <= 600:
        raise SystemExit("--seconds must be in 1..600 (smoke test only)")
    rows: list = []
    if a.mode == "rest":
        run_rest(a.symbol, a.seconds, rows)
    else:
        asyncio.run(_ws(a.symbol, a.seconds, rows))
    out = ROOT / "data" / "l2_forward"; out.mkdir(parents=True, exist_ok=True)
    f = out / f"{a.symbol}_{a.mode}_{int(time.time())}.csv"
    f.write_text(",".join(COLS) + "\n" + "\n".join(",".join(f"{x:.8g}" if isinstance(x, float) else str(x) for x in r) for r in rows) + "\n")
    print(f"wrote {len(rows)} rows to {f}")
    if rows:
        print("last row:", dict(zip(COLS, rows[-1])))


if __name__ == "__main__":
    main()
