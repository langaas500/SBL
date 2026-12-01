import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from cre import stats as S0
from cre.search import stats_global as G
from cre.search.base import load_decision_rule, search_calendar

RULE = load_decision_rule()
T = 2191


def noise(n, T=T, seed=0, sigma=0.02):
    return sigma * np.random.default_rng(seed).standard_normal((T, n))


def test_moments_and_sharpe_match_reference():
    x = np.random.default_rng(1).standard_t(5, (800, 6)) * 0.01 + 0.0003
    m = G.moments(x)
    for j in range(6):
        assert m["sr"][j] == pytest.approx(x[:, j].mean() / x[:, j].std(ddof=1))
        assert m["skew"][j] == pytest.approx(sps.skew(x[:, j]))
        assert m["kurt"][j] == pytest.approx(sps.kurtosis(x[:, j], fisher=False))
    assert G.sharpe_ann(x[:, 0])[0] == pytest.approx(S0.sharpe(x[:, 0], 365.0))
    c = np.zeros((100, 2)); c[:, 1] = 0.001
    mc = G.moments(c)
    assert mc["sr"].tolist() == [0.0, 0.0] and np.isfinite(mc["kurt"]).all()      # constant columns are safe


def test_psr_dsr_expected_max_agree_with_core_stats():
    r = np.random.default_rng(2).normal(0.001, 0.01, 1500)
    m = G.moments(r)
    assert G.psr_vec(m["sr"], 1500, m["skew"], m["kurt"], 0.0)[0] == pytest.approx(S0.deflated_sharpe(r, 1)["psr0"])
    for n in (2, 10, 1000, 100000):
        assert G.expected_max_sharpe(n, 0.01) == pytest.approx(S0.expected_max_sharpe(n, 0.01))
    d1 = G.dsr_vec(m, 1500, 1, 0.001)[0]; d100 = G.dsr_vec(m, 1500, 100, 0.001)[0]; d1e4 = G.dsr_vec(m, 1500, 10000, 0.001)[0]
    assert d1 == pytest.approx(G.psr_vec(m["sr"], 1500, m["skew"], m["kurt"], 0.0)[0])
    assert d1 > d100 > d1e4
    assert G.expected_max_sharpe(1, 0.5) == 0.0


def test_expected_max_matches_simulation():
    rng = np.random.default_rng(3)
    sim = rng.standard_normal((4000, 500)).max(axis=1).mean()          # E[max of 500 iid N(0,1)]
    assert G.expected_max_sharpe(500, 1.0) == pytest.approx(sim, rel=0.03)


def test_min_trl_and_haircut():
    sr = np.array([0.05, 0.1, -0.1]); sk = np.zeros(3); ku = np.full(3, 3.0)
    m = G.min_track_record_length(sr, sk, ku, 0.0, 0.05)
    assert m[1] < m[0] and np.isinf(m[2])
    assert m[0] == pytest.approx(1 + (1 + (3 - 1) / 4 * 0.05 ** 2) * (sps.norm.ppf(0.95) / 0.05) ** 2, rel=1e-9)
    h = G.haircut_sharpe(np.array([2.0, 1.0, 0.2]), T, 1000, "bonferroni")
    assert h[0] < 2.0 and h[0] > 0 and h[2] == 0.0                     # weak Sharpe is haircut to zero, strong one shrinks
    hh = G.haircut_sharpe(np.array([2.0, 1.0, 0.2]), T, 1000, "holm")
    assert h[0] - 1e-9 <= hh[0] <= 2.0                                  # Holm is never more severe than Bonferroni
    assert 0 < G.haircut_sharpe(np.array([2.0, 1.0, 0.2]), T, 3, "bhy")[0] <= 2.0


def test_effective_n_recovers_clone_clusters_and_falls_back_on_noise():
    rng = np.random.default_rng(4)
    X = G.simulate_noise(1500, 400, rng, structure="clones", n_clusters=8, rho_within=0.9)
    e = G.effective_n_onc(X)
    assert e["method"] == "onc_lite" and 6 <= e["n_eff"] <= 12
    assert G.effective_n_eigen(X) < 30
    Z = noise(150, T=1500, seed=5)
    z = G.effective_n_onc(Z)
    assert z["n_eff"] == 150 and z["method"] == "no_structure_fallback_raw"       # independent noise: every column counts
    assert G.effective_n_eigen(Z) > 80
    F = np.hstack([X, np.zeros((1500, 3))])                                        # flat columns form ONE extra cluster
    assert G.effective_n_onc(F)["n_eff"] == e["n_eff"] + 1
    assert len(e["labels"]) == 400


