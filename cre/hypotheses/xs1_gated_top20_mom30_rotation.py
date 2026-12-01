"""xs1_gated_top20_mom30_rotation: BTC-MA100-gated weekly 30d-momentum rotation in the point-in-time top-20 (long-only spot).

Prereg: experiments/prereg/xs1_gated_top20_mom30_rotation.md (all rules fixed there; one parameter point, no grid).

Engine adaptation (the engine is single-asset long/flat): for each weekly phase (decision weekday) and each venue cost level a
synthetic account asset is built.  Its columns are open/high/low/close/volume (close = rotation index in USD with the weekly
rotation turnover cost embedded) plus `pos`, the engine position (1 while the week's rotation is held, else 0).  `signal` just
returns `pos`; the CAUSALITY of the whole pipeline is therefore in `build_rotation` (unit-tested with look-ahead tests).

Timing (no look-ahead): decision at the close of day t uses data <= t only (rank at t-1, volumes/prices <= t, BTC MA100 incl. t).
Trade at the NEXT daily close t+1, hold to close t+8 (7 days).  pos[d] (decided at close d, executed by the engine at the open of
d+1 == close of d) is 1 for d in t+1..t+7 when the week is held.  Embedded rotation cost is charged only when the portfolio is held
both before and after the weekly rebalance (entry/exit costs are charged by the engine).
"""
from __future__ import annotations

import functools
from pathlib import Path

import numpy as np
import pandas as pd

from . import Hypothesis

ROOT = Path(__file__).resolve().parents[2]
WIDE = ROOT / "data" / "spot_daily_wide"

PHASES = list(range(7))
SIDE_COST = {"F": 0.0090, "K": 0.0113}      # Firi all-in 0.70+0.15+0.05 ; Kraken base taker 0.80+0.05+0.03+0.25 (per side)
N_UNIVERSE, K_PICK, MOM_DAYS, MA_DAYS, MIN_ELIG = 20, 4, 30, 100, 8
VOL_MIN, MAX_LN_DEV, HOLD = 1_000_000.0, 0.15, 7

ASSET_NAMES = [f"XS{v}_P{p}" for v in "FK" for p in PHASES]

