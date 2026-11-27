"""Performance statistics, PSR / Deflated Sharpe, block bootstrap, benchmark comparison.

All Sharpe ratios use rf = 0 (cash earns 0 by default) and simple returns of the (after-tax-adjusted) NOK equity curve.
PSR/DSR: Bailey & Lopez de Prado (PROOF of the formulae; validity needs the iid-ish ASSUMPTION - volatility clustering and
autocorrelation make them optimistic). Bootstrap: circular block bootstrap, explicit seeded generator (no global state).
"""
from __future__ import annotations

from typing import Callable, Dict, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats as sps

EULER = 0.5772156649015329


def periods_per_year(index: pd.DatetimeIndex) -> float:
    step = (index[1:] - index[:-1]).to_series().median()
    return float(pd.Timedelta(days=365.25) / step)


def returns_from_equity(eq: pd.Series) -> np.ndarray:
    return eq.pct_change().dropna().values


def sharpe(r: np.ndarray, ppy: float) -> float:
    sd = np.std(r, ddof=1) if len(r) > 1 else 0.0
    return float(np.mean(r) / sd * np.sqrt(ppy)) if sd > 0 else 0.0


def sortino(r: np.ndarray, ppy: float) -> float:
    dd = np.sqrt(np.mean(np.minimum(r, 0.0) ** 2))
    return float(np.mean(r) / dd * np.sqrt(ppy)) if dd > 0 else 0.0


def cagr_from_equity(eq: pd.Series) -> float:
    years = (eq.index[-1] - eq.index[0]) / pd.Timedelta(days=365.25)
    if years <= 0 or eq.iloc[0] <= 0 or eq.iloc[-1] <= 0:
        return -1.0 if eq.iloc[-1] <= 0 else 0.0
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1)


def max_drawdown(eq: pd.Series) -> Tuple[float, float]:
    """(max drawdown as positive fraction, longest underwater duration in days)."""
    peak = eq.cummax()
    dd = 1 - eq / peak
    under = dd > 0
    longest, run_start = pd.Timedelta(0), None
    for ts, u in under.items():
        if u and run_start is None:
            run_start = ts
        if not u and run_start is not None:
            longest = max(longest, ts - run_start); run_start = None
    if run_start is not None:
        longest = max(longest, eq.index[-1] - run_start)
    return float(dd.max()), float(longest / pd.Timedelta(days=1))


def psr(sr_per: float, n: int, skew: float, kurt: float, sr0: float = 0.0) -> float:
    """Probabilistic Sharpe ratio (per-period SR; kurt = raw kurtosis, 3 for normal)."""
    den = 1 - skew * sr_per + (kurt - 1) / 4 * sr_per ** 2
    if n < 3 or den <= 0:
        return float("nan")
    return float(sps.norm.cdf((sr_per - sr0) * np.sqrt(n - 1) / np.sqrt(den)))


def expected_max_sharpe(n_trials: int, sr_var: float) -> float:
    """E[max of N iid SR estimates under H0 (mean 0)] (per-period units); = 0 for N=1."""
    if n_trials <= 1 or sr_var <= 0:
        return 0.0
    g = EULER
    return float(np.sqrt(sr_var) * ((1 - g) * sps.norm.ppf(1 - 1 / n_trials) + g * sps.norm.ppf(1 - 1 / (n_trials * np.e))))


def deflated_sharpe(r: np.ndarray, n_trials: int, sr_var: Optional[float] = None) -> Dict[str, float]:
    n = len(r)
    sd = np.std(r, ddof=1)
    sr_per = float(np.mean(r) / sd) if sd > 0 else 0.0
    sk = float(sps.skew(r)); ku = float(sps.kurtosis(r, fisher=False))
    if sr_var is None or not np.isfinite(sr_var) or sr_var <= 0:
        sr_var = 1.0 / max(n - 1, 1)     # SE^2 of a per-period SR under H0 (ASSUMPTION fallback)
    sr0 = expected_max_sharpe(n_trials, sr_var)
    return dict(sr_per_period=sr_per, psr0=psr(sr_per, n, sk, ku, 0.0), sr0_per_period=sr0,
                dsr=psr(sr_per, n, sk, ku, sr0), n_trials=int(n_trials), skew=sk, kurtosis=ku)


def _block_idx(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, nb)
    return ((starts[:, None] + np.arange(block)[None, :]) % n).ravel()[:n]