def test_pbo_noise_vs_planted_edge():
    X = noise(300, seed=6)
    p = G.pbo_cscv(X, S=16)
    assert p["n_combos"] == 12870 and 0.2 < p["pbo"] < 0.8 and not p["subsampled"]
    Y = X.copy(); Y[:, 11] += 0.02 * 0.15                                          # SR ~ 2.9 planted in config 11
    q = G.pbo_cscv(Y, S=16)
    assert q["pbo"] < 0.05 and q["mean_oos_sr_of_is_best"] > 1.0


def test_pbo_subsampling_is_documented_and_seeded():
    X = noise(500, T=640, seed=7)
    a = G.pbo_cscv(X, S=16, max_cols=100, seed=1); b = G.pbo_cscv(X, S=16, max_cols=100, seed=1)
    assert a["subsampled"] and a["n_used"] == 100 and a["n_total"] == 500 and a == b
    c = G.pbo_cscv(X, S=16, max_cols=100, seed=1, max_combos=500)
    assert c["n_combos"] == 500
    with pytest.raises(ValueError):
        G.pbo_cscv(X, S=15)


def test_stationary_bootstrap_counts_properties():
    rng = np.random.default_rng(8)
    C = G.stationary_bootstrap_counts(500, 300, 10, rng)
    assert C.shape == (300, 500) and np.allclose(C.sum(1), 1.0) and (C >= 0).all()
    # the mean of resampled means equals the sample mean (unbiased) and block structure induces autocorrelation-robust spread
    d = np.random.default_rng(9).normal(0, 1, 500)
    mb = C @ d
    assert abs(mb.mean() - d.mean()) < 0.02
    p = G.stationary_bootstrap_p(d + 0.3, B=500, seed=1)
    assert p < 0.01 and G.stationary_bootstrap_p(d * 0, B=200, seed=1) > 0.3


def test_rc_spa_detects_planted_edge_and_not_noise():
    D = noise(400, seed=10)
    r0 = G.rc_spa(D, B=500, seed=1)
    assert r0["rc_p"] > 0.05 and r0["spa_p_consistent"] > 0.05
    D2 = D.copy(); D2[:, 5] += 0.02 * 0.12                                          # SR ~ 2.3
    r1 = G.rc_spa(D2, B=500, seed=1)
    assert r1["rc_p"] < 0.01 and r1["spa_p_consistent"] < 0.01
    assert r1["spa_p_lower"] <= r1["spa_p_consistent"] <= r1["spa_p_upper"] + 1e-12
    # many bad alternatives must not wipe out the power of SPA (that is its advantage over RC)
    D3 = D2.copy(); D3[:, 100:300] -= 0.02 * 0.15
    r3 = G.rc_spa(D3, B=500, seed=1)
    assert r3["spa_p_consistent"] <= r3["rc_p"] + 1e-9
    # deterministic given the seed
    assert G.rc_spa(D2, B=200, seed=3) == G.rc_spa(D2, B=200, seed=3)


def test_rc_spa_size_under_null():
    rej = 0; reps = 60
    for s in range(reps):
        D = noise(100, T=800, seed=100 + s)
        rej += G.rc_spa(D, B=200, seed=s)["spa_p_consistent"] < 0.05
    assert rej / reps < 0.15            # nominal 5%, loose upper bound for 60 replications


def test_null_calibration_best_of_n_and_dsr():
    res = G.null_calibration(N=100, T=1000, n_rep=300, kind="iid", seed=1)
    assert res["single_config_psr0_ks_pvalue"] > 0.01                               # PSR(0) of ONE config is ~uniform [PROOF iid]
    assert res["fpr_best_psr0_naive"]["0.95"] > 0.8                                 # ignoring the search is hopeless
    assert res["fpr_best_dsr_raw_N"]["0.95"] <= 0.07                                # DSR calibrated (conservative) at nominal 5%
    assert res["best_sr_ann_mean"] == pytest.approx(res["e_max_sr_ann_theory_mean"], rel=0.15)
    # single-config FPR at nominal levels
    for lvl in ("0.9", "0.95", "0.99"):
        assert res["fpr_single_config_psr0"][lvl] == pytest.approx(res["nominal"][lvl], abs=0.04)


