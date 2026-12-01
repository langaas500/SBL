"""Family `ml_combo`: cost-aware ML / Bayesian combination of lagged features from all domains (price/volume, derivatives, on-chain,
sentiment/macro/liquidity) into P(forward H-day return > round-trip cost); purged expanding/rolling walk-forward with embargo;
thresholds with safety margins; long/flat on BTC, ETH and their equal-weight combination. Includes a random-feature null and a
shuffled-label null (known zero edge) so that the DSR machinery can be validated.

Pre-registration: experiments/prereg/search_ml_combo.md (grid fixed there; planned N = 8748; no additions without an amendment).

Conventions (cre/search/base.py): weights[t] is HELD over day t and decided with rows <= t-1 (decision score on row t-1, one-bar lag).
Refits are anchored on the calendar (2017-12-31 + 30 k days), so a run on truncated data reproduces the earlier decisions exactly.
Training samples at a refit on row r are s with s + H + E <= r (purge = H, embargo E = 5). Net = gross - turnover * 0.0090 (TrialSet).
Nothing is ranked or selected here.
"""
from __future__ import annotations

import os
import warnings
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.special import ndtr

from .. import base
from ..base import ANALYSIS_START, Family, SearchData, TrialSet, stable_seed

FAMILY_NAME = "ml_combo"
FAMILY_SEED = 20231231
ASSETS_SINGLE = ["BTC", "ETH"]
ASSETS_ALL = ["BTC", "ETH", "BE"]
COST_RT = 0.018                 # round-trip cost used in the label: 2 x 0.90% (Firi)
EMBARGO = 5
REFIT_EVERY = 30
MIN_TRAIN = 365
ANCHOR = pd.Timestamp("2017-12-31", tz="UTC")     # first decision row (held over 2018-01-01)
NOISE_START, NOISE_END = pd.Timestamp("2010-01-01", tz="UTC"), pd.Timestamp("2023-12-31", tz="UTC")
N_NOISE = 20
CLIP = 5.0

MODELS = ["ridge100", "ridge1k", "ridge10k", "bridge", "logit001", "logit01", "nb", "gbmS", "gbmL"]
HORIZONS = [5, 20, 60]
WINDOWS = ["exp", "roll730"]
POLICIES = ["bin_m0", "bin_m5", "bin_m10", "hyst_m5", "prop_m0", "ev_m5"]
MAIN_FSETS = ["P4", "P", "PD", "PO", "PM", "ALL"]
KINDS = [("main", MAIN_FSETS), ("randfeat", ["R20"]), ("shuffle", ["P", "ALL"])]

P_COLS = ["r1", "r5", "r20", "r60", "r120", "trend20", "trend50", "trend100", "lvol20", "vr", "dd90", "dd365", "vz", "rng10"]
P4_COLS = ["r20", "trend50", "lvol20", "dd90"]
D_COLS = ["fund3", "fund7", "fund_z", "prem_z", "taker_z", "oi_c7", "ls_z", "dvol_z"]
O_COLS = ["adr_c30", "txc_c30", "fee_c30", "mvrv", "mvrvz", "nf7", "nf30", "exsh_c30", "nvtc_z365"]
M_COLS = ["fng", "fng_chg7", "vix_z90", "vix_chg5", "dxy_r30", "spx_r30", "gold_r30", "hyg_r30", "t10y2y", "dgs10_chg30",
          "dfii10_chg30", "netliq_g30", "stbl_g30", "tvl_g30"]
FSETS: Dict[str, List[str]] = {"P4": P4_COLS, "P": P_COLS, "PD": P_COLS + D_COLS, "PO": P_COLS + O_COLS, "PM": P_COLS + M_COLS,
                               "ALL": P_COLS + D_COLS + O_COLS + M_COLS}
assert [len(FSETS[k]) for k in ("P4", "P", "PD", "PO", "PM", "ALL")] == [4, 14, 22, 23, 28, 45]

_KEYS = ("kind", "asset", "fset", "model", "H", "window", "policy")


