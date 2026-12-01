"""Global (matrix-level) multiple-testing statistics for the mass search.

All inputs are T x N matrices of DAILY NET simple returns (columns = every configuration ever evaluated).
Claim tags: [PROOF] = holds mathematically under the stated model; [EMPIRICAL]; [ASSUMPTION].

Contents
  sharpe / moments / psr / expected_max_sharpe / dsr           Bailey & Lopez de Prado (2012, 2014) [PROOF under iid-ish returns]
  effective_n_*                                                ONC-lite (k-means + silhouette on the correlation embedding),
                                                               eigenvalue participation ratio
  pbo_cscv                                                     Probability of Backtest Overfitting, S=16 combinatorial splits
  stationary_bootstrap_counts, rc_spa                          White reality check and Hansen SPA (stationary bootstrap)
  min_track_record_length, haircut_sharpe                      MinTRL, Harvey-Liu style multiple-testing haircut
  null_calibration, null_rule_fpr                              best-of-N null distributions, DSR calibration, rule-level FPR
  global_analysis                                              applies the pre-declared decision rule of MASTER_search.md
"""
from __future__ import annotations

import itertools
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats as sps

EULER = 0.5772156649015329
PPY = 365.0


# ---------------------------------------------------------------------------------------------------------------------
# Sharpe, moments, PSR, expected max, DSR
# ---------------------------------------------------------------------------------------------------------------------
def _arr(R) -> np.ndarray:
    a = R.to_numpy(dtype=float) if isinstance(R, (pd.DataFrame, pd.Series)) else np.asarray(R, dtype=float)
    return a[:, None] if a.ndim == 1 else a


def moments(R, chunk: int = 2000) -> Dict[str, np.ndarray]:
    """Per-column mean, std (ddof=1), per-period Sharpe, skewness, raw kurtosis (3 = normal). Constant columns: sr=0, skew=0, kurt=3."""
    a = _arr(R)
    T, N = a.shape
    out = {k: np.empty(N) for k in ("mean", "std", "sr", "skew", "kurt")}
    for s in range(0, N, chunk):
        x = a[:, s:s + chunk]
        m = x.mean(0)
        d = x - m
        v = (d ** 2).sum(0) / max(T - 1, 1)
        sd = np.sqrt(v)
        ok = sd > 1e-14
        sdp = np.where(ok, sd, 1.0)
        sr = np.where(ok, m / sdp, 0.0)
        m2 = (d ** 2).mean(0); m3 = (d ** 3).mean(0); m4 = (d ** 4).mean(0)
        m2p = np.where(m2 > 1e-300, m2, 1.0)
        sk = np.where(ok, m3 / m2p ** 1.5, 0.0)
        ku = np.where(ok, m4 / m2p ** 2, 3.0)
        out["mean"][s:s + chunk] = m; out["std"][s:s + chunk] = sd; out["sr"][s:s + chunk] = sr
        out["skew"][s:s + chunk] = sk; out["kurt"][s:s + chunk] = ku
    return out


def sharpe_ann(R, ppy: float = PPY) -> np.ndarray:
    """Annualised Sharpe (rf=0): mean/std(ddof=1)*sqrt(ppy); 0 for constant columns."""
    return moments(R)["sr"] * np.sqrt(ppy)


def psr_vec(sr: np.ndarray, T: int, skew: np.ndarray, kurt: np.ndarray, sr0: float | np.ndarray = 0.0) -> np.ndarray:
    """Probabilistic Sharpe ratio P(true SR > sr0) [PROOF, Bailey-LdP 2012]; per-period units, kurt raw. NaN where undefined."""
    den = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2
    z = np.where(den > 0, (sr - sr0) * np.sqrt(max(T - 1, 1)) / np.sqrt(np.where(den > 0, den, 1.0)), np.nan)
    return sps.norm.cdf(z)


def expected_max_sharpe(n: float, sr_var: float) -> float:
    """E[max of n iid N(0, sr_var) Sharpe estimates] (per-period units) [PROOF, Bailey-LdP 2014, eq. via Euler-Mascheroni]."""
    if n <= 1 or sr_var <= 0:
        return 0.0
    return float(np.sqrt(sr_var) * ((1 - EULER) * sps.norm.ppf(1 - 1.0 / n) + EULER * sps.norm.ppf(1 - 1.0 / (n * np.e))))