def block_bootstrap_ci(r: np.ndarray, ppy: float, n_boot: int = 1000, block: int = 20, seed: int = 0,
                       alpha: float = 0.05, r_ref: Optional[np.ndarray] = None) -> Dict[str, Tuple[float, float]]:
    """Circular block bootstrap percentile CIs for Sharpe and CAGR; if r_ref (benchmark) is given, also the PAIRED
    difference (strategy - benchmark) in Sharpe and CAGR using identical resampled indices."""
    rng = np.random.default_rng(seed)
    n = len(r)
    block = max(1, min(block, n))
    sh, cg, dsh, dcg = [], [], [], []
    for _ in range(n_boot):
        ix = _block_idx(n, block, rng)
        rb = r[ix]
        sh.append(sharpe(rb, ppy)); cg.append(np.prod(1 + rb) ** (ppy / n) - 1)
        if r_ref is not None:
            rr = r_ref[ix]
            dsh.append(sh[-1] - sharpe(rr, ppy)); dcg.append(cg[-1] - (np.prod(1 + rr) ** (ppy / n) - 1))
    q = [100 * alpha / 2, 100 * (1 - alpha / 2)]
    out = {"sharpe": tuple(np.percentile(sh, q)), "cagr": tuple(np.percentile(cg, q))}
    if r_ref is not None:
        out["sharpe_diff_vs_ref"] = tuple(np.percentile(dsh, q)); out["cagr_diff_vs_ref"] = tuple(np.percentile(dcg, q))
    return {k: (float(a), float(b)) for k, (a, b) in out.items()}


def vol_matched_weight(r_strat: np.ndarray, r_bh: np.ndarray, cap: float = 1.0) -> float:
    """Constant B&H weight w (rest cash) so that vol(w * r_bh) = vol(strategy); capped at 1 (no leverage)."""
    s, b = np.std(r_strat, ddof=1), np.std(r_bh, ddof=1)
    return float(min(cap, s / b)) if b > 0 else 0.0


def summarize(res, ppy: Optional[float] = None) -> Dict[str, float]:
    """Metrics from a BacktestResult (uses the after-tax liquidation value as the final equity point)."""
    eq = res.equity_net
    ppy = ppy or periods_per_year(eq.index)
    r = returns_from_equity(eq)
    years = (eq.index[-1] - eq.index[0]) / pd.Timedelta(days=365.25)
    mdd, mdd_days = max_drawdown(eq)
    cg = cagr_from_equity(eq)
    rt = res.round_trips
    pnl = rt["pnl"].values if len(rt) else np.array([])
    gp, gl = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    avg_eq = float(res.equity_nok.mean())
    out = dict(
        net_return=float(res.final_net_nok / res.initial_nok - 1), net_cagr=cg,
        gross_pretax_cagr=cagr_from_equity(pd.concat([res.equity_nok.iloc[:-1], pd.Series([res.final_gross_nok], [res.equity_nok.index[-1]])])),
        vol=float(np.std(r, ddof=1) * np.sqrt(ppy)), sharpe=sharpe(r, ppy), sortino=sortino(r, ppy),
        calmar=float(cg / mdd) if mdd > 0 else 0.0, max_drawdown=mdd, max_dd_duration_days=mdd_days,
        profit_factor=float(gp / gl) if gl > 0 else (float("inf") if gp > 0 else 0.0),
        expectancy_nok=float(pnl.mean()) if len(pnl) else 0.0, win_rate=float((pnl > 0).mean()) if len(pnl) else 0.0,
        n_round_trips=int(len(pnl)), trades_per_year=float(len(pnl) / years) if years > 0 else 0.0,
        exposure=float((res.weight > 1e-6).mean()), turnover_per_year=float(res.traded_notional_nok / avg_eq / years) if years > 0 else 0.0,
        fees_nok=float(res.fees_nok), latent_tax_nok=float(res.latent_tax_nok), final_net_nok=float(res.final_net_nok),
        tax_paid_nok=float(res.tax_table[res.tax_table["paid_in"] != "latent"]["tax_nok"].sum()) if len(res.tax_table) else 0.0,
        n_obs=int(len(r)), ppy=float(ppy), sharpe_period=float(np.mean(r) / np.std(r, ddof=1)) if len(r) > 2 and np.std(r) > 0 else 0.0)
    return out


def cash_equity(index: pd.DatetimeIndex, capital: float) -> pd.Series:
    return pd.Series(float(capital), index)