def catalog() -> List[Dict]:
    """All configurations in id order (data-independent)."""
    out: List[Dict] = []
    for kind, fsets in KINDS:
        for fset in fsets:
            for model in MODELS:
                for H in HORIZONS:
                    for window in WINDOWS:
                        for policy in POLICIES:
                            for asset in ASSETS_ALL:
                                out.append(dict(kind=kind, asset=asset, fset=fset, model=model, H=H, window=window, policy=policy))
    return out


CATALOG = catalog()
PLANNED_N = len(CATALOG)
assert PLANNED_N == 8748 and len({base.param_hash(c) for c in CATALOG}) == PLANNED_N
assert sum(c["kind"] == "main" for c in CATALOG) == 5832 and sum(c["kind"] == "randfeat" for c in CATALOG) == 972 \
    and sum(c["kind"] == "shuffle" for c in CATALOG) == 1944


# ---------------------------------------------------------------------------------------------------------------------
# features (all causal; sources reuse the lag conventions of onchain_macro.Features and derivs_signals._Run)
# ---------------------------------------------------------------------------------------------------------------------
def _clean(x: pd.DataFrame) -> pd.DataFrame:
    return x.replace([np.inf, -np.inf], np.nan)


def _logchg(x: pd.Series, n: int) -> pd.Series:
    x = x.where(x > 0)
    return np.log(x / x.shift(n))


def _zs(x: pd.Series, L: int) -> pd.Series:
    mp = int(np.ceil(0.8 * L))
    mu, sd = x.rolling(L, min_periods=mp).mean(), x.rolling(L, min_periods=mp).std()
    return (x - mu) / sd.where(sd > 1e-12)


def price_block(o: pd.DataFrame) -> pd.DataFrame:
    """o: OHLCV reindexed to the master calendar. Row t uses rows <= t."""
    c = o["close"].astype(float).where(lambda v: v > 0)
    lr = np.log(c).diff()
    vol20 = lr.rolling(20, min_periods=16).std()
    vol100 = lr.rolling(100, min_periods=80).std()
    v20 = vol20.where(vol20 > 1e-12)
    f = pd.DataFrame(index=o.index)
    f["r1"] = lr
    for n in (5, 20, 60, 120):
        f[f"r{n}"] = np.log(c / c.shift(n))
    for n in (20, 50, 100):
        f[f"trend{n}"] = (c / c.rolling(n, min_periods=n).mean() - 1.0) / v20
    f["lvol20"] = np.log(v20)
    f["vr"] = np.log(v20 / vol100.where(vol100 > 1e-12))
    f["dd90"] = c / c.rolling(90, min_periods=72).max() - 1.0
    f["dd365"] = c / c.rolling(365, min_periods=292).max() - 1.0
    vol = o["volume"].astype(float).where(lambda v: v > 0)
    f["vz"] = np.log(vol / vol.rolling(60, min_periods=48).mean())
    rg = ((o["high"].astype(float) - o["low"].astype(float)) / c).where(lambda v: v > 0)
    f["rng10"] = np.log(rg.rolling(10, min_periods=8).mean())
    return _clean(f[P_COLS])


def deriv_block(run, asset: str, cal: pd.DatetimeIndex) -> pd.DataFrame:
    from . import derivs_signals as DS
    ctx = run.ctx(asset)
    r = ctx.raw
    f = pd.DataFrame(index=run.fi)
    f["fund3"] = DS._rmean(r["f"], 3) * 36500.0
    f["fund7"] = DS._rmean(r["f"], 7) * 36500.0
    f["fund_z"] = DS._z(f["fund7"], 90)
    f["prem_z"] = DS._z(DS._rmean(r["p"], 7), 90)
    f["taker_z"] = DS._z(DS._rmean(r["t"], 7), 90)
    oi = r["oi"].where(r["oi"] > 0)
    f["oi_c7"] = np.log(oi / oi.shift(7))
    f["ls_z"] = DS._z(DS._rmean(r["lg"], 7), 90) if "lg" in r else np.nan
    f["dvol_z"] = DS._z(DS._rmean(r["dv"], 7), 90) if "dv" in r else np.nan
    return _clean(f[D_COLS]).reindex(cal)


