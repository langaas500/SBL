# MASTER_search: results of the mass hypothesis search

**Verdict:** NULL RESULT: zero finalists. No strategy survives the pre-declared rule (no configuration reaches DSR > 0.95 (best Sharpe 1.79 vs expected best-of-N under the null 11.90); SPA p = 0.508, RC p = 0.575 (need both < 0.05)). The TEST split is NOT opened.

Prereg sha256 `6fb8bf5dadc43c74f5c882c36bc6c1f5ee3ad18cc42155d0037ea18e680dd5bc` (first seen `6fb8bf5dadc43c74f5c882c36bc6c1f5ee3ad18cc42155d0037ea18e680dd5bc`); modified since first sight: **False**. Search rows <= 2023-12-31 only; analysis window 2018-01-01..2023-12-31. TEST not touched by the search.

## Families

| family | status | N configs | N ever | failed configs | seconds |
|---|---|---|---|---|---|
| trend | STORED | 9831 | 9831 | 0 |  |
| momentum_vol | STORED | 9072 | 9072 | 0 |  |
| mean_reversion | STORED | 13419 | 13419 | 1022 |  |
| vol_regime | STORED | 15094 | 15094 | 111 |  |
| derivs_signals | STORED | 8720 | 8720 | 25 |  |
| onchain_macro | STORED | 5540 | 5540 | 1 |  |
| cross_section | STORED | 12000 | 12000 | 0 |  |
| calendar_flow | STORED | 3411 | 3411 | 0 |  |
| ml_combo | STORED | 8748 | 8748 | 603 |  |
| allocation_overlays | STORED | 2003 | 2003 | 0 |  |

## Global statistics

* T = 2191 days. N (current matrix) = 87838; **N_raw = 87838**; **N_eff (ONC-lite) = 86077** (no_structure_fallback_raw, k=86076, silhouette 0.145); N_eff (eigenvalue participation ratio) = 10.9 (sensitivity).
* Cross-sectional variance of per-period Sharpe V = 2.040e-02. Expected best Sharpe under the null (annualised): N_raw 11.90, N_eff 11.89 [PROOF under iid]. Best observed net Sharpe: 1.79 (`trend:04278`).
* Benchmarks on the same window: BTC buy-and-hold Sharpe 0.63, CAGR 20.6%, max drawdown 81.2%; cash 0. The decision benchmark is vol-matched BTC buy-and-hold.
* **PBO (CSCV, S=16, 12870 splits, 20000/87838 columns, SUBSAMPLED) = 0.385**; mean IS Sharpe of IS-best 2.23 vs its OOS Sharpe 0.22; P(OOS loss) 0.36.
* White reality check p = 0.5747; Hansen SPA p (lower / consistent / upper) = 0.3613 / 0.5077 / 0.5887 (stationary bootstrap, mean block 10, B = 2000); null: no config beats its vol-matched buy-and-hold.

## Decision-rule funnel

| condition | result |
|---|---|
| configs with DSR(N_eff) > thr AND DSR(N_raw) > thr | 0 |
| configs with net Sharpe > vol-matched B&H | 17789 |
| PBO < 0.5 | True |
| SPA p < 0.05 and RC p < 0.05 | False |
| candidates (all conditions) | 0 |
| finalists (<= 3, one per cluster) | 0 |

**Zero finalists.** Under the pre-declared rule no configuration is distinguishable from the best result expected by chance among this many trials. This is a valid outcome, not a failure of the pipeline; it is not proof that no edge exists (low power against small edges).

## Per family

