"""h09_bayes_ml_combo: Bayesian / ML combination of price, volume, taker-flow and funding features into P(up) and EV net of cost.
Prereg: experiments/prereg/h09_bayes_ml_combo.md (all settings below are fixed by it).

Causality (PROOF sketch): every feature at row t uses rows <= t; the model used at row t was fitted at a refit position r <= t on
samples s with s + 1 + H + E <= r (so each training label only uses opens at positions <= r - E); the refit schedule depends only on the
first valid feature row (a property of the beginning of df) so signal(df[:k]) == signal(df)[:k]. Verified by tests/test_h09_*.py.
Extras (taker flow, funding) are looked up by recognising the cached BTC/ETH daily frame; for any other frame they are NaN (-> 0).
"""
from __future__ import annotations

import json
import warnings
from functools import lru_cache
from typing import Dict, Iterable, Optional

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h09_bayes_ml_combo", family="ml_combo",
    description="Walk-forward Bayesian ridge / naive Bayes / logistic / GBM on price, volume, taker-flow, funding features: "
                "P(fwd return > cost) and EV net of cost -> long/flat with probability margin.",
    expected_sign=+1,
    param_grid={"model": ["bayes", "nb", "logit", "gbm"], "H": [5, 20], "margin": [0.0, 0.05]},
    assets=["BTC", "ETH"], interval="1d")

C_RT = 0.016            # round-trip cost used in the label / EV (prereg)
EMBARGO = 5
MIN_TRAIN = 250
REFIT_EVERY = 30
ALL_FEATURES = ["r5", "r20", "r60", "trend50", "lvol", "dd90", "vz", "tk5", "fund3"]
PRICE_FEATURES = ["r5", "r20", "r60", "trend50", "lvol", "dd90"]


# ------------------------------------------------------------------ extras (taker flow, funding)
@lru_cache(maxsize=4)
def _ref(asset: str) -> pd.DataFrame:
    from ..data import load_ohlcv
    return load_ohlcv(asset, "1d")


@lru_cache(maxsize=4)
def _taker_daily(asset: str) -> pd.Series:
    from ..data import load_ohlcv_taker
    h = load_ohlcv_taker(asset, "1h")
    g = h.groupby(h.index.floor("D"))
    return (2.0 * g["taker_buy_base"].sum() / g["volume"].sum() - 1.0).rename("tk")


@lru_cache(maxsize=4)
def _funding_daily(asset: str) -> pd.Series:
    from ..data import load_funding
    f = load_funding(asset)
    f = f[~f.index.duplicated()]
    idx = pd.DatetimeIndex(f.index).tz_convert("UTC").floor("D")
    return f.groupby(idx).mean().rename("fund")


def _asset_of(df: pd.DataFrame) -> Optional[str]:
    """Recognise the cached BTC/ETH daily frame (exact index + close match); None for any other data (e.g. synthetic)."""
    if df.attrs.get("asset") in ("BTC", "ETH"):
        return df.attrs["asset"]
    for a in ("BTC", "ETH"):
        try:
            ref = _ref(a)
        except Exception:
            continue
        if len(df) and df.index.isin(ref.index).all() and np.allclose(ref["close"].reindex(df.index).values, df["close"].values, rtol=1e-9):
            return a
    return None


def _extras(df: pd.DataFrame):
    nan = pd.Series(np.nan, index=df.index)
    tk = df["taker_imb"] if "taker_imb" in df.columns else None
    fu = df["funding_daily"] if "funding_daily" in df.columns else None
    if tk is None or fu is None:
        a = _asset_of(df)
        if a is not None:
            try:
                tk = _taker_daily(a).reindex(df.index) if tk is None else tk
                fu = _funding_daily(a).reindex(df.index) if fu is None else fu
            except Exception:
                pass
    return (tk if tk is not None else nan), (fu if fu is not None else nan)


# ------------------------------------------------------------------ features
def features(df: pd.DataFrame, extras=None) -> pd.DataFrame:
    c, v = df["close"], df["volume"]
    lr = np.log(c).diff()
    vol20 = lr.rolling(20).std()
    tk, fu = extras if extras is not None else _extras(df)
    X = pd.DataFrame(index=df.index)
    X["r5"] = np.log(c / c.shift(5))
    X["r20"] = np.log(c / c.shift(20))
    X["r60"] = np.log(c / c.shift(60))
    X["trend50"] = (c / c.rolling(50).mean() - 1.0) / vol20
    X["lvol"] = np.log(vol20)
    X["dd90"] = c / c.rolling(90).max() - 1.0
    X["vz"] = np.log(v / v.rolling(60).mean())
    X["tk5"] = tk.rolling(5, min_periods=3).mean()
    X["fund3"] = fu.rolling(3, min_periods=1).mean() * 1e4
    return X.replace([np.inf, -np.inf], np.nan)