def onchain_block(F, asset: str, cal: pd.DatetimeIndex) -> pd.DataFrame:
    def s(name, **kw):
        x = F.series(name, asset, **kw)
        return pd.Series(np.nan, index=cal) if x is None else x.reindex(cal)
    f = pd.DataFrame(index=cal)
    f["adr_c30"] = _logchg(s("adr"), 30)
    f["txc_c30"] = _logchg(s("txc"), 30)
    f["fee_c30"] = _logchg(s("fee"), 30)
    f["mvrv"] = s("mvrv")
    f["mvrvz"] = s("mvrvz")
    f["nf7"] = s("nf7")
    f["nf30"] = s("nf30")
    ex = s("exsh")
    f["exsh_c30"] = ex - ex.shift(30)
    nv = s("nvtc")
    f["nvtc_z365"] = _zs(np.log(nv.where(nv > 0)), 365)
    return _clean(f[O_COLS])


def macro_block(F, cal: pd.DatetimeIndex) -> pd.DataFrame:
    def s(name, **kw):
        x = F.series(name, "BTC", **kw)
        return pd.Series(np.nan, index=cal) if x is None else x.reindex(cal)
    f = pd.DataFrame(index=cal)
    fng = s("fng")
    f["fng"] = fng
    f["fng_chg7"] = fng - fng.shift(7)
    vix = s("vix")
    lv = np.log(vix.where(vix > 0))
    f["vix_z90"] = _zs(lv, 90)
    f["vix_chg5"] = lv - lv.shift(5)
    f["dxy_r30"] = _logchg(s("dxy"), 30)
    f["spx_r30"] = _logchg(s("spx"), 30)
    f["gold_r30"] = _logchg(s("gold"), 30)
    f["hyg_r30"] = _logchg(s("hyg"), 30)
    f["t10y2y"] = s("t10y2y")
    d10, df10 = s("dgs10"), s("dfii10")
    f["dgs10_chg30"] = d10 - d10.shift(30)
    f["dfii10_chg30"] = df10 - df10.shift(30)
    f["netliq_g30"] = _logchg(s("netliq", xlag=0), 30)
    f["stbl_g30"] = _logchg(s("stbl"), 30)
    f["tvl_g30"] = _logchg(s("tvl"), 30)
    return _clean(f[M_COLS])


class FeatureStore:
    """Per-asset feature frames on the master daily calendar (rows = days, values known at the close of that day)."""

    def __init__(self, data: SearchData, loader=None):
        from . import derivs_signals as DS
        from . import onchain_macro as OM
        self.data = data
        self.F = OM.Features(data)
        self.cal = self.F.cal
        self.run = DS._Run(data, loader or DS._disk_loader)
        self._blocks: Dict[Tuple[str, str], pd.DataFrame] = {}
        self._close: Dict[str, pd.Series] = {}

    def close(self, asset: str) -> pd.Series:
        if asset not in self._close:
            self._close[asset] = self.data.ohlcv[asset]["close"].astype(float).reindex(self.cal)
        return self._close[asset]

    def block(self, asset: str, name: str) -> pd.DataFrame:
        k = (asset, name)
        if k not in self._blocks:
            if name == "P":
                self._blocks[k] = price_block(self.data.ohlcv[asset].reindex(self.cal))
            elif name == "D":
                self._blocks[k] = deriv_block(self.run, asset, self.cal)
            elif name == "O":
                self._blocks[k] = onchain_block(self.F, asset, self.cal)
            elif name == "M":
                self._blocks[k] = macro_block(self.F, self.cal)
            else:
                raise KeyError(name)
        return self._blocks[k]

    def matrix(self, asset: str, fset: str) -> np.ndarray:
        if fset == "R20":
            return self.noise(asset)
        cols = FSETS[fset]
        parts = []
        for name, names in (("P", P_COLS), ("D", D_COLS), ("O", O_COLS), ("M", M_COLS)):
            use = [c for c in cols if c in names]
            if use:
                parts.append(self.block(asset, name)[use])
        return pd.concat(parts, axis=1)[cols].to_numpy(dtype=float)

    def noise(self, asset: str) -> np.ndarray:
        """RANDOM-FEATURE NULL: iid N(0,1) on a fixed calendar (independent of the data end)."""
        fixed = pd.date_range(NOISE_START, NOISE_END, freq="1D", tz="UTC")
        rng = np.random.default_rng(stable_seed(FAMILY_SEED, "randfeat", asset))
        z = pd.DataFrame(rng.standard_normal((len(fixed), N_NOISE)), index=fixed)
        return z.reindex(self.cal).to_numpy(dtype=float)

    def eligible(self, asset: str, fwd: np.ndarray) -> np.ndarray:
        p = self.block(asset, "P")
        ok = p[["r60", "trend50", "lvol20"]].notna().all(axis=1).to_numpy()
        return ok & np.isfinite(fwd)

    def forward(self, asset: str, H: int) -> np.ndarray:
        c = self.close(asset)
        f = c.shift(-H) / c - 1.0
        return f.replace([np.inf, -np.inf], np.nan).to_numpy(dtype=float)