| family | N | best Sharpe | median Sharpe | best DSR (N_eff) | best DSR (N_raw) | beat vol-matched B&H | PBO within family |
|---|---|---|---|---|---|---|---|
| trend | 9831 | 1.79 | 0.47 | 0.000 | 0.000 | 3845 | 0.40 |
| momentum_vol | 9072 | 1.46 | 0.54 | 0.000 | 0.000 | 3542 | 0.70 |
| mean_reversion | 13419 | 0.87 | -0.48 | 0.000 | 0.000 | 45 | 0.36 |
| vol_regime | 15094 | 1.75 | 0.23 | 0.000 | 0.000 | 2926 | 0.39 |
| derivs_signals | 8720 | 1.43 | 0.10 | 0.000 | 0.000 | 1199 | 0.33 |
| onchain_macro | 5540 | 1.57 | 0.46 | 0.000 | 0.000 | 1770 | 0.45 |
| cross_section | 12000 | 1.54 | 0.35 | 0.000 | 0.000 | 3121 | 0.41 |
| calendar_flow | 3411 | 1.61 | -2.88 | 0.000 | 0.000 | 171 | 0.00 |
| ml_combo | 8748 | 1.32 | -0.08 | 0.000 | 0.000 | 400 | 0.36 |
| allocation_overlays | 2003 | 1.53 | 0.51 | 0.000 | 0.000 | 770 | 0.51 |

## Top 20 configurations by DSR (N_raw)

