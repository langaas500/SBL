"""Search family `momentum_vol`: time-series momentum, volatility targeting / vol-managed exposure, drawdown throttle.

Pre-registered in experiments/prereg/search_momentum_vol.md (exact grids, definitions, rationale). Long/flat spot only, weights in
[0, 1], daily bars, 9 asset labels (8 single-asset books + EW8 = mean of the 8 books). Every config is a trial; nothing is dropped.

Timing: the decision at the close of day t uses rows <= t; the weight held over day t+1 is that decision (lag1). Rebalancing happens
on days with (days since 1970-01-01) mod rebal == 0 (a fixed calendar phase, independent of the data end => truncation-stable).
Drawdown throttle: frictionless shadow equity of the applied weights from 2017-01-01 (warm-up), ladder (th/3, 2th/3, th) ->
scales (0.5, 0.25, 0) with a 30-day kill cooldown and a peak reset on re-arm (same mechanics as cre/risk.py).
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet, grid

LOOP_START = pd.Timestamp("2017-01-01", tz="UTC")           # shadow-equity / book start (warm-up)
ASSETS: Tuple[str, ...] = ("BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "DOGE", "LINK")
BASKET = "EW8"
ASSET_LABELS: Tuple[str, ...] = ASSETS + (BASKET,)
PPY = 365.0
COOLDOWN = 30

L_A = [5, 10, 20, 30, 60, 90, 120, 180, 270, 365]
L_B = [10, 30, 90, 180, 365]
TH_ALL = [0.0, 0.10, 0.20, 0.30]


def _combo(block, sizing, L=0, skip=0, est="none", tv=0.0, p=0, cap=1.0, rebal=1, th=0.0) -> Dict[str, Any]:
    return dict(block=block, sizing=sizing, L=L, skip=skip, est=est, tv=tv, p=p, cap=cap, rebal=rebal, th=th)


def core_combos() -> List[Dict[str, Any]]:
    """The 1008 core configurations (asset-independent), in grid insertion order: block A, B, C."""
    out: List[Dict[str, Any]] = []
    for g in grid(L=L_A, skip=[0, 7, 30], rebal=[1, 7], th=TH_ALL):
        out.append(_combo("A_tsmom_binary", "binary", **g))
    for g in grid(L=L_B, skip=[0, 30], est=["std20", "std60", "ewma0.94"], tv=[0.3, 0.6], rebal=[7, 30], th=TH_ALL):
        out.append(_combo("B_tsmom_vt", "vt", cap=1.0, **g))
    for g in grid(est=["std20", "std60", "ewma0.94", "ewma0.97"], tv=[0.3, 0.5, 0.8], p=[1, 2], rebal=[1, 7, 30],
                  cap=[0.5, 1.0], th=[0.0, 0.20]):
        out.append(_combo("C_vol_managed", "vm", **g))
    return out


def all_params() -> List[Dict[str, Any]]:
    """9072 param dicts: core combo outer, asset label inner."""
    return [dict(c, asset=a) for c in core_combos() for a in ASSET_LABELS]


# ---------------------------------------------------------------------------------------------------------------------
# signal building blocks (all causal: row t uses rows <= t)
# ---------------------------------------------------------------------------------------------------------------------
def vol_estimate(r: pd.Series, est: str) -> pd.Series:
    """Annualised volatility estimate known at the close of day t (rows <= t). `std{k}` or `ewma{lam}` (not demeaned)."""
    if est.startswith("std"):
        k = int(est[3:])
        return r.rolling(k, min_periods=k).std() * np.sqrt(PPY)
    if est.startswith("ewma"):
        lam = float(est[4:])
        return np.sqrt((r ** 2).ewm(alpha=1.0 - lam, min_periods=20, adjust=False).mean()) * np.sqrt(PPY)
    raise ValueError(est)


def mom_signal(close: pd.Series, L: int, skip: int) -> pd.Series:
    """1 if close[t-skip]/close[t-skip-L]-1 > 0 else 0 (NaN history -> 0). Known at the close of day t."""
    x = close.shift(skip) / close.shift(skip + L) - 1.0
    return (x > 0).astype(float)


def _size(sig, tv: float, p: int, cap: float) -> np.ndarray:
    sig = np.asarray(sig, dtype=float)
    ok = np.isfinite(sig) & (sig > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.where(ok, (tv / np.where(ok, sig, 1.0)) ** p, 0.0)
    return np.minimum(v, cap)


def rebal_index(idx: pd.DatetimeIndex, k: int) -> np.ndarray:
    """j[t] = position of the last day u <= t with dayord[u] % k == 0 (-1 if none yet). Absolute-calendar phase."""
    dayord = (idx.asi8 // 86_400_000_000_000).astype(np.int64)
    pos = np.arange(len(idx))
    j = np.where(dayord % k == 0, pos, -1)
    return np.maximum.accumulate(j)


def throttle_apply(W0: np.ndarray, r: np.ndarray, th: np.ndarray) -> np.ndarray:
    """W0 (T,M) pre-throttle held weights, r (T,) same-day returns, th (M,) kill levels (>0). Returns applied weights (T,M).
    scale[t] depends on the shadow equity through t-1 only."""
    T, M = W0.shape
    out = np.zeros_like(W0)
    eq = np.ones(M); peak = np.ones(M)
    killed = np.zeros(M, dtype=bool); kill_at = np.zeros(M, dtype=np.int64)
    t1, t2 = th / 3.0, 2.0 * th / 3.0
    for t in range(T):
        d = 1.0 - eq / peak
        s = np.ones(M)
        s = np.where(d >= t1, 0.5, s); s = np.where(d >= t2, 0.25, s); s = np.where(d >= th, 0.0, s)
        new = (s == 0.0) & ~killed
        killed |= new
        kill_at = np.where(new, t, kill_at)
        rearm = killed & (t - kill_at >= COOLDOWN)
        killed = killed & ~rearm
        peak = np.where(rearm, eq, peak)
        s = np.where(rearm, 1.0, s)
        s = np.where(killed, 0.0, s)
        w = W0[t] * s
        out[t] = w
        eq = eq * (1.0 + w * r[t])
        peak = np.maximum(peak, eq)
    return out


def book_weights(close: pd.Series, loop_idx: pd.DatetimeIndex, combos: Sequence[Dict[str, Any]]) -> np.ndarray:
    """Held weights (len(loop_idx), len(combos)) of one single-asset book for each core combo. `close` is the full daily
    history of the asset (NaN where unavailable); `loop_idx` starts at LOOP_START."""
    close = close.astype(float)
    r_full = close.pct_change(fill_method=None)
    r = r_full.reindex(loop_idx).fillna(0.0).to_numpy()
    mom_c: Dict[Tuple[int, int], np.ndarray] = {}
    vol_c: Dict[str, np.ndarray] = {}
    rj_c: Dict[int, np.ndarray] = {}
    T, M = len(loop_idx), len(combos)
    D = np.zeros((T, M))
    for i, c in enumerate(combos):
        if c["sizing"] in ("binary", "vt"):
            key = (c["L"], c["skip"])
            if key not in mom_c:
                mom_c[key] = mom_signal(close, *key).reindex(loop_idx).fillna(0.0).to_numpy()
            m = mom_c[key]
        if c["sizing"] == "binary":
            d = m
        else:
            if c["est"] not in vol_c:
                vol_c[c["est"]] = vol_estimate(r_full, c["est"]).reindex(loop_idx).to_numpy()
            sz = _size(vol_c[c["est"]], c["tv"], 1 if c["sizing"] == "vt" else c["p"], c["cap"])
            d = m * sz if c["sizing"] == "vt" else sz
        k = int(c["rebal"])
        if k not in rj_c:
            rj_c[k] = rebal_index(loop_idx, k)
        j = rj_c[k]
        dk = np.where(j >= 0, d[np.maximum(j, 0)], 0.0)
        D[:, i] = dk
    W0 = np.vstack([np.zeros((1, M)), D[:-1]])                  # lag1: held over t = decision at t-1
    th = np.array([c["th"] for c in combos], dtype=float)
    on = th > 0
    if on.any():
        W0[:, on] = throttle_apply(W0[:, on], r, th[on])
    return W0


def _loop_index(data: SearchData) -> pd.DatetimeIndex:
    end = data.close.index.max().normalize()
    return pd.date_range(LOOP_START, end, freq="1D", tz="UTC")


def _full_close(data: SearchData, a: str) -> pd.Series:
    s = data.ohlcv[a]["close"].astype(float)
    s.index = s.index.normalize()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s.reindex(pd.date_range(s.index.min(), max(s.index.max(), _loop_index(data)[-1]), freq="1D", tz="UTC"))


class MomentumVolFamily(Family):
    name = "momentum_vol"
    seed = 20231231
    description = "TSMOM (5..365d, skip), vol-targeted sizing, vol-managed exposure, drawdown throttle; 8 assets + EW8 basket."

    def _books(self, data: SearchData, combos) -> Tuple[pd.DatetimeIndex, Dict[str, np.ndarray], Dict[str, np.ndarray]]:
        loop = _loop_index(data)
        W: Dict[str, np.ndarray] = {}; R: Dict[str, np.ndarray] = {}
        for a in ASSETS:
            if a in data.ohlcv:
                cl = _full_close(data, a)
                W[a] = book_weights(cl, loop, combos)
                R[a] = cl.pct_change(fill_method=None).reindex(loop).fillna(0.0).to_numpy()
            else:                                                # a missing asset stays flat (never dropped)
                W[a] = np.zeros((len(loop), len(combos))); R[a] = np.zeros(len(loop))
        return loop, W, R

    def generate(self, data: SearchData) -> TrialSet:
        combos = core_combos()
        params = all_params()
        loop, W, R = self._books(data, combos)
        keep = (loop >= base.ANALYSIS_START)
        idx = loop[keep]
        Tn, M, A = len(idx), len(combos), len(ASSET_LABELS)
        G = np.zeros((Tn, M * A)); TO = np.zeros((Tn, M * A)); EX = np.zeros((Tn, M * A))
        g_sum = np.zeros((Tn, M)); t_sum = np.zeros((Tn, M)); e_sum = np.zeros((Tn, M))
        for j, a in enumerate(ASSETS):
            w = W[a][keep]                                       # crop BEFORE turnover: entry from cash on 2018-01-01
            g = w * R[a][keep][:, None]
            to = base.turnover_from_weights(w)
            G[:, j::A], TO[:, j::A], EX[:, j::A] = g, to, w
            g_sum += g; t_sum += to; e_sum += w
        G[:, A - 1::A], TO[:, A - 1::A], EX[:, A - 1::A] = g_sum / len(ASSETS), t_sum / len(ASSETS), e_sum / len(ASSETS)
        return TrialSet.from_gross(self.name, G, TO, EX, params, idx, seed=self.seed)

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        params = all_params()
        p = params[i]
        core = {k: v for k, v in p.items() if k != "asset"}
        loop = _loop_index(data)
        cols = [a for a in data.close.columns]
        out = pd.DataFrame(0.0, index=loop, columns=cols)
        use = ASSETS if p["asset"] == BASKET else (p["asset"],)
        for a in use:
            if a in data.ohlcv:
                w = book_weights(_full_close(data, a), loop, [core])[:, 0]
                out[a] = w / len(ASSETS) if p["asset"] == BASKET else w
        return out


FAMILY = MomentumVolFamily()