# ---------------------------------------------------------------------------------------------------------------------
# walk-forward scoring of one unit (asset, kind, fset, H, window) for a list of models
# ---------------------------------------------------------------------------------------------------------------------
def _make_model(name: str):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import BayesianRidge, LogisticRegression, Ridge
    from sklearn.naive_bayes import GaussianNB
    if name.startswith("ridge"):
        return Ridge(alpha={"ridge100": 100.0, "ridge1k": 1000.0, "ridge10k": 10000.0}[name])
    if name == "bridge":
        return BayesianRidge()
    if name.startswith("logit"):
        return LogisticRegression(C={"logit001": 0.01, "logit01": 0.1}[name], max_iter=300)
    if name == "nb":
        return GaussianNB(var_smoothing=1e-2)
    kw = {"gbmS": dict(max_iter=60, max_depth=2, learning_rate=0.1), "gbmL": dict(max_iter=150, max_depth=3, learning_rate=0.03)}[name]
    return HistGradientBoostingClassifier(min_samples_leaf=30, max_bins=32, early_stopping=False, random_state=0, **kw)


def _fit_predict(name: str, Xtr, y_fwd, y, Xte):
    """Returns (p_test, p_train_mean). Regression models give p = Phi((mu - c/sd)/sd_pred) on the standardised forward return."""
    sd = float(np.std(y_fwd))
    m = _make_model(name)
    if name.startswith("ridge") or name == "bridge":
        if sd < 1e-12:
            return None
        ys = np.clip(y_fwd / sd, -4.0, 4.0)
        m.fit(Xtr, ys)
        h = COST_RT / sd
        if name == "bridge":
            mu_te, s_te = m.predict(Xte, return_std=True)
            mu_tr, s_tr = m.predict(Xtr, return_std=True)
            return ndtr((mu_te - h) / np.maximum(s_te, 1e-6)), float(np.mean(ndtr((mu_tr - h) / np.maximum(s_tr, 1e-6))))
        mu_te, mu_tr = m.predict(Xte), m.predict(Xtr)
        return ndtr(mu_te - h), float(np.mean(ndtr(mu_tr - h)))
    if y.min() == y.max():
        return None
    m.fit(Xtr, y)
    return m.predict_proba(Xte)[:, 1], float(np.mean(m.predict_proba(Xtr)[:, 1]))