def _standardise(Xtr: np.ndarray, Xte: np.ndarray):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mu = np.nanmean(Xtr, axis=0); sd = np.nanstd(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0); sd = np.where(np.isfinite(sd) & (sd > 1e-12), sd, 1.0)
    f = lambda A: np.nan_to_num((A - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    return f(Xtr), f(Xte)


# ------------------------------------------------------------------ models -> P(y=1)
def _fit_predict(model: str, Xtr: np.ndarray, fwd: np.ndarray, y: np.ndarray, Xte: np.ndarray) -> np.ndarray:
    base = float(y.mean())
    if y.min() == y.max() and model != "bayes":
        return np.full(len(Xte), base)
    if model == "bayes":
        from sklearn.linear_model import BayesianRidge
        m = BayesianRidge().fit(Xtr, np.clip(fwd, -0.5, 0.5))
        mu, sd = m.predict(Xte, return_std=True)
        return 1.0 - norm.cdf((C_RT - mu) / np.maximum(sd, 1e-9))
    if model == "nb":
        p1 = np.clip(base, 1e-3, 1 - 1e-3)
        a, b = Xtr[y == 1], Xtr[y == 0]
        m1, m0 = a.mean(0), b.mean(0)
        v1, v0 = np.maximum(a.var(0), 1e-2), np.maximum(b.var(0), 1e-2)
        llr = (-0.5 * np.log(v1) - 0.5 * (Xte - m1) ** 2 / v1) - (-0.5 * np.log(v0) - 0.5 * (Xte - m0) ** 2 / v0)
        z = np.log(p1 / (1 - p1)) + llr.sum(1)
        return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
    if model == "logit":
        from sklearn.linear_model import LogisticRegression
        return LogisticRegression(C=0.1, max_iter=500).fit(Xtr, y).predict_proba(Xte)[:, 1]
    if model == "gbm":
        from sklearn.ensemble import GradientBoostingClassifier
        m = GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.05, subsample=0.8,
                                       min_samples_leaf=20, random_state=0).fit(Xtr, y)
        return m.predict_proba(Xte)[:, 1]
    raise ValueError(model)


def _train_positions(r: int, H: int, v0: int) -> np.ndarray:
    """Sample positions usable at refit position r: s >= v0 and s + 1 + H + EMBARGO <= r (purge + embargo)."""
    last = r - 1 - H - EMBARGO
    return np.arange(v0, last + 1)


def build_position(df: pd.DataFrame, params: dict, feature_names: Optional[Iterable[str]] = None,
                   null_seed: Optional[int] = None) -> pd.Series:
    """Return target weight series. feature_names: subset (descriptive ablation); null_seed: replace features by iid N(0,1)."""
    model, H, margin = params["model"], int(params["H"]), float(params["margin"])
    names = list(feature_names) if feature_names is not None else ALL_FEATURES
    n = len(df)
    F = features(df)
    X = F[names]
    if null_seed is not None:
        # noise column j at row t depends only on (seed, j, t): prefix-stable, hence causal
        rng_cols = {nm: np.random.default_rng([null_seed, j]).standard_normal(100_000)[:n] for j, nm in enumerate(names)}
        X = pd.DataFrame(rng_cols, index=df.index)
    o = df["open"].values
    fwd = np.full(n, np.nan)
    if n > H + 1:
        fwd[: n - 1 - H] = o[1 + H:] / o[1: n - H] - 1.0     # fwd[t] = open[t+1+H]/open[t+1] - 1
    Xv = X.values
    price_ok = np.isfinite(df["close"].values)
    valid = np.isfinite(F[PRICE_FEATURES].values).all(axis=1)
    valid &= price_ok
    if not valid.any():
        return pd.Series(0.0, index=df.index)
    v0 = int(np.argmax(valid))
    r0 = v0 + MIN_TRAIN + 1 + H + EMBARGO
    p = np.full(n, np.nan); ev = np.full(n, np.nan)
    r = r0
    while r < n:
        tr = _train_positions(r, H, v0)
        tr = tr[np.isfinite(fwd[tr])]            # fwd[tr] known by construction (tr + 1 + H < r)
        te = np.arange(r, min(r + REFIT_EVERY, n))
        if len(tr) >= MIN_TRAIN:
            f = fwd[tr]; y = (f > C_RT).astype(int)
            Xtr, Xte = _standardise(Xv[tr], Xv[te])
            pr = _fit_predict(model, Xtr, f, y, Xte)
            G = f[y == 1].mean() if (y == 1).any() else C_RT
            L = f[y == 0].mean() if (y == 0).any() else 0.0
            p[te] = pr
            ev[te] = pr * G + (1 - pr) * L - C_RT
        r += REFIT_EVERY
    w = np.zeros(n); state = 0.0
    for t in range(n):
        if not np.isfinite(p[t]):
            state = 0.0
        elif state == 0.0:
            if p[t] >= 0.5 + margin and ev[t] > 0:
                state = 1.0
        else:
            if p[t] < 0.5 or ev[t] <= 0:
                state = 0.0
        w[t] = state
    return pd.Series(w, index=df.index)


_CACHE: Dict[str, pd.Series] = {}


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    key = json.dumps([len(df), str(df.index[0]) if len(df) else "", str(df.index[-1]) if len(df) else "",
                      float(df["close"].iloc[-1]) if len(df) else 0.0, float(df["close"].sum()), params], sort_keys=True, default=str)
    if key not in _CACHE:
        _CACHE[key] = build_position(df, params)
    return _CACHE[key].copy()
