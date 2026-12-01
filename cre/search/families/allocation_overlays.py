"""Family `allocation_overlays`: passive/allocation alternatives on BTC and ETH plus a NULL block of random-entry strategies.

Groups (planned N = 2003, grids fixed in experiments/prereg/search_allocation_overlays.md):
  mix  (380)  constant BTC/ETH mixes with a constant cash fraction and rebalancing rules (never/daily/weekly/monthly/quarterly/bands)
  dca  (165)  staged entry (weekly/monthly buys over M months, or lump sum) from a start date, then hold
  sma  (180)  SMA(n) overlays with a risk fraction below the SMA (0 = park in cash), event or monthly rebalancing
  dd   ( 54)  drawdown overlays (cut exposure when the asset is thr below its L-day high, re-enter after half is recovered)
  vol  ( 72)  volatility-targeting overlays traded on a daily/weekly/monthly schedule
  null (1152) random two-state (in/out) chains independent of prices, matched in expected exposure and cycle length

ACCOUNTING (declared in the prereg, section 3): value-based portfolio, trades only on rule triggers, drift is free, every actual trade pays
the Firi cost via turnover = sum |trade| / V (V = portfolio value at close t-1). weights[t] is held over day t and decided with rows <= t-1.
Net = gross - turnover * 0.0090 (TrialSet). Nothing is ranked or selected here.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet, search_calendar

FAMILY_NAME = "allocation_overlays"
ASSETS = ["BTC", "ETH"]
LEG = {"BTC": (1.0, 0.0), "ETH": (0.0, 1.0), "MIX": (0.5, 0.5)}
MAX_T = 6000
PPY = 365.0

S_BTC = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0]
EXPOS = [1.0, 0.75, 0.5, 0.25]
MIX_REBAL = ["none", "daily", "weekly", "monthly", "quarterly", "band10", "band20", "band30", "band50"]
DCA_STARTS = ["2018-01-01", "2019-01-01", "2020-01-01", "2021-01-01", "2022-01-01"]
DCA_S = [1.0, 0.5, 0.0]
DCA_M = [3, 6, 12, 24, 36]
SMA_N = [10, 20, 30, 50, 75, 100, 150, 200, 250, 300]
RFS = [0.0, 0.25, 0.5]
SMA_REBAL = ["event", "monthly"]
LABELS = ["BTC", "ETH", "MIX"]
DD_L = [90, 180, 365]
DD_THR = [0.2, 0.3, 0.4]
DD_RF = [0.0, 0.5]
VOL_L = [30, 90]
VOL_TARGET = [0.2, 0.4, 0.6, 0.8]
VOL_REBAL = ["daily", "weekly", "monthly"]
NULL_E = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
NULL_C = [10, 20, 50, 100, 200, 400]
NULL_REPS = 8
PLANNED = dict(mix=380, dca=165, sma=180, dd=54, vol=72, null=1152)
PLANNED_N = sum(PLANNED.values())  # 2003

_KEYS = ("group", "asset", "s_btc", "expo", "rebal", "dca_start", "dca_freq", "dca_months", "sma_n", "risk_frac", "dd_window",
         "dd_thr", "vol_window", "vol_target", "null_e", "null_cycle", "rep")


def _p(**kw) -> Dict[str, Any]:
    d = {k: None for k in _KEYS}
    d.update(kw)
    return d


# ---------------------------------------------------------------------------------------------------------------------
# catalog (fixed order, data independent)
# ---------------------------------------------------------------------------------------------------------------------
def catalog() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for s in S_BTC:
        for e in EXPOS:
            for rb in MIX_REBAL:
                if e == 1.0 and s in (0.0, 1.0) and rb != "none":
                    continue
                out.append(_p(group="mix", s_btc=s, expo=e, rebal=rb))
    schedules = [("lump", 0)] + [(f, m) for f in ("weekly", "monthly") for m in DCA_M]
    for st in DCA_STARTS:
        for s in DCA_S:
            for fq, m in schedules:
                out.append(_p(group="dca", s_btc=s, dca_start=st, dca_freq=fq, dca_months=m))
    for a in LABELS:
        for n in SMA_N:
            for rf in RFS:
                for rb in SMA_REBAL:
                    out.append(_p(group="sma", asset=a, sma_n=n, risk_frac=rf, rebal=rb))
    for a in LABELS:
        for L in DD_L:
            for thr in DD_THR:
                for rf in DD_RF:
                    out.append(_p(group="dd", asset=a, dd_window=L, dd_thr=thr, risk_frac=rf))
    for a in LABELS:
        for L in VOL_L:
            for tv in VOL_TARGET:
                for rb in VOL_REBAL:
                    out.append(_p(group="vol", asset=a, vol_window=L, vol_target=tv, rebal=rb))
    for a in LABELS:
        for e in NULL_E:
            for c in NULL_C:
                for rep in range(NULL_REPS):
                    out.append(_p(group="null", asset=a, null_e=e, null_cycle=c, rep=rep))
    return out


def group_counts(cat: Optional[List[Dict]] = None) -> Dict[str, int]:
    cat = cat or catalog()
    c: Dict[str, int] = {}
    for p in cat:
        c[p["group"]] = c.get(p["group"], 0) + 1
    return c


# ---------------------------------------------------------------------------------------------------------------------
# signals (all lagged by one day: value at row t uses rows <= t-1)
# ---------------------------------------------------------------------------------------------------------------------
def period_flag(dates: pd.DatetimeIndex, kind: str) -> np.ndarray:
    if kind == "daily":
        return np.ones(len(dates), dtype=bool)
    if kind == "weekly":
        return np.asarray(dates.dayofweek == 0)
    if kind == "monthly":
        return np.asarray(dates.day == 1)
    if kind == "quarterly":
        return np.asarray((dates.day == 1) & np.isin(dates.month, (1, 4, 7, 10)))
    raise ValueError(kind)


def sma_above(c: pd.Series, n: int) -> pd.Series:
    """1.0 if close > SMA_n else 0.0, NaN where the SMA is undefined (value at t uses rows <= t)."""
    m = c.rolling(n, min_periods=n).mean()
    out = (c > m).astype(float)
    out[m.isna()] = np.nan
    return out


def dd_state(c: pd.Series, L: int, thr: float) -> pd.Series:
    """Drawdown regime state (1 = ON, 0 = OFF), NaN until the rolling max is defined. Starts ON."""
    rm = c.rolling(L, min_periods=L).max()
    dd = (c / rm - 1.0).to_numpy()
    st = np.full(len(c), np.nan)
    s = 1.0
    for i, v in enumerate(dd):
        if np.isnan(v):
            continue
        if s == 1.0 and v < -thr:
            s = 0.0
        elif s == 0.0 and v > -thr / 2.0:
            s = 1.0
        st[i] = s
    return pd.Series(st, index=c.index)


def trailing_vol(c: pd.Series, L: int) -> pd.Series:
    r = c.pct_change(fill_method=None)
    return r.rolling(L, min_periods=L).std() * np.sqrt(PPY)


def null_states(rng: np.random.Generator, e: float, C: float, T: int) -> np.ndarray:
    """Seeded two-state chain, a function of the random stream only (prefix independent of T)."""
    if T > MAX_T:
        raise ValueError("engine horizon exceeds MAX_T")
    u = rng.random(MAX_T)
    p_out = 1.0 / (e * C)
    p_in = 1.0 / ((1.0 - e) * C)
    s = np.empty(T)
    s[0] = 1.0 if u[0] < e else 0.0
    for t in range(1, T):
        if s[t - 1] == 1.0:
            s[t] = 0.0 if u[t] < p_out else 1.0
        else:
            s[t] = 1.0 if u[t] < p_in else 0.0
    return s


class _Ctx:
    """Signal cache over the engine calendar `dates` for one SearchData."""

    def __init__(self, data: SearchData, dates: pd.DatetimeIndex, fam: Family):
        self.dates, self.fam = dates, fam
        cl = data.close.reindex(columns=ASSETS)
        self.px = {a: cl[a].dropna() for a in ASSETS}
        rr = cl.pct_change(fill_method=None).reindex(dates)
        self.R = np.nan_to_num(rr.to_numpy(dtype=float), nan=0.0)
        self._c: Dict[Tuple, np.ndarray] = {}

    def _lag(self, s: pd.Series) -> np.ndarray:
        return s.shift(1).reindex(self.dates).to_numpy(dtype=float)

    def sma(self, a: str, n: int) -> np.ndarray:
        k = ("sma", a, n)
        if k not in self._c:
            self._c[k] = self._lag(sma_above(self.px[a], n)) if len(self.px[a]) else np.full(len(self.dates), np.nan)
        return self._c[k]

    def dd(self, a: str, L: int, thr: float) -> np.ndarray:
        k = ("dd", a, L, thr)
        if k not in self._c:
            self._c[k] = self._lag(dd_state(self.px[a], L, thr)) if len(self.px[a]) else np.full(len(self.dates), np.nan)
        return self._c[k]

    def vol(self, a: str, L: int) -> np.ndarray:
        k = ("vol", a, L)
        if k not in self._c:
            self._c[k] = self._lag(trailing_vol(self.px[a], L)) if len(self.px[a]) else np.full(len(self.dates), np.nan)
        return self._c[k]


def _legs(label: str) -> np.ndarray:
    return np.asarray(LEG[label], dtype=float)


def build_one(ctx: _Ctx, cfg: Dict[str, Any], T: int) -> Dict[str, Any]:
    """Engine inputs for ONE configuration: tau (T,A), event flag, periodic flag (T,), band, buys (T,) or None, mix (A,)."""
    dates = ctx.dates
    A = len(ASSETS)
    g = cfg["group"]
    tau = np.zeros((T, A))
    event, per, band, buys, mix = False, np.zeros(T, dtype=bool), 0.0, None, np.zeros(A)
    if g == "mix":
        tau[:] = cfg["expo"] * np.array([cfg["s_btc"], 1.0 - cfg["s_btc"]])
        rb = cfg["rebal"]
        if rb in ("daily", "weekly", "monthly", "quarterly"):
            per = period_flag(dates, rb)
        elif rb.startswith("band"):
            band = int(rb[4:]) / 100.0
    elif g == "dca":
        s = cfg["s_btc"]
        mix = np.array([s, 1.0 - s])
        buys = np.zeros(T)
        st = pd.Timestamp(cfg["dca_start"], tz="UTC")
        if cfg["dca_freq"] == "lump":
            bd = [st]
        elif cfg["dca_freq"] == "monthly":
            bd = [st + pd.DateOffset(months=k) for k in range(int(cfg["dca_months"]))]
        else:
            nb = int(round(52 * int(cfg["dca_months"]) / 12.0))
            bd = [st + pd.Timedelta(days=7 * k) for k in range(nb)]
        pos = dates.get_indexer(pd.DatetimeIndex(bd))
        for p in pos:
            if p >= 0:
                buys[p] += 1.0 / len(bd)
    elif g == "sma":
        event = True
        lw = _legs(cfg["asset"]); rf = cfg["risk_frac"]
        for i, a in enumerate(ASSETS):
            if lw[i] > 0:
                ab = ctx.sma(a, int(cfg["sma_n"]))
                f = np.where(ab == 1.0, 1.0, rf)
                f = np.where(np.isnan(ab), 0.0, f)
                tau[:, i] = lw[i] * f
        if cfg["rebal"] == "monthly":
            per = period_flag(dates, "monthly")
    elif g == "dd":
        event = True
        lw = _legs(cfg["asset"]); rf = cfg["risk_frac"]
        for i, a in enumerate(ASSETS):
            if lw[i] > 0:
                st = ctx.dd(a, int(cfg["dd_window"]), float(cfg["dd_thr"]))
                f = np.where(st == 1.0, 1.0, rf)
                f = np.where(np.isnan(st), 0.0, f)
                tau[:, i] = lw[i] * f
    elif g == "vol":
        lw = _legs(cfg["asset"])
        for i, a in enumerate(ASSETS):
            if lw[i] > 0:
                v = ctx.vol(a, int(cfg["vol_window"]))
                with np.errstate(divide="ignore", invalid="ignore"):
                    f = np.minimum(1.0, float(cfg["vol_target"]) / v)
                f = np.where(np.isnan(v) | ~np.isfinite(f), 0.0, f)
                tau[:, i] = lw[i] * f
        per = period_flag(dates, cfg["rebal"])
    elif g == "null":
        event = True
        salt = f"null|{cfg['asset']}|{cfg['null_e']!r}|{cfg['null_cycle']}|{cfg['rep']}"
        s = null_states(ctx.fam.rng(salt), float(cfg["null_e"]), float(cfg["null_cycle"]), T)
        tau[:] = s[:, None] * _legs(cfg["asset"])[None, :]
    else:
        raise ValueError(g)
    return dict(tau=tau, event=event, per=per, band=band, buys=buys, mix=mix, is_dca=(g == "dca"))


# ---------------------------------------------------------------------------------------------------------------------
# engine (vectorised over configs, loop over days)
# ---------------------------------------------------------------------------------------------------------------------
def run_engine(R: np.ndarray, blocks: List[Dict[str, Any]], keep_weights: bool = False) -> Dict[str, np.ndarray]:
    """R (T,A) same-day simple returns. blocks: output of build_one for each config. Returns gross, turnover, exposure (T,N),
    naive_diff (N,) = max_t |exact turnover - naive |w_t - w_(t-1)| turnover|, and optionally held weights (T,N,A)."""
    T, A = R.shape
    N = len(blocks)
    tau = np.stack([b["tau"] for b in blocks], axis=1)               # (T,N,A)
    event = np.array([b["event"] for b in blocks], dtype=bool)
    per = np.stack([b["per"] for b in blocks], axis=1)               # (T,N)
    band = np.array([b["band"] for b in blocks], dtype=float)
    is_dca = np.array([b["is_dca"] for b in blocks], dtype=bool)
    mix = np.stack([b["mix"] for b in blocks], axis=0)               # (N,A)
    buys = np.stack([b["buys"] if b["buys"] is not None else np.zeros(T) for b in blocks], axis=1)  # (T,N)
    has_band = band > 0
    any_band = bool(has_band.any())
    x = np.zeros((N, A)); cash = np.ones(N)
    prev_tau = np.zeros((N, A)); prev_h = np.zeros((N, A))
    gross = np.empty((T, N)); tov = np.empty((T, N)); expo = np.empty((T, N)); nd = np.zeros(N)
    W = np.empty((T, N, A)) if keep_weights else None
    for t in range(T):
        V = x.sum(axis=1) + cash
        tg = tau[t]
        trig = per[t].copy()
        if t == 0:
            trig[:] = True
        trig |= event & (tg != prev_tau).any(axis=1)
        if any_band:
            d = x / V[:, None]
            dev = (np.abs(d - tg) > band[:, None] * tg) & (tg > 0)
            trig |= has_band & dev.any(axis=1)
        trig &= ~is_dca
        newx = np.where(trig[:, None], tg * V[:, None], x)
        b = np.minimum(buys[t], np.maximum(cash, 0.0))
        newx = newx + b[:, None] * mix
        trade = np.abs(newx - x).sum(axis=1)
        h = newx / V[:, None]
        to = trade / V
        gross[t] = (h * R[t]).sum(axis=1)
        tov[t] = to
        expo[t] = h.sum(axis=1)
        nd = np.maximum(nd, np.abs(to - np.abs(h - prev_h).sum(axis=1)))
        if keep_weights:
            W[t] = h
        cash = V - newx.sum(axis=1)
        x = newx * (1.0 + R[t])
        prev_tau, prev_h = tg, h
    out = dict(gross=gross, turnover=tov, exposure=expo, naive_diff=nd)
    if keep_weights:
        out["weights"] = W
    return out


# ---------------------------------------------------------------------------------------------------------------------
class AllocationOverlaysFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "BTC/ETH mixes, rebalancing bands, DCA, SMA/drawdown/vol overlays, cash parking, random-entry null block"

    def generate(self, data: SearchData) -> TrialSet:
        cal = search_calendar()
        T = len(cal)
        cat = catalog()
        assert len(cat) == PLANNED_N and group_counts(cat) == PLANNED
        ctx = _Ctx(data, cal, self)
        blocks = [build_one(ctx, c, T) for c in cat]
        res = run_engine(ctx.R, blocks)
        never = res["exposure"].max(axis=0) <= 1e-12
        ts = TrialSet.from_gross(self.name, res["gross"], res["turnover"], res["exposure"], [dict(c) for c in cat], cal,
                                 seed=self.seed, failed=never)
        ts.meta["naive_turnover_max_abs_diff"] = res["naive_diff"]
        return ts

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        cfg = catalog()[i]
        last = data.close.index.max().normalize()
        dates = pd.date_range(base.ANALYSIS_START, last, freq="1D", tz="UTC")
        ctx = _Ctx(data, dates, self)
        res = run_engine(ctx.R, [build_one(ctx, cfg, len(dates))], keep_weights=True)
        out = pd.DataFrame(0.0, index=data.close.index, columns=data.close.columns)
        for j, a in enumerate(ASSETS):
            if a in out.columns:
                out[a] = pd.Series(res["weights"][:, 0, j], index=dates).reindex(out.index).fillna(0.0)
        return out


FAMILY = AllocationOverlaysFamily()


def get_family() -> Family:
    return FAMILY