def score_unit(X: np.ndarray, fwd: np.ndarray, elig: np.ndarray, anchor_pos: int, H: int, window: str, kind: str, models: Sequence[str],
               cal: pd.DatetimeIndex, shuffle_salt: Tuple = ()) -> Tuple[np.ndarray, np.ndarray]:
    """S (T,M) = p - p0 and EV (T,M); NaN where no model could be fitted. Row t uses only rows <= t (features) and samples s with
    s + H + EMBARGO <= refit row (labels)."""
    warnings.filterwarnings("ignore")
    T = X.shape[0]
    S = np.full((T, len(models)), np.nan)
    EV = np.full((T, len(models)), np.nan)
    refits = list(range(anchor_pos, T, REFIT_EVERY))
    for k, r in enumerate(refits):
        rend = refits[k + 1] if k + 1 < len(refits) else T
        last = r - H - EMBARGO
        if last < 0:
            continue
        idx = np.flatnonzero(elig[: last + 1])
        if window == "roll730":
            idx = idx[-730:]
        if len(idx) < MIN_TRAIN:
            continue
        Xtr_raw = X[idx]
        cnt = np.isfinite(Xtr_raw).sum(axis=0)
        mu = np.nanmean(np.where(np.isfinite(Xtr_raw), Xtr_raw, np.nan), axis=0)
        sd = np.nanstd(np.where(np.isfinite(Xtr_raw), Xtr_raw, np.nan), axis=0)
        bad = (cnt < 60) | ~np.isfinite(sd) | (sd < 1e-12)
        mu = np.where(bad, 0.0, mu)
        sd = np.where(bad, 1.0, sd)

        def prep(A):
            Z = (A - mu) / sd
            Z = np.where(np.isfinite(Z), Z, 0.0)
            Z[:, bad] = 0.0
            return np.clip(Z, -CLIP, CLIP)

        Xtr, Xte = prep(Xtr_raw), prep(X[r:rend])
        y_fwd = fwd[idx].copy()
        if kind == "shuffle":
            rng = np.random.default_rng(stable_seed(FAMILY_SEED, "shuffle", *shuffle_salt, str(cal[r].date())))
            y_fwd = y_fwd[rng.permutation(len(y_fwd))]
        y = (y_fwd > COST_RT).astype(int)
        G = float(y_fwd[y == 1].mean()) if (y == 1).any() else 0.0
        L = float(y_fwd[y == 0].mean()) if (y == 0).any() else 0.0
        for j, name in enumerate(models):
            res = _fit_predict(name, Xtr, y_fwd, y, Xte)
            if res is None:
                continue
            p, p0 = res
            S[r:rend, j] = p - p0
            EV[r:rend, j] = p * G + (1.0 - p) * L - COST_RT
    return S, EV


def _run_unit(job):
    return score_unit(*job)


# ---------------------------------------------------------------------------------------------------------------------
# policies
# ---------------------------------------------------------------------------------------------------------------------
def policy_weights(S: np.ndarray, EV: np.ndarray, policy: str) -> np.ndarray:
    """Decision weights (T,) from the score S (p - p0) and EV; undefined -> 0. Row t is decided at the close of row t (NOT lagged)."""
    with np.errstate(invalid="ignore"):
        if policy == "bin_m0":
            return (S > 0.0).astype(float)
        if policy == "bin_m5":
            return (S > 0.05).astype(float)
        if policy == "bin_m10":
            return (S > 0.10).astype(float)
        if policy == "ev_m5":
            return ((S > 0.05) & (EV > 0.0)).astype(float)
        if policy == "prop_m0":
            return np.floor(4.0 * np.clip(np.nan_to_num(S, nan=0.0) / 0.20, 0.0, 1.0)) / 4.0
        if policy == "hyst_m5":
            enter, exit_ = S > 0.05, ~(S >= 0.0)          # NaN exits
            out = np.zeros(len(S))
            s = False
            for t in range(len(S)):
                s = bool(enter[t]) or (s and not bool(exit_[t]))
                out[t] = s
            return out
    raise KeyError(policy)


def _lag1(w: np.ndarray) -> np.ndarray:
    return np.concatenate([np.zeros(1), w[:-1]])