def dsr_vec(mom: Dict[str, np.ndarray], T: int, n_trials: float, sr_var: float) -> np.ndarray:
    """Deflated Sharpe ratio of every column: PSR against SR0 = E[max SR] of n_trials (NaN -> 0, i.e. fail)."""
    sr0 = expected_max_sharpe(n_trials, sr_var)
    d = psr_vec(mom["sr"], T, mom["skew"], mom["kurt"], sr0)
    return np.nan_to_num(d, nan=0.0)


def min_track_record_length(sr: np.ndarray, skew: np.ndarray, kurt: np.ndarray, sr0: float = 0.0, alpha: float = 0.05) -> np.ndarray:
    """MinTRL in PERIODS (days): observations needed for PSR(sr0) >= 1-alpha [PROOF, Bailey-LdP 2012]; inf when sr <= sr0."""
    z = sps.norm.ppf(1 - alpha)
    num = 1 - skew * sr + (kurt - 1) / 4 * sr ** 2
    with np.errstate(divide="ignore", invalid="ignore"):
        out = 1 + num * (z / (sr - sr0)) ** 2
    return np.where(sr > sr0, out, np.inf)


def haircut_sharpe(sr_ann: np.ndarray, T: int, n_tests: float, method: str = "bonferroni", ppy: float = PPY) -> np.ndarray:
    """Harvey-Liu style haircut annualised Sharpe: t = SR_per*sqrt(T), two-sided p, adjusted for n_tests (Bonferroni | holm | bhy),
    haircut SR = SR_ann * t_adj/t (0 when p_adj = 1) [ASSUMPTION: iid normal returns]."""
    sr = np.asarray(sr_ann, float)
    t = sr / np.sqrt(ppy) * np.sqrt(T)
    p = 2 * (1 - sps.norm.cdf(np.abs(t)))
    n = max(float(n_tests), 1.0)
    if method == "bonferroni":
        padj = np.minimum(1.0, p * n)
    elif method in ("holm", "bhy"):
        # applied to the observed vector, with n_tests >= len(sr) as the total number of tests (unobserved ones assumed p=1)
        order = np.argsort(p)
        ps = p[order]; m = int(round(n)); k = np.arange(1, len(ps) + 1)
        if method == "holm":
            adj = np.minimum(1.0, np.maximum.accumulate((m - k + 1) * ps))
        else:
            c = np.sum(1.0 / np.arange(1, m + 1))
            adj = np.minimum(1.0, (m * c / k) * ps)
            adj = np.minimum.accumulate(adj[::-1])[::-1]
        padj = np.empty_like(p); padj[order] = adj
    else:
        raise ValueError(method)
    tadj = np.where(padj < 1, sps.norm.ppf(1 - np.clip(padj, 1e-300, 1) / 2), 0.0)
    return np.sign(sr) * np.where(np.abs(t) > 1e-12, np.abs(sr) * tadj / np.maximum(np.abs(t), 1e-12), 0.0)


# ---------------------------------------------------------------------------------------------------------------------
# effective number of independent trials
# ---------------------------------------------------------------------------------------------------------------------
def _standardize(R) -> tuple[np.ndarray, np.ndarray]:
    """Columns centred and scaled to unit norm (so dot product = Pearson correlation). Returns (X, nonconstant_mask)."""
    a = _arr(R)
    a = a - a.mean(0)
    nrm = np.sqrt((a ** 2).sum(0))
    ok = nrm > 1e-12
    X = a[:, ok] / nrm[ok]
    return X, ok


def effective_n_eigen(R) -> float:
    """Participation ratio (sum lambda)^2 / sum lambda^2 of the correlation matrix of the non-constant columns (+1 for the
    flat/constant group if any). Via the T x T Gram matrix (no N x N matrix). [ASSUMPTION: a rough lower bound for the
    number of independent trials; it counts a common factor as one trial, which understates idiosyncratic trials]"""
    X, ok = _standardize(R)
    flat = int((~ok).any())
    if X.shape[1] == 0:
        return float(max(flat, 1))
    G = X @ X.T
    lam = np.clip(np.linalg.eigvalsh(G), 0, None)
    return float(lam.sum() ** 2 / (lam ** 2).sum()) + flat