def test_null_calibration_garch_and_clones():
    g = G.null_calibration(N=60, T=1000, n_rep=80, kind="garch", seed=2)
    assert g["fpr_best_dsr_raw_N"]["0.95"] <= 0.15            # iid-based DSR is somewhat optimistic under GARCH; stays bounded
    c = G.null_calibration(N=60, T=1000, n_rep=25, kind="iid", structure="clones", n_clusters=10, seed=3, estimate_neff=True)
    assert c["n_true_independent"] == 10
    assert c["fpr_best_dsr_raw_N"]["0.95"] <= 0.06           # raw N is conservative when trials are clones
    assert c["fpr_best_dsr_oracle_neff"]["0.95"] <= 0.12     # oracle N_eff is close to nominal
    assert c["neff_onc_mean"] < 30


def test_global_analysis_planted_edge_found_noise_not():
    idx = search_calendar()
    rng = np.random.default_rng(11)
    bench = pd.Series(0.035 * rng.standard_normal(T), index=idx)
    X = noise(250, seed=12)
    cols = [f"c{i}" for i in range(250)]
    noise_only = G.global_analysis(pd.DataFrame(X, index=idx, columns=cols), bench, RULE, seed=1, B=300)
    assert noise_only["finalists"] == [] and noise_only["checks"]["n_dsr_pass"] == 0
    Y = X.copy(); Y[:, 7] += 0.02 * 3.0 / np.sqrt(365)                              # planted Sharpe ~ 3 on top of noise
    res = G.global_analysis(pd.DataFrame(Y, index=idx, columns=cols), bench, RULE, seed=1, B=300)
    assert res["finalists"] == ["c7"] and res["pbo"]["pbo"] < 0.5
    assert res["tests"]["spa_p_consistent"] < 0.05 and res["tests"]["rc_p"] < 0.05
    t = res["table"].loc["c7"]
    assert t.dsr_eff > 0.95 and t.dsr_raw > 0.95 and t.beats_vm
    # the amendment penalty makes the bar higher (extra trials)
    harsh = G.global_analysis(pd.DataFrame(Y, index=idx, columns=cols), bench, RULE, n_extra_raw=10**7, seed=1, B=300)
    assert harsh["N_raw"] == 250 + 10**7 and harsh["table"].loc["c7"].dsr_raw < t.dsr_raw


def test_global_analysis_requires_beating_vol_matched_benchmark():
    idx = search_calendar()
    rng = np.random.default_rng(13)
    bench = pd.Series(0.0035 + 0.02 * rng.standard_normal(T), index=idx)             # strongly trending benchmark (SR ~ 3.3)
    X = noise(100, seed=14)
    Y = X.copy(); Y[:, 0] += 0.02 * 1.5 / np.sqrt(365)                              # SR 1.5 edge, but worse than the benchmark's SR
    res = G.global_analysis(pd.DataFrame(Y, index=idx, columns=[f"c{i}" for i in range(100)]), bench, RULE, seed=1, B=200)
    assert bool(res["table"].loc["c0", "beats_vm"]) is False and res["finalists"] == []


def test_one_finalist_per_cluster_and_max_three():
    idx = search_calendar()
    rng = np.random.default_rng(15)
    bench = pd.Series(0.03 * rng.standard_normal(T), index=idx)
    base = 0.02 * rng.standard_normal((T, 5)) + 0.02 * 3.0 / np.sqrt(365)            # 5 strong independent edges
    clones = np.hstack([base[:, [0]] + 0.002 * rng.standard_normal((T, 4)), base[:, 1:]])      # 4 clones of edge 0 + 4 other edges
    X = np.hstack([clones, noise(60, seed=16)])
    res = G.global_analysis(pd.DataFrame(X, index=idx, columns=[f"c{i}" for i in range(X.shape[1])]), bench, RULE, seed=1, B=200)
    assert 1 <= len(res["finalists"]) <= 3
    clusters = res["table"].loc[res["finalists"], "cluster"].tolist()
    assert len(set(clusters)) == len(clusters)


def test_null_rule_fpr_is_small():
    out = G.null_rule_fpr(N=40, T=700, rule=RULE, n_rep=8, seed=5, B=100)
    assert out["rule_fpr"] <= 0.25            # nominal ~5% (very few replications here); documented in the report