HYPOTHESIS = Hypothesis(
    id="xs1_gated_top20_mom30_rotation", family="explore",
    description="BTC>MA100 gated weekly rotation: equal-weight top-4 by 30d return among the PIT top-20 (lag-1 mcap), cash otherwise; "
                "7 weekly phases x {Firi, Kraken} embedded rotation cost; synthetic account assets (see module docstring).",
    expected_sign=+1, param_grid={"n_universe": [20], "k": [4], "mom": [30], "ma": [100], "hold": [7]},
    assets=ASSET_NAMES, interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    """Engine position of the synthetic account (decided at close t, executed at the next open == this close)."""
    return df["pos"].astype(float)


# --------------------------------------------------------------------------------------------------------------------
def build_rotation(close: pd.DataFrame, qvol: pd.DataFrame, ref: pd.DataFrame, rank_lag: pd.DataFrame, btc_close: pd.Series,
                   phase: int, side_cost: float, n_universe: int = N_UNIVERSE, k: int = K_PICK, mom: int = MOM_DAYS,
                   ma: int = MA_DAYS, min_elig: int = MIN_ELIG, vol_min: float = VOL_MIN, max_dev: float = MAX_LN_DEV,
                   hold: int = HOLD, return_diag: bool = False):
    """Return a DataFrame (open, high, low, close, volume, pos) on close.index.

    close/qvol/ref/rank_lag: dates x coins.  `ref` = CoinMetrics price (consistency check).  `rank_lag` MUST already be the rank known
    at the close of t-1 (shift applied by the caller / loader).  btc_close indexed like `close`.
    """
    idx = close.index
    n = len(idx)
    cl = close.to_numpy(float)
    ncoin = cl.shape[1]
    cl_ff = close.ffill(limit=hold).to_numpy(float)
    med_vol = qvol.rolling(30, min_periods=30).median().to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        dev = np.abs(np.log(cl / ref.reindex(idx).to_numpy(float)))
    mom_r = (close / close.shift(mom) - 1.0).to_numpy(float)
    rk = rank_lag.reindex(idx).to_numpy(float)
    ma_btc = btc_close.rolling(ma, min_periods=ma).mean()
    gate = (btc_close > ma_btc).to_numpy(bool) & ma_btc.notna().to_numpy(bool)
    elig = (rk <= n_universe) & np.isfinite(cl) & np.isfinite(mom_r) & (med_vol >= vol_min) & (dev <= max_dev)
    wd = idx.dayofweek.to_numpy()

    pos = np.zeros(n)
    index_val = np.full(n, 100.0)
    # decisions
    decisions = []   # (decision idx t, picks array, flag)
    for t in range(n - 1):
        if wd[t] != phase or t < ma:
            continue
        e = np.where(elig[t])[0]
        if len(e) >= min_elig:
            order = sorted(e, key=lambda j: (-mom_r[t, j], rk[t, j]))
            picks = np.array(order[:k], dtype=int)
        else:
            picks = np.array([], dtype=int)
        flag = bool(gate[t]) and len(picks) > 0
        decisions.append((t, picks, flag, len(e)))
    trade_at = {t + 1: (picks, flag) for (t, picks, flag, _) in decisions}
    for (t, picks, flag, _) in decisions:
        if flag:
            pos[t + 1: min(t + 1 + hold, n)] = 1.0

    # index simulation (hypothetical rotation, held whether or not gate is on)
    V = 100.0
    held = np.zeros(ncoin)            # value fraction per coin (sums to 1 when invested)
    invested = False
    prev_flag = False
    turnover_log = []
    for d in range(1, n):
        if invested:
            with np.errstate(divide="ignore", invalid="ignore"):
                r = cl_ff[d] / cl_ff[d - 1] - 1.0
            r = np.where(held > 0, np.nan_to_num(r, nan=0.0), 0.0)
            gross = float(np.sum(held * (1.0 + r)))
            V *= gross
            held = held * (1.0 + r) / gross if gross > 0 else held
        if d in trade_at:
            picks, flag = trade_at[d]
            new = np.zeros(ncoin)
            if len(picks):
                new[picks] = 1.0 / len(picks)
            if invested and len(picks):
                dw = float(np.sum(np.abs(new - held)))
            elif invested or len(picks):
                dw = float(np.sum(np.abs(new - held)))
            else:
                dw = 0.0
            if prev_flag and flag:
                V *= (1.0 - side_cost * dw)
                turnover_log.append(dw)
            held, invested, prev_flag = new, len(picks) > 0, flag
        index_val[d] = V
    close_idx = pd.Series(index_val, index=idx)
    out = pd.DataFrame({"open": close_idx.shift(1).fillna(100.0), "high": np.nan, "low": np.nan, "close": close_idx,
                        "volume": np.nan, "pos": pos}, index=idx)
    out["high"] = out[["open", "close"]].max(axis=1)
    out["low"] = out[["open", "close"]].min(axis=1)
    if return_diag:
        diag = dict(n_decisions=len(decisions), n_gate_on=int(sum(f for _, _, f, _ in decisions)),
                    mean_eligible=float(np.mean([m for *_, m in decisions])) if decisions else float("nan"),
                    n_lt_min_elig=int(sum(1 for *_, m in decisions if m < min_elig)),
                    mean_turnover_dw=float(np.mean(turnover_log)) if turnover_log else float("nan"),
                    picks=[(idx[t], picks.tolist(), flag) for (t, picks, flag, _) in decisions])
        return out, diag
    return out


# --------------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def load_panel() -> dict:
    """Panels from data/spot_daily_wide (read-only).  Coins = every asset ever in the top 20 (lag-1 rank) that has a Binance USDT file."""
    uni = pd.read_parquet(WIDE / "universe" / "pit_top150_daily.parquet")
    uni["time"] = pd.to_datetime(uni["time"], utc=True)
    rank = uni.pivot(index="time", columns="asset", values="rank_core")
    price = uni.pivot(index="time", columns="asset", values="price")
    ever = rank.columns[(rank <= N_UNIVERSE).any(axis=0)]
    btc = pd.read_parquet(WIDE / "binance" / "BTCUSDT.parquet")
    idx = pd.date_range(btc.index[0].normalize(), btc.index[-1].normalize(), freq="D", tz="UTC")
    cl, qv, missing = {}, {}, []
    for a in ever:
        f = WIDE / "binance" / f"{a.upper()}USDT.parquet"
        if not f.exists():
            missing.append(a)
            continue
        d = pd.read_parquet(f, columns=["close", "quote_volume"])
        d.index = pd.to_datetime(d.index, utc=True).normalize()
        d = d[~d.index.duplicated(keep="last")]
        cl[a], qv[a] = d["close"].reindex(idx), d["quote_volume"].reindex(idx)
    close, qvol = pd.DataFrame(cl), pd.DataFrame(qv)
    coins = list(close.columns)
    rank_lag = rank.reindex(idx)[coins].shift(1)           # rank known at the close of t-1, usable for decisions at t
    ref = price.reindex(idx)[coins]
    btc_close = btc["close"].copy(); btc_close.index = pd.to_datetime(btc_close.index, utc=True).normalize()
    return dict(close=close, qvol=qvol, ref=ref, rank_lag=rank_lag, btc_close=btc_close.reindex(idx),
                btc=btc, missing_binance=sorted(missing), coins=coins)


def parse_asset(name: str):
    v, p = name[2], int(name.split("_P")[1])
    return v, p


@functools.lru_cache(maxsize=32)
def _build_cached(name: str) -> pd.DataFrame:
    v, p = parse_asset(name)
    P = load_panel()
    return build_rotation(P["close"], P["qvol"], P["ref"], P["rank_lag"], P["btc_close"], p, SIDE_COST[v])


def loader(asset: str, interval: str = "1d") -> pd.DataFrame:
    """Runner data_loader for the synthetic account assets."""
    if interval != "1d":
        raise ValueError("daily only")
    return _build_cached(asset).copy()


def gated_btc_frame(phase: int) -> pd.DataFrame:
    """BTC OHLCV (Binance USDT) with `pos` = the same weekly MA100 gate, same next-close entry/7-day hold (decisive comparator)."""
    P = load_panel()
    b = P["btc"].copy(); b.index = pd.to_datetime(b.index, utc=True).normalize()
    btc_close = P["btc_close"]
    idx = btc_close.index
    b = b[["open", "high", "low", "close", "volume"]].reindex(idx)
    gate = (btc_close > btc_close.rolling(MA_DAYS, min_periods=MA_DAYS).mean()).to_numpy(bool)
    wd = idx.dayofweek.to_numpy(); n = len(idx)
    pos = np.zeros(n)
    for t in range(MA_DAYS, n - 1):
        if wd[t] == phase and gate[t]:
            pos[t + 1: min(t + 1 + HOLD, n)] = 1.0
    b["pos"] = pos
    return b