def _embedding(X: np.ndarray, dim: int, seed: int = 0) -> np.ndarray:
    """Coordinates of the (unit-norm) columns of X in the top `dim` eigen-directions of X X^T, re-normalised to unit length
    (squared Euclidean distance ~ 2(1-rho))."""
    T, M = X.shape
    G = X @ X.T
    w, U = np.linalg.eigh(G)
    U = U[:, ::-1][:, :min(dim, T)]
    Z = (U.T @ X).T
    nz = np.linalg.norm(Z, axis=1, keepdims=True)
    return Z / np.where(nz > 1e-12, nz, 1.0)


def effective_n_onc(R, max_k: int = 600, dim: int = 100, sil_sample: int = 2000, min_silhouette: float = 0.15,
                    seed: int = 0, k_grid: Optional[Sequence[int]] = None) -> Dict[str, Any]:
    """ONC-lite: k-means on the correlation-distance embedding, k picked by maximal mean silhouette on a (seeded) sample,
    no recursive re-clustering. Constant (flat) columns form one extra cluster. If the best silhouette is below
    `min_silhouette` there is no usable cluster structure and every non-constant column is its own trial (n_eff = M, conservative).
    Returns dict(n_eff, k, silhouette, labels (len N, flat = k), method)."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    a = _arr(R)
    N = a.shape[1]
    X, ok = _standardize(a)
    M = X.shape[1]
    labels = np.full(N, -1, dtype=int)
    flat = int((~ok).any())
    if M < 4:
        labels[ok] = np.arange(M)
        if flat:
            labels[~ok] = M
        return dict(n_eff=float(M + flat), k=int(M), silhouette=float("nan"), labels=labels, method="trivial")
    Z = _embedding(X, dim, seed)
    rng = np.random.default_rng(seed)
    sub = np.arange(M) if M <= sil_sample else np.sort(rng.choice(M, sil_sample, replace=False))
    kmax = min(max_k, M - 1)
    if k_grid is None:
        base = [2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96, 128, 160, 192, 256, 320, 384, 448, 512, 600]
        k_grid = [k for k in base if k <= kmax]
    best = (-2.0, None, None)
    for k in k_grid:
        km = KMeans(n_clusters=k, n_init=2, random_state=seed, max_iter=100).fit(Z)
        lab = km.labels_
        s_lab = lab[sub]
        if len(np.unique(s_lab)) < 2:
            continue
        sil = float(silhouette_score(Z[sub], s_lab))
        if sil > best[0] + 1e-9:
            best = (sil, k, lab)
    sil, k, lab = best
    if k is None or sil < min_silhouette:
        labels[ok] = np.arange(M)
        if flat:
            labels[~ok] = M
        return dict(n_eff=float(M + flat), k=int(M), silhouette=float(sil), labels=labels, method="no_structure_fallback_raw")
    labels[ok] = lab
    k_eff = len(np.unique(lab))
    if flat:
        labels[~ok] = k_eff
    return dict(n_eff=float(k_eff + flat), k=int(k_eff), silhouette=float(sil), labels=labels, method="onc_lite")


# ---------------------------------------------------------------------------------------------------------------------
# PBO via CSCV
# ---------------------------------------------------------------------------------------------------------------------
def pbo_cscv(R, S: int = 16, max_cols: int = 20000, seed: int = 0, chunk: int = 256, max_combos: Optional[int] = None) -> Dict[str, Any]:
    """Probability of Backtest Overfitting (Bailey, Borwein, Lopez de Prado, Zhu) by combinatorially symmetric cross-validation.

    The T rows are cut into S contiguous blocks; for each of the C(S, S/2) choices of S/2 blocks as in-sample (IS) the config
    with the highest IS Sharpe is found and its relative OOS rank omega = rank/(N+1) (average rank for ties; 1 = worst) gives
    the logit lambda = ln(omega/(1-omega)). PBO = P(lambda <= 0). Implementation uses per-block sufficient statistics
    (sum r, sum r^2), so cost is O(C * N). If N > max_cols a seeded random subsample of columns is used (DOCUMENTED: PBO on a
    subsample is an estimate of the same quantity on a smaller trial set; it is biased slightly downward because there are
    fewer chances to overfit). `max_combos` (default None = all) may subsample splits (seeded)."""
    a = _arr(R)
    T, N = a.shape
    if S % 2 or S < 4 or T < S * 2:
        raise ValueError("need even S >= 4 and T >= 2S")
    rng = np.random.default_rng(seed)
    cols = np.arange(N)
    subsampled = False
    if N > max_cols:
        cols = np.sort(rng.choice(N, max_cols, replace=False)); subsampled = True
    x = a[:, cols]
    n = x.shape[1]
    edges = np.linspace(0, T, S + 1).astype(int)
    S1 = np.stack([x[edges[i]:edges[i + 1]].sum(0) for i in range(S)])
    S2 = np.stack([(x[edges[i]:edges[i + 1]] ** 2).sum(0) for i in range(S)])
    cnt = np.diff(edges).astype(float)
    combos = np.array(list(itertools.combinations(range(S), S // 2)))
    if max_combos is not None and len(combos) > max_combos:
        combos = combos[np.sort(rng.choice(len(combos), max_combos, replace=False))]
    Cn = len(combos)
    Mis = np.zeros((Cn, S)); Mis[np.arange(Cn)[:, None], combos] = 1.0
    Moos = 1.0 - Mis
    n_is = Mis @ cnt; n_oos = Moos @ cnt
    lam = np.empty(Cn); deg_is = np.empty(Cn); deg_oos = np.empty(Cn)

    def sr_of(M, ncount, s):
        sm = M[s:s + chunk] @ S1; sq = M[s:s + chunk] @ S2
        nn = ncount[s:s + chunk, None]
        mu = sm / nn; var = np.maximum(sq / nn - mu ** 2, 0.0)
        sd = np.sqrt(var)
        return np.where(sd > 1e-14, mu / np.where(sd > 1e-14, sd, 1.0), 0.0)

    for s in range(0, Cn, chunk):
        sr_is = sr_of(Mis, n_is, s); sr_oos = sr_of(Moos, n_oos, s)
        best = sr_is.argmax(1)
        r = np.arange(len(best))
        b_oos = sr_oos[r, best]
        less = (sr_oos < b_oos[:, None]).sum(1); eq = (sr_oos == b_oos[:, None]).sum(1)
        rank = less + (eq + 1) / 2.0
        omega = rank / (n + 1.0)
        lam[s:s + len(best)] = np.log(omega / (1 - omega))
        deg_is[s:s + len(best)] = sr_is[r, best]; deg_oos[s:s + len(best)] = b_oos
    return dict(pbo=float(np.mean(lam <= 0)), n_combos=int(Cn), n_used=int(n), n_total=int(N), subsampled=subsampled, S=int(S),
                logit_median=float(np.median(lam)), prob_oos_loss=float(np.mean(deg_oos < 0)),
                mean_is_sr_best=float(deg_is.mean() * np.sqrt(PPY)), mean_oos_sr_of_is_best=float(deg_oos.mean() * np.sqrt(PPY)))


# ---------------------------------------------------------------------------------------------------------------------
# stationary bootstrap, White reality check, Hansen SPA
# ---------------------------------------------------------------------------------------------------------------------
def stationary_bootstrap_counts(T: int, B: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """(B,T) matrix whose row b holds (count of each time index in the Politis-Romano stationary-bootstrap resample b)/T.
    Then resampled means of columns of D are counts @ D."""
    p = 1.0 / max(mean_block, 1.0)
    new = rng.random((B, T)) < p
    new[:, 0] = True
    starts = rng.integers(0, T, (B, T))
    pos = np.arange(T)[None, :]
    last = np.maximum.accumulate(np.where(new, pos, 0), axis=1)
    base = np.take_along_axis(starts, last, axis=1)
    idx = (base + (pos - last)) % T
    flat = (np.arange(B)[:, None] * T + idx).ravel()
    return np.bincount(flat, minlength=B * T).reshape(B, T).astype(float) / T


def stationary_bootstrap_p(d: np.ndarray, B: int = 2000, mean_block: float = 10, seed: int = 0) -> float:
    """One-sided p-value for mean(d) > 0 (recentred stationary bootstrap of the mean)."""
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    C = stationary_bootstrap_counts(len(d), B, mean_block, rng)
    mb = C @ d
    obs = d.mean()
    return float((np.sum(mb - obs >= obs) + 1) / (B + 1))


def rc_spa(D, B: int = 2000, mean_block: float = 10, seed: int = 0, chunk: int = 4000) -> Dict[str, float]:
    """White reality check and Hansen SPA for H0: max_k E[d_k] <= 0, where D (T x N) holds loss differentials
    d_kt = r_kt - benchmark_kt (positive = config beats its benchmark).
      RC  (White 2000)  : V = max_k sqrt(T) dbar_k, null from max_k sqrt(T)(dbar*_k - dbar_k).
      SPA (Hansen 2005) : studentised T = max(max_k sqrt(T) dbar_k/omega_k, 0); omega_k = bootstrap std of sqrt(T) dbar*_k;
                          null recentred with g(dbar_k) in {lower: min(dbar,0), consistent: dbar*1{t_k <= -sqrt(2 ln ln T)}, upper: 0}.
    p-values use (#{null >= observed} + 1)/(B + 1). [PROOF of validity is asymptotic; ASSUMPTION: stationary, weakly dependent]"""
    D = _arr(D)
    T, N = D.shape
    rng = np.random.default_rng(seed)
    C = stationary_bootstrap_counts(T, B, mean_block, rng)
    dbar = D.mean(0)
    thr = -np.sqrt(2.0 * np.log(np.log(max(T, 3))))
    rc_null = np.full(B, -np.inf); sp_l = np.zeros(B); sp_c = np.zeros(B); sp_u = np.zeros(B)
    rc_obs = -np.inf; t_obs = -np.inf
    sq = np.sqrt(T)
    for s in range(0, N, chunk):
        Dk = D[:, s:s + chunk]
        Mb = C @ Dk
        db = dbar[s:s + chunk]
        omega = sq * Mb.std(axis=0, ddof=1)
        live = omega > 1e-12
        omega_s = np.where(live, omega, np.inf)            # constant/zero columns contribute t = 0
        tk = sq * db / omega_s
        cen = Mb - db[None, :]
        rc_obs = max(rc_obs, float((sq * db).max()))
        t_obs = max(t_obs, float(tk.max()))
        rc_null = np.maximum(rc_null, sq * cen.max(axis=1))
        mu_l = np.minimum(db, 0.0)
        mu_c = np.where(tk <= thr, db, 0.0)
        for arr, mu in ((sp_l, mu_l), (sp_c, mu_c), (sp_u, 0.0 * db)):
            z = sq * (cen + mu[None, :]) / omega_s[None, :]
            np.maximum(arr, z.max(axis=1), out=arr)
    t_spa = max(t_obs, 0.0)
    p = lambda null, obs: float((np.sum(null >= obs) + 1) / (B + 1))
    return dict(rc_stat=float(rc_obs), rc_p=p(rc_null, rc_obs), spa_stat=float(t_spa),
                spa_p_lower=p(np.maximum(sp_l, 0), t_spa), spa_p_consistent=p(np.maximum(sp_c, 0), t_spa),
                spa_p_upper=p(np.maximum(sp_u, 0), t_spa), B=int(B), mean_block=float(mean_block), n=int(N), T=int(T))


# ---------------------------------------------------------------------------------------------------------------------
# benchmarks
# ---------------------------------------------------------------------------------------------------------------------
def vol_matched_benchmark(R, bench: np.ndarray, cost_per_side: float):
    """For each column k: w_k = min(1, std(r_k)/std(bench)); benchmark return w_k*bench_t, one entry cost w_k*c on day 1
    (BTC held, rest cash at 0). Returns (VM (T,N), w (N,))."""
    a = _arr(R)
    b = np.asarray(bench, float)
    sb = b.std(ddof=1)
    w = np.minimum(1.0, a.std(axis=0, ddof=1) / sb) if sb > 0 else np.zeros(a.shape[1])
    VM = b[:, None] * w[None, :]
    VM[0, :] -= w * cost_per_side
    return VM, w


# ---------------------------------------------------------------------------------------------------------------------
# global analysis = application of the pre-declared decision rule
# ---------------------------------------------------------------------------------------------------------------------
def global_analysis(R: pd.DataFrame, bench: pd.Series, rule: Dict[str, Any], family_of: Optional[Sequence[str]] = None,
                    n_extra_raw: int = 0, n_extra_eff: Optional[int] = None, seed: int = 0, B: Optional[int] = None,
                    cost_per_side: Optional[float] = None, onc_kwargs: Optional[dict] = None,
                    pbo_max_cols: Optional[int] = None) -> Dict[str, Any]:
    """Apply MASTER_search.md section 6 to the full matrix R (T x N, net returns) with BTC benchmark returns `bench` (same index).
    n_extra_raw / n_extra_eff: configurations that only existed in earlier versions (amendment penalty, added to N_raw / N_eff)."""
    ppy = float(rule.get("periods_per_year", PPY))
    c = float(rule["cost_per_side"] if cost_per_side is None else cost_per_side)
    T, N = R.shape
    ids = list(R.columns)
    if not R.index.equals(bench.index):
        raise ValueError("bench must share the index of R")
    mom = moments(R)
    sr_ann = mom["sr"] * np.sqrt(ppy)
    V = float(np.var(mom["sr"], ddof=1)) if N > 1 else 1.0 / max(T - 1, 1)
    onc = effective_n_onc(R, seed=seed, **(onc_kwargs or {}))
    n_eff_eig = effective_n_eigen(R)
    n_raw = N + int(n_extra_raw)
    n_eff = onc["n_eff"] + (int(n_extra_raw) if n_extra_eff is None else int(n_extra_eff))
    dsr_eff = dsr_vec(mom, T, n_eff, V)
    dsr_raw = dsr_vec(mom, T, n_raw, V)
    psr0 = np.nan_to_num(psr_vec(mom["sr"], T, mom["skew"], mom["kurt"], 0.0), nan=0.0)
    VM, w = vol_matched_benchmark(R, bench.to_numpy(), c)
    sr_vm = sharpe_ann(VM, ppy)
    beat_vm = sr_ann > sr_vm
    D = R.to_numpy() - VM
    nb = int(B if B is not None else rule["bootstrap_B"])
    tests = rc_spa(D, B=nb, mean_block=rule["bootstrap_mean_block"], seed=seed)
    pbo = pbo_cscv(R, S=int(rule["pbo_partitions"]), max_cols=int(pbo_max_cols or rule["pbo_max_columns"]), seed=seed)
    sr_bh = float(sharpe_ann(bench.to_numpy(), ppy)[0])
    thr = float(rule["dsr_threshold"])
    cond_dsr = (dsr_eff > thr) & (dsr_raw > thr)
    cond_pbo = pbo["pbo"] < float(rule["pbo_max"])
    alpha = float(rule["spa_alpha"])
    cond_tests = (tests["spa_p_consistent"] < alpha) and (tests["rc_p"] < alpha)
    cand = cond_dsr & beat_vm & bool(cond_pbo) & bool(cond_tests)
    tbl = pd.DataFrame(dict(sr_ann=sr_ann, mean_ann=mom["mean"] * ppy, vol_ann=mom["std"] * np.sqrt(ppy), skew=mom["skew"],
                            kurt=mom["kurt"], psr0=psr0, dsr_eff=dsr_eff, dsr_raw=dsr_raw, vm_weight=w, sr_vm_bh=sr_vm,
                            beats_vm=beat_vm, cluster=onc["labels"],
                            min_trl_days=min_track_record_length(mom["sr"], mom["skew"], mom["kurt"], 0.0),
                            haircut_sr_bonf_raw=haircut_sharpe(sr_ann, T, n_raw, "bonferroni", ppy),
                            candidate=cand), index=ids)
    if family_of is not None:
        tbl.insert(0, "family", list(family_of))
    ranked = tbl[tbl.candidate].sort_values(["dsr_eff", "sr_ann"], ascending=False)
    finalists: List[str] = []
    seen = set()
    for cid, row in ranked.iterrows():
        if rule.get("one_finalist_per_cluster", True) and row["cluster"] in seen:
            continue
        seen.add(row["cluster"]); finalists.append(cid)
        if len(finalists) >= int(rule["max_finalists"]):
            break
    return dict(
        T=int(T), N=int(N), N_raw=int(n_raw), N_eff_onc=float(n_eff), N_eff_eigen=float(n_eff_eig), onc=dict(k=onc["k"], silhouette=onc["silhouette"], method=onc["method"]),
        sr_var_per_period=V, e_max_sr_eff_ann=expected_max_sharpe(n_eff, V) * np.sqrt(ppy), e_max_sr_raw_ann=expected_max_sharpe(n_raw, V) * np.sqrt(ppy),
        best_sr_ann=float(sr_ann.max()), best_sr_id=str(ids[int(sr_ann.argmax())]), sr_btc_bh_ann=sr_bh,
        pbo=pbo, tests=tests,
        checks=dict(n_dsr_pass=int(cond_dsr.sum()), n_beat_vm=int(beat_vm.sum()), pbo_ok=bool(cond_pbo), spa_rc_ok=bool(cond_tests),
                    n_candidates=int(cand.sum())),
        finalists=finalists, table=tbl, rule_applied={k: rule[k] for k in ("dsr_threshold", "pbo_max", "spa_alpha", "max_finalists")})


# ---------------------------------------------------------------------------------------------------------------------
# NULL calibration
# ---------------------------------------------------------------------------------------------------------------------
def simulate_noise(T: int, N: int, rng: np.random.Generator, kind: str = "iid", structure: str = "independent",
                   n_clusters: int = 10, rho_within: float = 0.9, rho_factor: float = 0.3, sigma: float = 0.02) -> np.ndarray:
    """Zero-mean noise strategies (T,N). kind 'iid' normal | 'garch' (GARCH(1,1) alpha=.1 beta=.88, t(5) innovations).
    structure: 'independent' | 'clones' (n_clusters groups, within-cluster correlation rho_within) | 'factor' (one common factor, rho_factor)."""
    def innov(shape):
        if kind == "iid":
            return rng.standard_normal(shape)
        if kind == "garch":
            z = rng.standard_t(5, shape) / np.sqrt(5 / 3)
            h = np.empty(shape); h[0] = 1.0
            om, al, be = 0.02, 0.10, 0.88
            e = np.empty(shape); e[0] = z[0]
            for t in range(1, shape[0]):
                h[t] = om + al * e[t - 1] ** 2 + be * h[t - 1]
                e[t] = z[t] * np.sqrt(h[t])
            return e / np.sqrt(om / (1 - al - be))
        raise ValueError(kind)
    E = innov((T, N))
    if structure == "independent":
        X = E
    elif structure == "clones":
        K = min(n_clusters, N)
        G = innov((T, K))
        lab = np.arange(N) % K
        X = np.sqrt(rho_within) * G[:, lab] + np.sqrt(1 - rho_within) * E
    elif structure == "factor":
        f = innov((T, 1))
        X = np.sqrt(rho_factor) * f + np.sqrt(1 - rho_factor) * E
    else:
        raise ValueError(structure)
    return sigma * X


def null_calibration(N: int, T: int, n_rep: int = 200, kind: str = "iid", structure: str = "independent", n_clusters: int = 10,
                     seed: int = 0, estimate_neff: bool = False, levels: Sequence[float] = (0.5, 0.9, 0.95, 0.99),
                     ppy: float = PPY) -> Dict[str, Any]:
    """Generate `n_rep` panels of N zero-edge noise strategies and measure
      * the distribution of the best-of-N annualised Sharpe vs the theoretical E[max] (per rep, from the cross-sectional variance),
      * the uniformity of PSR(0) for ONE pre-specified config (column 0; exactly U(0,1) under iid normal [PROOF]),
      * the false-positive rate P(statistic of the BEST config > level) for naive PSR(0), DSR with raw N, DSR with oracle N_eff
        (true number of independent groups) and (optionally) DSR with the ONC-estimated N_eff.
    DSR of the best-of-N is NOT uniform: it is conservative (FPR below nominal) because the selected maximum is compared with its expected
    value and the null spread of a maximum is smaller than that of a single estimate. Both facts are reported, not assumed."""
    rng = np.random.default_rng(seed)
    n_true = {"independent": N, "clones": min(n_clusters, N), "factor": N}[structure]
    best_sr, emax_theory = np.empty(n_rep), np.empty(n_rep)
    psr_one = np.empty(n_rep); psr_best = np.empty(n_rep); dsr_raw = np.empty(n_rep); dsr_orc = np.empty(n_rep); dsr_onc = np.full(n_rep, np.nan)
    neff_est = np.full(n_rep, np.nan)
    for i in range(n_rep):
        X = simulate_noise(T, N, rng, kind, structure, n_clusters)
        m = moments(X)
        V = float(np.var(m["sr"], ddof=1))
        b = int(m["sr"].argmax())
        best_sr[i] = m["sr"][b] * np.sqrt(ppy)
        emax_theory[i] = expected_max_sharpe(N, V) * np.sqrt(ppy)
        p0 = psr_vec(m["sr"], T, m["skew"], m["kurt"], 0.0)
        psr_one[i] = p0[0]; psr_best[i] = p0[b]
        dsr_raw[i] = dsr_vec(m, T, N, V)[b]
        dsr_orc[i] = dsr_vec(m, T, n_true, V)[b]
        if estimate_neff:
            ne = effective_n_onc(X, seed=seed + i)["n_eff"]
            neff_est[i] = ne
            dsr_onc[i] = dsr_vec(m, T, ne, V)[b]
    fpr = lambda x: {f"{l:g}": float(np.nanmean(x > l)) for l in levels}
    out = dict(N=N, T=T, n_rep=n_rep, kind=kind, structure=structure, n_true_independent=int(n_true),
               best_sr_ann_quantiles={str(q): float(np.quantile(best_sr, q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
               best_sr_ann_mean=float(best_sr.mean()), e_max_sr_ann_theory_mean=float(emax_theory.mean()),
               single_config_psr0_ks_pvalue=float(sps.kstest(psr_one, "uniform").pvalue),
               fpr_single_config_psr0=fpr(psr_one), fpr_best_psr0_naive=fpr(psr_best), fpr_best_dsr_raw_N=fpr(dsr_raw),
               fpr_best_dsr_oracle_neff=fpr(dsr_orc), nominal={f"{l:g}": float(1 - l) for l in levels})
    if estimate_neff:
        out["fpr_best_dsr_onc_neff"] = fpr(dsr_onc); out["neff_onc_mean"] = float(np.nanmean(neff_est))
    return out


def null_rule_fpr(N: int, T: int, rule: Dict[str, Any], n_rep: int = 20, kind: str = "iid", seed: int = 0, B: int = 200,
                  btc_vol: float = 0.035, btc_drift: float = 0.0) -> Dict[str, Any]:
    """Family-wise false-positive rate of the WHOLE decision rule on pure-noise matrices (zero-edge strategies, a noise 'BTC')."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2018-01-01", periods=T, freq="1D", tz="UTC")
    hits = 0; min_p = []; pbo_l = []
    for i in range(n_rep):
        X = simulate_noise(T, N, rng, kind)
        bench = pd.Series(btc_drift + btc_vol * rng.standard_normal(T), index=idx)
        res = global_analysis(pd.DataFrame(X, index=idx, columns=[f"n{j}" for j in range(N)]), bench, rule, seed=seed + i, B=B)
        hits += int(len(res["finalists"]) > 0); min_p.append(res["tests"]["spa_p_consistent"]); pbo_l.append(res["pbo"]["pbo"])
    return dict(N=N, T=T, n_rep=n_rep, kind=kind, rule_fpr=hits / n_rep, spa_p_mean=float(np.mean(min_p)), pbo_mean=float(np.mean(pbo_l)))
