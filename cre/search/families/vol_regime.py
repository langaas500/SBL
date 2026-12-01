"""Family `vol_regime`: volatility breakouts and regime filters (realised-vol percentile states, range compression -> expansion
breakouts, Keltner/ATR bands, vol-expansion x trend, trend x vol state subsets, HMM-lite two-state filter, EWMA-variance score,
drawdown regimes, shock rules) on single assets and an equal-weight basket, plus DVOL (BTC/ETH, implied vol) rules.

Pre-registration: experiments/prereg/search_vol_regime.md (grid fixed there; planned N = 15094; no additions without an amendment).

Conventions (cre/search/base.py): weights[t] is HELD over day t and decided with rows <= t-1 (one-bar lag). NaN signal => flat.
Net = gross - turnover * 0.0090 (done by TrialSet). Nothing is ranked or selected here.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet, search_calendar

FAMILY_NAME = "vol_regime"
ASSETS = list(base.DEFAULT_ASSETS)                             # 20 assets
BASKET = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "SOL"]     # B7, equal weight 1/7
BASKET_NAME = "B7"
DVOL_CCY = ["BTC", "ETH"]

RV_PAIRS = [(5, 20), (5, 60), (10, 30), (10, 60), (20, 90)]

_KEYS = ("model", "n", "L", "q", "side", "w_off", "s", "l", "c", "N", "k", "n_ma", "exit", "r", "tn", "mode", "v", "mask",
         "stay", "thr", "lam", "x", "volfilter", "h", "m")


def _spec(**kw) -> Dict:
    d = {k: None for k in _KEYS}
    d.update(kw)
    return d


def _price_specs() -> List[Dict]:
    out: List[Dict] = []
    for n in [10, 20, 30, 60, 90]:                                                            # A
        for L in [180, 365, 730]:
            for q in [0.25, 0.5, 0.75]:
                for side in ["low", "high"]:
                    for w in [0.0, 0.5]:
                        out.append(_spec(model="rv_rank", n=n, L=L, q=q, side=side, w_off=w))
    for (s, l) in RV_PAIRS:                                                                   # B
        for c in [0.5, 0.7, 0.85, 999.0]:
            for N in [10, 20, 50]:
                out.append(_spec(model="compress_break", s=s, l=l, c=c, N=N))
    for n in [10, 20, 50, 100]:                                                               # C
        for k in [1.0, 1.5, 2.0, 3.0]:
            for ex in ["mid", "lower"]:
                out.append(_spec(model="keltner", n_ma=n, k=k, exit=ex))
    for (s, l) in RV_PAIRS:                                                                   # D
        for r in [1.0, 1.25, 1.5]:
            for tn in [20, 50, 100, 200]:
                for mode in ["expansion", "contraction"]:
                    out.append(_spec(model="vol_expansion", s=s, l=l, r=r, tn=tn, mode=mode))
    for v in [20, 60]:                                                                        # E
        for L in [365, 730]:
            for tn in [50, 100, 200]:
                for mask in range(1, 16):
                    out.append(_spec(model="state_subset", v=v, L=L, tn=tn, mask=mask))
    for L in [365, 730]:                                                                      # F
        for stay in [0.95, 0.98, 0.99]:
            for thr in [0.3, 0.5, 0.7]:
                for side in ["low", "high"]:
                    out.append(_spec(model="hmm_lite", L=L, stay=stay, thr=thr, side=side))
    for lam in [0.94, 0.97, 0.99]:                                                            # G
        for L in [180, 365, 730]:
            for thr in [0.8, 1.0, 1.25]:
                for side in ["below", "above"]:
                    out.append(_spec(model="ewma_var_ratio", lam=lam, L=L, thr=thr, side=side))
    for L in [90, 180, 365]:                                                                  # H
        for x in [0.1, 0.2, 0.3, 0.5]:
            for vf in ["none", "lowvol"]:
                out.append(_spec(model="drawdown_regime", L=L, x=x, volfilter=vf))
    for k in [1.5, 2.0, 3.0]:                                                                 # I
        for h in [1, 3, 5, 10]:
            for mode in ["up_long", "down_flat"]:
                out.append(_spec(model="shock", k=k, h=h, mode=mode))
    return out


def _dvol_specs() -> List[Dict]:
    out: List[Dict] = []
    for L in [90, 180, 365]:
        for q in [0.25, 0.5, 0.75]:
            for side in ["low", "high"]:
                for w in [0.0, 0.5]:
                    out.append(_spec(model="dvol_rank", L=L, q=q, side=side, w_off=w))
    for n in [10, 20, 30, 60]:
        for thr in [0.9, 1.0, 1.1, 1.25]:
            for side in ["above", "below"]:
                out.append(_spec(model="dvol_vrp", n=n, thr=thr, side=side))
    for m in [1, 3, 7]:
        for x in [0.05, 0.10, 0.20]:
            for mode in ["calm", "spike"]:
                out.append(_spec(model="dvol_change", m=m, x=x, mode=mode))
    for tn in [50, 100, 200]:
        for q in [0.5, 0.75]:
            out.append(_spec(model="dvol_trend", tn=tn, q=q))
    return out


PRICE_SPECS = _price_specs()
DVOL_SPECS = _dvol_specs()
N_PRICE = len(PRICE_SPECS)
N_DVOL = len(DVOL_SPECS)
assert N_PRICE == 710 and N_DVOL == 92


def catalog() -> List[Dict]:
    """All configurations in id order: 20 single assets, basket B7, DVOL BTC, DVOL ETH (data-independent)."""
    out: List[Dict] = []
    for a in ASSETS:
        out += [dict(scope="single", asset=a, **s) for s in PRICE_SPECS]
    out += [dict(scope="basket", asset=BASKET_NAME, **s) for s in PRICE_SPECS]
    for a in DVOL_CCY:
        out += [dict(scope="dvol", asset=a, **s) for s in DVOL_SPECS]
    return out


PLANNED_N = len(ASSETS) * N_PRICE + N_PRICE + len(DVOL_CCY) * N_DVOL
assert PLANNED_N == 15094


# ---------------------------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------------------------
def _hyst(enter: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """State machine over rows: 1 after `enter`, 0 after `exit_`, else keep; starts flat; enter wins ties. (T,n) bool -> float."""
    T, n = enter.shape
    out = np.zeros((T, n), dtype=np.float64)
    s = np.zeros(n, dtype=bool)
    for t in range(T):
        s = (s & ~exit_[t]) | enter[t]
        out[t] = s
    return out


def _wilder(tr: pd.Series, n: int) -> pd.Series:
    return tr.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def _hamilton(r: np.ndarray, sd_lo: np.ndarray, sd_hi: np.ndarray, stay: np.ndarray) -> np.ndarray:
    """Two-state filter, zero-mean Gaussian emissions. r (T,), sd_lo/sd_hi (T,k) (already lagged), stay (k,). Returns pi_t = P(high|r<=t)
    of shape (T,k); NaN where the emission scales are undefined. Prior 0.5 at start; r NaN or undefined sd => state just propagates."""
    T, k = sd_lo.shape
    pi = np.full(k, 0.5)
    out = np.full((T, k), np.nan)
    for t in range(T):
        prior = pi * stay + (1.0 - pi) * (1.0 - stay)
        ok = ~(np.isnan(sd_lo[t]) | np.isnan(sd_hi[t])) & ~np.isnan(r[t]) & (sd_lo[t] > 0) & (sd_hi[t] > 0)
        if ok.any():
            lo = np.where(ok, sd_lo[t], 1.0); hi = np.where(ok, sd_hi[t], 1.0)
            lr = np.log(lo / hi) + 0.5 * r[t] ** 2 * (1.0 / lo ** 2 - 1.0 / hi ** 2)     # log likelihood ratio high:low
            lr = np.clip(lr, -50.0, 50.0)
            odds = prior / (1.0 - prior + 1e-300) * np.exp(lr)
            post = odds / (1.0 + odds)
            pi = np.where(ok, post, prior)
        else:
            pi = prior
        out[t] = np.where(ok, pi, np.nan)
    return out


class _Ctx:
    """Per-asset memoised building blocks (all causal: row t uses rows <= t)."""

    def __init__(self, c: pd.Series, h: pd.Series, l: pd.Series):
        self.c = c.astype(float)
        self.h = h.fillna(c).astype(float)
        self.l = l.fillna(c).astype(float)
        self.ret = self.c.pct_change(fill_method=None)
        self._m: Dict = {}

    def memo(self, key, fn):
        if key not in self._m:
            self._m[key] = fn()
        return self._m[key]

    def rv(self, n):
        return self.memo(("rv", n), lambda: self.ret.rolling(n).std())

    def rvq(self, n, L, q):
        return self.memo(("rvq", n, L, q), lambda: self.rv(n).rolling(L).quantile(q))

    def sma(self, n):
        return self.memo(("sma", n), lambda: self.c.rolling(n).mean())

    def ema(self, n):
        return self.memo(("ema", n), lambda: self.c.ewm(span=n, adjust=False, min_periods=n).mean())

    def rel_range(self):
        def f():
            pc = self.c.shift(1)
            tr = pd.concat([self.h - self.l, (self.h - pc).abs(), (self.l - pc).abs()], axis=1).max(axis=1, skipna=True)
            tr = tr.where(~(self.h.isna() & self.l.isna() & self.c.isna()))
            return tr, tr / pc
        return self.memo(("tr",), f)

    def atr20(self):
        return self.memo(("atr20",), lambda: _wilder(self.rel_range()[0], 20))  # price units

    def rng_ratio(self, s, l):
        return self.memo(("rr", s, l), lambda: self.rel_range()[1].rolling(s).mean() / self.rel_range()[1].rolling(l).mean())


def _nan_where(valid: np.ndarray, x: np.ndarray) -> np.ndarray:
    return np.where(valid, x, np.nan)


def _price_signals(c: pd.Series, h: pd.Series, l: pd.Series, specs: List[Dict]) -> np.ndarray:
    """Un-lagged signal/weights in [0,1], shape (T, len(specs)); NaN where undefined (=> flat). Column order = specs."""
    ctx = _Ctx(c, h, l)
    T = len(c)
    S = np.full((T, len(specs)), np.nan)
    cv = ctx.c.to_numpy()
    idx: Dict[str, List[int]] = {}
    for i, s in enumerate(specs):
        idx.setdefault(s["model"], []).append(i)
    f = lambda x: x.to_numpy(dtype=float)

    for i in idx.get("rv_rank", []):
        s = specs[i]
        x = f(ctx.rv(s["n"])); thr = f(ctx.rvq(s["n"], s["L"], s["q"]))
        valid = ~(np.isnan(x) | np.isnan(thr))
        with np.errstate(invalid="ignore"):
            ins = (x < thr) if s["side"] == "low" else (x > thr)
        S[:, i] = _nan_where(valid, np.where(ins, 1.0, s["w_off"]))

    cols = idx.get("compress_break", [])
    if cols:
        en, ex = [], []
        for i in cols:
            s = specs[i]
            ratio = ctx.rng_ratio(s["s"], s["l"])
            comp = (ratio.rolling(10).min() < s["c"]).to_numpy()
            N = s["N"]; m = max(2, N // 2)
            hmax = ctx.memo(("hmax", N), lambda N=N: ctx.h.rolling(N).max().shift(1)).to_numpy()
            lmin = ctx.memo(("lmin", m), lambda m=m: ctx.l.rolling(m).min().shift(1)).to_numpy()
            with np.errstate(invalid="ignore"):
                en.append((cv > hmax) & comp); ex.append(cv < lmin)
        S[:, cols] = _hyst(np.column_stack(en), np.column_stack(ex))

    cols = idx.get("keltner", [])
    if cols:
        en, ex = [], []
        atr = f(ctx.atr20())                                          # Wilder ATR(20) of TR in price units
        for i in cols:
            s = specs[i]
            e = f(ctx.ema(s["n_ma"]))
            with np.errstate(invalid="ignore"):
                en.append(cv > e + s["k"] * atr)
                ex.append(cv < e if s["exit"] == "mid" else cv < e - s["k"] * atr)
        S[:, cols] = _hyst(np.column_stack(en), np.column_stack(ex))

    for i in idx.get("vol_expansion", []):
        s = specs[i]
        ratio = f(ctx.rv(s["s"]) / ctx.rv(s["l"])); sm = f(ctx.sma(s["tn"]))
        valid = ~(np.isnan(ratio) | np.isnan(sm))
        with np.errstate(invalid="ignore"):
            st = (ratio > s["r"]) if s["mode"] == "expansion" else (ratio < 1.0 / s["r"])
            S[:, i] = _nan_where(valid, (st & (cv > sm)).astype(float))

    for i in idx.get("state_subset", []):
        s = specs[i]
        x = ctx.rv(s["v"]); med = x.rolling(s["L"]).median()
        xv, mv, sm = f(x), f(med), f(ctx.sma(s["tn"]))
        valid = ~(np.isnan(xv) | np.isnan(mv) | np.isnan(sm))
        with np.errstate(invalid="ignore"):
            state = 2 * (cv > sm).astype(int) + (xv > mv).astype(int)
        S[:, i] = _nan_where(valid, ((s["mask"] >> state) & 1).astype(float))

    cols = idx.get("hmm_lite", [])
    if cols:
        combos = sorted({(specs[i]["L"], specs[i]["stay"]) for i in cols})
        rv20 = ctx.rv(20)
        lo = np.column_stack([f(rv20.rolling(L).quantile(0.25).shift(1)) for (L, _) in combos])
        hi = np.column_stack([f(rv20.rolling(L).quantile(0.75).shift(1)) for (L, _) in combos])
        pi = _hamilton(f(ctx.ret), lo, hi, np.array([st for (_, st) in combos]))
        for i in cols:
            s = specs[i]
            p = pi[:, combos.index((s["L"], s["stay"]))]
            with np.errstate(invalid="ignore"):
                st = (p < s["thr"]) if s["side"] == "low" else (p > s["thr"])
            S[:, i] = _nan_where(~np.isnan(p), st.astype(float))

    for i in idx.get("ewma_var_ratio", []):
        s = specs[i]
        r2 = ctx.ret ** 2
        v = r2.ewm(alpha=1.0 - s["lam"], adjust=False, min_periods=30).mean()
        lv = r2.rolling(s["L"]).mean()
        with np.errstate(invalid="ignore", divide="ignore"):
            score = np.sqrt(f(v) / f(lv))
        valid = ~np.isnan(score)
        with np.errstate(invalid="ignore"):
            st = (score < s["thr"]) if s["side"] == "below" else (score > s["thr"])
        S[:, i] = _nan_where(valid, st.astype(float))

    for i in idx.get("drawdown_regime", []):
        s = specs[i]
        dd = f(ctx.c / ctx.c.rolling(s["L"]).max() - 1.0)
        valid = ~np.isnan(dd)
        with np.errstate(invalid="ignore"):
            ok = dd > -s["x"]
        if s["volfilter"] == "lowvol":
            x = f(ctx.rv(30)); med = f(ctx.rvq(30, 365, 0.5))
            valid = valid & ~(np.isnan(x) | np.isnan(med))
            with np.errstate(invalid="ignore"):
                ok = ok & (x < med)
        S[:, i] = _nan_where(valid, ok.astype(float))

    for i in idx.get("shock", []):
        s = specs[i]
        sig = ctx.memo(("shsig",), lambda: ctx.ret.ewm(span=30, min_periods=30).std().shift(1))
        sg = f(sig); rv_ = f(ctx.ret)
        valid = ~(np.isnan(sg) | np.isnan(rv_))
        with np.errstate(invalid="ignore"):
            ev = (rv_ > s["k"] * sg) if s["mode"] == "up_long" else (rv_ < -s["k"] * sg)
        hold = pd.Series(ev.astype(float)).rolling(s["h"], min_periods=1).max().to_numpy()
        S[:, i] = _nan_where(valid, hold if s["mode"] == "up_long" else 1.0 - hold)
    return S


def _dvol_signals(c: pd.Series, h: pd.Series, l: pd.Series, dvol: pd.Series, specs: List[Dict]) -> np.ndarray:
    """DVOL rules. `dvol` = DVOL close (% points) indexed by bar label D (covers day D). Label moved forward by one extra day
    (conservative, catalog: recomputed index without vintage), then reindexed to the asset calendar."""
    ctx = _Ctx(c, h, l)
    d = dvol.astype(float).copy()
    d.index = d.index + pd.Timedelta(days=1)
    d = d[~d.index.duplicated(keep="last")].reindex(ctx.c.index)
    T = len(c)
    S = np.full((T, len(specs)), np.nan)
    cv = ctx.c.to_numpy()
    f = lambda x: x.to_numpy(dtype=float)
    dv = f(d)
    for i, s in enumerate(specs):
        m = s["model"]
        if m == "dvol_rank":
            thr = f(d.rolling(s["L"]).quantile(s["q"]))
            valid = ~(np.isnan(dv) | np.isnan(thr))
            with np.errstate(invalid="ignore"):
                ins = (dv < thr) if s["side"] == "low" else (dv > thr)
            S[:, i] = _nan_where(valid, np.where(ins, 1.0, s["w_off"]))
        elif m == "dvol_vrp":
            rv = f(ctx.rv(s["n"]))
            with np.errstate(invalid="ignore", divide="ignore"):
                ratio = dv / (100.0 * rv * np.sqrt(365.0))
            valid = ~np.isnan(ratio) & np.isfinite(ratio)
            with np.errstate(invalid="ignore"):
                st = (ratio > s["thr"]) if s["side"] == "above" else (ratio < s["thr"])
            S[:, i] = _nan_where(valid, st.astype(float))
        elif m == "dvol_change":
            chg = f(d / d.shift(s["m"]) - 1.0)
            valid = ~np.isnan(chg)
            with np.errstate(invalid="ignore"):
                st = (chg < s["x"]) if s["mode"] == "calm" else (chg > s["x"])
            S[:, i] = _nan_where(valid, st.astype(float))
        elif m == "dvol_trend":
            thr = f(d.rolling(365).quantile(s["q"])); sm = f(ctx.sma(s["tn"]))
            valid = ~(np.isnan(dv) | np.isnan(thr) | np.isnan(sm))
            with np.errstate(invalid="ignore"):
                st = (cv > sm) & (dv <= thr)
            S[:, i] = _nan_where(valid, st.astype(float))
        else:
            raise ValueError(m)
    return S


def _lag(S: np.ndarray) -> np.ndarray:
    """Held weights: signal decided with rows <= t-1 applies to day t. NaN => 0."""
    S = np.nan_to_num(S, nan=0.0)
    return np.vstack([np.zeros((1, S.shape[1])), S[:-1]])


def _default_dvol_loader(ccy: str, data: SearchData) -> Optional[pd.DataFrame]:
    from ...datasets import derivatives as D
    try:
        df = D.load_dvol(ccy, "1d")
    except FileNotFoundError:
        return None
    return data.truncate(df.sort_index())


class VolRegimeFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "vol-state / vol-breakout / regime-filter rules on 20 assets + basket + DVOL (BTC, ETH), long/flat, daily"

    def __init__(self, dvol_loader: Optional[Callable[[str, SearchData], Optional[pd.DataFrame]]] = None):
        self.dvol_loader = dvol_loader or _default_dvol_loader

    # -- weights of one (asset, block) on the asset's own index --------------------------------------------------------
    def _asset_weights(self, data: SearchData, asset: str, dvol: bool = False) -> Optional[np.ndarray]:
        if asset not in data.ohlcv or len(data.ohlcv[asset]) < 2:
            return None                                       # absent or (in a truncated causality run) not yet listed => flat
        df = data.ohlcv[asset]
        c = df["close"]
        h, l = df["high"].fillna(c), df["low"].fillna(c)
        if not dvol:
            return _lag(_price_signals(c, h, l, PRICE_SPECS))
        dv = self.dvol_loader(asset, data)
        if dv is None or len(dv) == 0:
            return None
        dv = data.truncate(dv)
        return _lag(_dvol_signals(c, h, l, dv["close"], DVOL_SPECS))

    def _block(self, data: SearchData, asset: str, dvol: bool = False):
        cal = search_calendar()
        W = self._asset_weights(data, asset, dvol)
        if W is None:
            return None
        df = data.ohlcv[asset]
        c = df["close"]
        Wc = pd.DataFrame(W, index=df.index).reindex(cal).fillna(0.0).to_numpy()
        r = c.pct_change(fill_method=None).reindex(cal)
        avail = r.notna().to_numpy()
        G = Wc * np.nan_to_num(r.to_numpy())[:, None]
        G[~avail] = np.nan
        TO = np.abs(np.diff(np.vstack([np.zeros((1, Wc.shape[1])), Wc]), axis=0))
        return dict(G=G, TO=TO, EX=np.abs(Wc))

    # -- generation -------------------------------------------------------------------------------------------------------
    def generate(self, data: SearchData) -> TrialSet:
        cal = search_calendar()
        T = len(cal)
        cat = catalog()
        N = len(cat)
        assert N == PLANNED_N
        G = np.zeros((T, N)); TO = np.zeros((T, N)); EX = np.zeros((T, N))
        missing = np.zeros(N, dtype=bool)
        col = 0
        legs: Dict[str, Optional[dict]] = {}
        for a in ASSETS:
            res = self._block(data, a) if a in data.ohlcv else None
            legs[a] = res
            sl = slice(col, col + N_PRICE)
            if res is None:
                missing[sl] = True
            else:
                G[:, sl], TO[:, sl], EX[:, sl] = res["G"], res["TO"], res["EX"]
            col += N_PRICE
        sl = slice(col, col + N_PRICE)       # basket: exact linear aggregation of the legs, missing leg = cash
        for a in BASKET:
            res = legs.get(a)
            if res is None:
                continue
            G[:, sl] += np.nan_to_num(res["G"]) / len(BASKET)
            TO[:, sl] += res["TO"] / len(BASKET)
            EX[:, sl] += res["EX"] / len(BASKET)
        missing[sl] = all(legs.get(a) is None for a in BASKET)
        col += N_PRICE
        del legs
        for a in DVOL_CCY:
            res = self._block(data, a, dvol=True) if a in data.ohlcv else None
            sl = slice(col, col + N_DVOL)
            if res is None:
                missing[sl] = True
            else:
                G[:, sl], TO[:, sl], EX[:, sl] = res["G"], res["TO"], res["EX"]
            col += N_DVOL
        assert col == N
        never = EX.max(axis=0) <= 1e-12
        failed = missing | never            # declared: data absent, or the config never took a position (stays as flat column)
        G = np.where(missing[None, :], np.nan, G)
        return TrialSet.from_gross(self.name, G, TO, EX, [dict(c) for c in cat], cal, seed=self.seed, failed=failed)

    # -- weights for the TEST/tax phase -----------------------------------------------------------------------------------
    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        cfg = catalog()[i]
        cols = data.close.columns
        out = pd.DataFrame(0.0, index=data.close.index, columns=cols)
        if cfg["scope"] == "dvol":
            j = i - (len(ASSETS) + 1) * N_PRICE - DVOL_CCY.index(cfg["asset"]) * N_DVOL
            W = self._asset_weights(data, cfg["asset"], dvol=True)
            if W is not None:
                out[cfg["asset"]] = pd.Series(W[:, j], index=data.ohlcv[cfg["asset"]].index).reindex(out.index).fillna(0.0)
            return out
        j = i % N_PRICE
        legs = BASKET if cfg["scope"] == "basket" else [cfg["asset"]]
        scale = 1.0 / len(BASKET) if cfg["scope"] == "basket" else 1.0
        for a in legs:
            W = self._asset_weights(data, a)
            if W is None:
                continue
            out[a] = pd.Series(W[:, j], index=data.ohlcv[a].index).reindex(out.index).fillna(0.0) * scale
        return out


FAMILY = VolRegimeFamily()


def get_family() -> Family:
    return FAMILY