| config | family | Sharpe | DSR eff | DSR raw | vol-matched B&H Sharpe | haircut Sharpe (Bonferroni, N_raw) | MinTRL (days) |
|---|---|---|---|---|---|---|---|
| `calendar_flow:00042` | calendar_flow | -46.29 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01206` | calendar_flow | -46.29 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00048` | calendar_flow | -32.77 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01212` | calendar_flow | -32.77 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00210` | calendar_flow | -40.80 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01152` | calendar_flow | -41.31 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00049` | calendar_flow | -26.15 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01213` | calendar_flow | -26.15 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00211` | calendar_flow | -34.09 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00212` | calendar_flow | -36.62 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:00050` | calendar_flow | -28.87 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01214` | calendar_flow | -28.87 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `mean_reversion:05222` | mean_reversion | -2.29 | 0.000 | 0.000 | 0.62 | -1.27 | n/a |
| `mean_reversion:05225` | mean_reversion | -2.29 | 0.000 | 0.000 | 0.62 | -1.27 | n/a |
| `mean_reversion:08378` | mean_reversion | -1.40 | 0.000 | 0.000 | 0.62 | -0.00 | n/a |
| `mean_reversion:08381` | mean_reversion | -1.40 | 0.000 | 0.000 | 0.62 | -0.00 | n/a |
| `mean_reversion:11057` | mean_reversion | -3.18 | 0.000 | 0.000 | 0.62 | -2.53 | n/a |
| `mean_reversion:10364` | mean_reversion | -3.11 | 0.000 | 0.000 | 0.62 | -2.44 | n/a |
| `calendar_flow:00043` | calendar_flow | -39.43 | 0.000 | 0.000 | 0.62 | -inf | n/a |
| `calendar_flow:01207` | calendar_flow | -39.43 | 0.000 | 0.000 | 0.62 | -inf | n/a |

## Cost sensitivity (not used for decisions)

| cost multiplier | best Sharpe | best DSR (N_raw) | configs beating vol-matched B&H |
|---|---|---|---|
| x1 | 1.79 | 0.000 | 17789 |
| x0.5 | 1.80 | 0.000 | 23871 |
| x2 | 1.77 | 0.000 | 11060 |

## Null calibration (zero-edge strategies, same T)

Best-of-N Sharpe under the null, and false-positive rate FPR = P(statistic of the selected best config > level). A calibrated test has FPR at or below the nominal 1 - level.

* **iid_independent** (N=300, true independent 300, reps 200): best Sharpe mean 1.15 (theory E[max] 1.18); single pre-specified config PSR(0) uniformity KS p = 0.66; FPR at level 0.95: naive PSR(0) of the best 1.00, DSR(N_raw) 0.000, DSR(true N_eff) 0.000 (nominal 0.05).
* **garch_independent** (N=300, true independent 300, reps 100): best Sharpe mean 1.15 (theory E[max] 1.18); single pre-specified config PSR(0) uniformity KS p = 0.94; FPR at level 0.95: naive PSR(0) of the best 1.00, DSR(N_raw) 0.000, DSR(true N_eff) 0.000 (nominal 0.05).
* **iid_clones_k10** (N=300, true independent 10, reps 100): best Sharpe mean 0.87 (theory E[max] 1.09); single pre-specified config PSR(0) uniformity KS p = 0.42; FPR at level 0.95: naive PSR(0) of the best 0.80, DSR(N_raw) 0.000, DSR(true N_eff) 0.030, DSR(ONC N_eff, mean 10.0) 0.030 (nominal 0.05).
* **iid_factor_rho03** (N=300, true independent 300, reps 100): best Sharpe mean 0.97 (theory E[max] 0.99); single pre-specified config PSR(0) uniformity KS p = 0.43; FPR at level 0.95: naive PSR(0) of the best 0.87, DSR(N_raw) 0.010, DSR(true N_eff) 0.010 (nominal 0.05).
* Whole decision rule on pure noise (N=200, 10 replications, B=200): family-wise false-positive rate 0.00; mean SPA p 0.65; mean PBO 0.50.

## Caveats

* One historical path (2018-2023, two cycles); ex-post survivor assets; Binance USDT as a proxy for Firi; revised on-chain vintages; iid-based DSR/PSR are optimistic under volatility clustering (GARCH calibration above). [EMPIRICAL/ASSUMPTION]
* A null result is not proof of no edge: the rule has low power against small edges, and the cost model is a scenario (0.90% per side, market orders). [ASSUMPTION]
* Nothing was tuned after seeing results; any amendment is flagged above and counts as extra trials.

## Notes on the global statistics (read before the supplementary tables)

* **N_eff (ONC-lite) fell back to raw N.** The silhouette of the best k-means split was 0.145, below the rule's minimum 0.15, so the method returned `no_structure_fallback_raw` (N_eff = 86077, i.e. close to N_raw). This is the declared mechanical behaviour and is used for the decision. The eigenvalue participation ratio gives N_eff = 10.9 (sensitivity); with that N the expected best Sharpe under the null is still about 4.4 annualised (V unchanged), above the best observed 1.79, so the conclusion does not depend on the N_eff method. [EMPIRICAL]
* **V is inflated.** The declared V is the cross-sectional variance of ALL configs' Sharpe ratios, including cost-dominated hourly calendar_flow configs (Sharpe down to -83) and flat configs. This makes E[max Sharpe] = 11.90 (annualised), far above what any config here could reach, so DSR is 0 for all configs. Supplementary table A shows that even with robust V estimates (E[max] 2.7 to 6.3) no config exceeds DSR 0.95 (best 0.012). The rule was NOT changed; the null result is therefore not an artefact of the inflated V. [EMPIRICAL]
* **Independent confirmation by the tests that do not use V:** White RC p = 0.575 and Hansen SPA p = 0.508 (need < 0.05): after accounting for the whole search, nothing beats its vol-matched buy-and-hold. PBO = 0.385 (< 0.5, subsampled to 20000 of 87838 columns) but the IS-best has mean IS Sharpe 2.23 vs OOS 0.22, i.e. heavy selection decay. [EMPIRICAL]
* **Where the winners come from.** All top-10 configs are SOL (trend/Donchian/EWMAC/ATR channel, vol_regime Keltner). SOL has no data before 2020 (flat in 2018-19, Sharpe 0), and the edge is concentrated in 2020-21 (Sharpe ~2.6-3.0 vs BTC 1.59) and decays in 2022-23. This is survivor-asset selection (SOL, chosen ex post) in a bull run, which the prereg declares as an upward bias. Neighbouring parameters are fairly stable (median neighbour Sharpe 0.64-0.97, 85-100% positive) because they share the same asset exposure, so stability here reflects the asset, not an independent signal. [EMPIRICAL]
* **Verdict stands:** zero finalists, no TEST opening, no amendment, no rule change. Prereg sha256 unchanged since first sight.

## Supplementary analysis (post-run diagnostics; NOT used for the decision rule)

All figures below are computed from the stored matrices after the pre-declared analysis. They do not change the decision rule or the finalists.

### A. Why E[max Sharpe] is large (variance of the Sharpe cross-section)

* Annualised-Sharpe quantiles across all 87838 configs (min, 0.1%, 1%, 5%, 50%, 95%, 99%, 99.9%, max): -83.00, -36.54, -11.31, -2.91, 0.16, 0.95, 1.22, 1.50, 1.79.
* Cross-sectional sd of annualised Sharpe = 2.73; this V is the rule's input. It is inflated by cost-dominated hourly calendar_flow configs (Sharpe down to -83) and by flat/near-flat configs. [EMPIRICAL] Under the declared formula E[max] = 11.90 annualised, far above any observed Sharpe, so DSR is 0 for every config.
* Sensitivity (post-hoc, diagnostic only): recompute E[max] and the best config's DSR with V estimated robustly. This is NOT a relaxation of the rule; it checks whether the null result depends on the inflated V.

| V_estimate | sd_ann_sharpe | E_max_Sharpe_ann | best_DSR | n_DSR_gt_095 |
|---|---|---|---|---|
| declared (all configs) | 2.729 | 11.9 | 0.0 | 0 |
| excluding calendar_flow | 1.439 | 6.28 | 0.0 | 0 |
| central 98% of Sharpes | 1.374 | 5.99 | 0.0 | 0 |
| non-failed, family!=calendar_flow, |SR_ann|<4 | 0.775 | 3.38 | 0.0 | 0 |
| MAD-robust | 0.611 | 2.67 | 0.0119 | 0 |

Best config by Sharpe: `trend:04278` (Sharpe 1.79). [EMPIRICAL]

### B. Per-family best-of-family and family-level DSR

Family-level DSR = PSR of the family's best-Sharpe config against E[max SR] for (a) the family's own N_raw and own cross-sectional V, (b) the family's participation-ratio N_eff with own V, (c) the global N_raw and global V (this is what the rule uses). Best-of-family is chosen by net Sharpe.

| family | N | best_id | best_SR | N_eff_eig | V_own_sd_ann | Emax_own_N | DSR_own_N_own_V | DSR_own_Neff_own_V | DSR_global_N_global_V | PSR0 |
|---|---|---|---|---|---|---|---|---|---|---|
| trend | 9831 | trend:04278 | 1.79 | 7.9 | 1.36 | 5.26 | 0.0 | 0.31 | 0.0 | 1.0 |
| momentum_vol | 9072 | momentum_vol:06163 | 1.46 | 6.4 | 0.37 | 1.43 | 0.531 | 0.992 | 0.0 | 1.0 |
| mean_reversion | 13419 | mean_reversion:03895 | 0.87 | 11.9 | 2.74 | 10.77 | 0.0 | 0.0 | 0.0 | 0.999 |
| vol_regime | 15094 | vol_regime:08780 | 1.75 | 14.6 | 0.47 | 1.85 | 0.395 | 0.992 | 0.0 | 1.0 |
| derivs_signals | 8720 | derivs_signals:02978 | 1.43 | 14.1 | 0.58 | 2.21 | 0.011 | 0.897 | 0.0 | 1.0 |
| onchain_macro | 5540 | onchain_macro:04666 | 1.57 | 3.6 | 0.47 | 1.74 | 0.337 | 0.998 | 0.0 | 1.0 |
| cross_section | 12000 | cross_section:00189 | 1.54 | 3.1 | 0.85 | 3.32 | 0.0 | 0.985 | 0.0 | 1.0 |
| calendar_flow | 3411 | calendar_flow:03293 | 1.61 | 8.4 | 9.94 | 35.67 | 0.0 | 0.0 | 0.0 | 1.0 |
| ml_combo | 8748 | ml_combo:00549 | 1.32 | 9.5 | 0.84 | 3.22 | 0.0 | 0.521 | 0.0 | 1.0 |
| allocation_overlays | 2003 | allocation_overlays:01666 | 1.53 | 2.6 | 0.52 | 1.81 | 0.244 | 0.998 | 0.0 | 1.0 |

### C. Null-calibration families inside the search (random-entry / shuffled-label / random-feature)

These configs have zero true edge by construction. Best-of-N Sharpe vs E[max] from theory = sqrt(V_group)*((1-g)Phi^-1(1-1/N)+g Phi^-1(1-1/(Ne))) for the group's own N and V. Clones inside a group make N_eff < N, so the observed best should be at or below theory. Sharpes annualised.

| group | N | mean_SR | sd_SR | best_SR | E_max_theory | ratio_best_to_theory | N_eff_eig | best_DSR_global |
|---|---|---|---|---|---|---|---|---|
| ml_combo randfeat (random-feature null) | 972 | -1.953 | 1.132 | 0.237 | 3.676 | 0.06 | 11.1 | 0.0 |
| ml_combo shuffle (shuffled-label null) | 1944 | -0.477 | 0.601 | 0.943 | 2.066 | 0.46 | 12.4 | 0.0 |
| allocation_overlays null (random in/out chains) | 1152 | 0.092 | 0.567 | 1.533 | 1.868 | 0.82 | 3.8 | 0.0 |
| cross_section rand1/rand2 (random-score placebo) | 600 | -0.984 | 1.921 | 1.115 | 5.967 | 0.19 | 2.8 | 0.0 |

Standalone iid/GARCH null calibration (N=300, 100-200 reps) is in the runner section above: best-of-N Sharpe 1.15 vs theory 1.18 (independent), confirming the E[max] formula on independent noise. [EMPIRICAL]

### D. Robustness of the top configurations

Top 10 by net Sharpe (the runner's DSR ranking is degenerate because every DSR is 0). Neighbours = configs of the same family that differ from the config in exactly one parameter column; stability = median Sharpe of neighbours and share of neighbours with Sharpe above the vol-matched B&H of the config.

| config | family | asset | model | interval | SR | vm_BH_SR | n_neighbours | nb_median_SR | nb_min_SR | nb_share_SR_gt_0 | nb_share_beating_vmBH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| trend:04278 | trend | SOL | donchian | 1d | 1.79 | 0.62 | 31 | 0.88 | -0.25 | 0.87 | 0.65 |
| vol_regime:08780 | vol_regime | SOL | keltner | nan | 1.75 | 0.62 | 26 | 0.8 | -0.02 | 0.96 | 0.65 |
| vol_regime:08778 | vol_regime | SOL | keltner | nan | 1.74 | 0.62 | 26 | 0.87 | 0.05 | 1.0 | 0.65 |
| vol_regime:08782 | vol_regime | SOL | keltner | nan | 1.73 | 0.62 | 26 | 0.78 | -0.14 | 0.85 | 0.62 |
| vol_regime:08776 | vol_regime | SOL | keltner | nan | 1.71 | 0.62 | 26 | 0.85 | 0.04 | 1.0 | 0.62 |
| trend:04312 | trend | SOL | ewmac | 1d | 1.7 | 0.62 | 21 | 0.64 | -0.05 | 0.9 | 0.52 |
| trend:04369 | trend | SOL | atr_channel | 1d | 1.7 | 0.62 | 26 | 0.85 | 0.04 | 1.0 | 0.65 |
| trend:04268 | trend | SOL | donchian | 1d | 1.69 | 0.62 | 31 | 0.89 | -0.03 | 0.97 | 0.71 |
| trend:04273 | trend | SOL | donchian | 1d | 1.69 | 0.62 | 31 | 0.97 | -0.18 | 0.9 | 0.71 |
| trend:04309 | trend | SOL | ewmac | 1d | 1.68 | 0.62 | 21 | 0.71 | 0.04 | 1.0 | 0.57 |

### E. Performance by sub-period (top 10 by net Sharpe), annualised Sharpe

| config | 2018-19 | 2020-21 | 2022-23 |
|---|---|---|---|
| trend:04278 | 0.0 | 2.72 | 1.6 |
| vol_regime:08780 | 0.0 | 2.94 | 0.93 |
| vol_regime:08778 | 0.0 | 2.87 | 1.03 |
| vol_regime:08782 | 0.0 | 2.85 | 1.02 |
| vol_regime:08776 | 0.0 | 2.71 | 1.22 |
| trend:04312 | 0.0 | 2.75 | 1.12 |
| trend:04369 | 0.0 | 2.58 | 1.46 |
| trend:04268 | 0.0 | 3.01 | 0.71 |
| trend:04273 | 0.0 | 2.88 | 0.86 |
| trend:04309 | 0.0 | 2.79 | 0.97 |
| BTC buy-and-hold | -0.04 | 1.59 | 0.19 |

Whole matrix per sub-period (each config's Sharpe in that sub-window):

| period | median_SR_all | share_SR_gt_0 | best_SR_all | BTC_BH_SR |
|---|---|---|---|---|
| 2018-19 | -0.52 | 0.179 | 1.95 | -0.04 |
| 2020-21 | 0.88 | 0.754 | 3.21 | 1.59 |
| 2022-23 | -0.37 | 0.282 | 2.0 | 0.19 |

Persistence: Spearman rank correlation of config Sharpe 2018-19 vs 2022-23 across all configs = 0.392; the 100 best configs of 2018-19 have median Sharpe 0.08 in 2022-23 (all-config median -0.34). [EMPIRICAL]

### F. Performance by asset

Configs grouped by their `p_asset` label (families without that column, cross_section and part of allocation_overlays/derivs, appear under `nan`). Top 15 assets by best Sharpe:

| asset | N | median_SR | best_SR | share_beating_vmBH |
|---|---|---|---|---|
| SOL | 1658 | 0.74 | 1.79 | 0.554 |
| EW6 | 1137 | -2.93 | 1.61 | 0.048 |
| BTC | 16198 | -0.05 | 1.59 | 0.125 |
| MIX | 486 | 0.37 | 1.53 | 0.294 |
| ETH | 16046 | -0.01 | 1.5 | 0.155 |
| BNB | 2666 | 0.66 | 1.48 | 0.534 |
| B7 | 1928 | 0.61 | 1.47 | 0.486 |
| LINK | 2327 | 0.64 | 1.46 | 0.514 |
| ADA | 2666 | 0.59 | 1.44 | 0.465 |
| MATIC | 1319 | 0.64 | 1.43 | 0.509 |
| AVAX | 1319 | 0.47 | 1.39 | 0.398 |
| EW8 | 5481 | -0.16 | 1.27 | 0.137 |
| DOGE | 2327 | 0.57 | 1.13 | 0.388 |
| BE | 2916 | -0.09 | 1.07 | 0.048 |
| NEO | 1223 | 0.26 | 1.05 | 0.062 |

### G. Cost sensitivity (not used for decisions)

| cost | best_SR | best_id | E_max_ann_N_raw | best_DSR_N_raw | n_SR_gt_vmBH | median_SR |
|---|---|---|---|---|---|---|
| Firi 0.90%/side (search) | 1.79 | trend:04278 | 11.9 | 0.0 | 17789 | 0.158 |
| Kraken base taker 0.40... market order 0.80%+8bps = 0.88% | 1.79 | trend:04278 | 11.69 | 0.0 | 18015 | 0.165 |
| Kraken >=10k/30d taker 0.38%+8bps = 0.46% | 1.8 | trend:04278 | 6.82 | 0.0 | 23699 | 0.307 |
| Firi +50% stress 1.35% | 1.78 | trend:04278 | 16.58 | 0.0 | 13872 | 0.022 |

Kraken rows use the taker fee plus half spread and slippage from cre/costs.py; the Kraken NOK->EUR FX cost is unmeasured and not included. [ASSUMPTION]