# ---------------------------------------------------------------------------------------------------------------------
class MlComboFamily(Family):
    name = FAMILY_NAME
    seed = FAMILY_SEED
    description = "cost-aware ML/Bayesian combination of lagged features from all domains, purged walk-forward, null families"

    def __init__(self, loader=None, cat: Optional[List[Dict]] = None, n_jobs: Optional[int] = None):
        self.loader = loader
        self.cat = CATALOG if cat is None else cat
        self.n_jobs = n_jobs if n_jobs is not None else min(4, os.cpu_count() or 1)

    # -- units ------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _unit_key(spec: Dict, asset: str) -> Tuple:
        return (spec["kind"], asset, spec["fset"], spec["H"], spec["window"])

    def _scores(self, store: FeatureStore, keys_models: Dict[Tuple, List[str]]) -> Dict[Tuple, Tuple[np.ndarray, np.ndarray, List[str]]]:
        cal = store.cal
        anchor_pos = int(cal.searchsorted(ANCHOR))
        keys = list(keys_models)
        jobs = []
        for key in keys:
            kind, asset, fset, H, window = key
            fwd = store.forward(asset, H)
            elig = store.eligible(asset, fwd)
            X = store.matrix(asset, fset)
            jobs.append((X, fwd, elig, anchor_pos, H, window, kind, keys_models[key], cal, (asset, fset, H, window)))
        if self.n_jobs > 1 and len(jobs) > 1:
            from joblib import Parallel, delayed
            try:
                from joblib import parallel_config
                ctx = parallel_config(backend="loky", n_jobs=self.n_jobs, inner_max_num_threads=1)
            except ImportError:           # older joblib
                import contextlib
                ctx = contextlib.nullcontext()
            with ctx:
                res = Parallel(n_jobs=self.n_jobs)(delayed(_run_unit)(j) for j in jobs)
        else:
            res = [_run_unit(j) for j in jobs]
        return {k: (r[0], r[1], keys_models[k]) for k, r in zip(keys, res)}

    def _needed(self, specs: Sequence[Dict]) -> Dict[Tuple, List[str]]:
        need: Dict[Tuple, List[str]] = {}
        for s in specs:
            for a in (ASSETS_SINGLE if s["asset"] == "BE" else [s["asset"]]):
                lst = need.setdefault(self._unit_key(s, a), [])
                if s["model"] not in lst:
                    lst.append(s["model"])
        return need

    def _decision_weights(self, scores, spec: Dict, asset: str, cache: Dict) -> np.ndarray:
        key = self._unit_key(spec, asset)
        ck = (key, spec["model"], spec["policy"])
        if ck not in cache:
            S, EV, models = scores[key]
            j = models.index(spec["model"])
            cache[ck] = policy_weights(S[:, j], EV[:, j], spec["policy"])
        return cache[ck]

    def _store(self, data: SearchData) -> FeatureStore:
        return FeatureStore(data, self.loader)

    # -- generate ---------------------------------------------------------------------------------------------------------
    def generate(self, data: SearchData) -> TrialSet:
        store = self._store(data)
        cal = store.cal
        scores = self._scores(store, self._needed(self.cat))
        N = len(self.cat)
        a0 = int(cal.searchsorted(ANCHOR))
        sel = np.arange(a0, len(cal))
        W = np.zeros((len(sel), N, 2))
        cache: Dict = {}
        for i, s in enumerate(self.cat):
            # weights are lagged on the full calendar, then sliced
            if s["asset"] in ("BTC", "BE"):
                wb = _lag1(self._decision_weights(scores, s, "BTC", cache))[sel]
                W[:, i, 0] = wb * (0.5 if s["asset"] == "BE" else 1.0)
            if s["asset"] in ("ETH", "BE"):
                we = _lag1(self._decision_weights(scores, s, "ETH", cache))[sel]
                W[:, i, 1] = we * (0.5 if s["asset"] == "BE" else 1.0)
        R = data.returns[ASSETS_SINGLE].reindex(cal).iloc[sel]
        failed = np.abs(W).sum(axis=2).max(axis=0) <= 1e-12
        return TrialSet.from_weights(self.name, R, W, [dict(c) for c in self.cat], seed=self.seed, failed=failed)

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        s = self.cat[i]
        store = self._store(data)
        scores = self._scores(store, self._needed([s]))
        out = pd.DataFrame(0.0, index=data.close.index, columns=data.close.columns)
        cache: Dict = {}
        for a in (ASSETS_SINGLE if s["asset"] == "BE" else [s["asset"]]):
            w = _lag1(self._decision_weights(scores, s, a, cache)) * (0.5 if s["asset"] == "BE" else 1.0)
            out[a] = pd.Series(w, index=store.cal).reindex(out.index).fillna(0.0)
        return out


FAMILY = MlComboFamily()


def get_family() -> Family:
    return FAMILY
