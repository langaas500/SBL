# search_ml_combo: pre-registration of family `ml_combo` for MASTER_search

Written BEFORE any code of `cre/search/families/ml_combo.py` was run and before `experiments/search/ml_combo.parquet` exists.
Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline, trial accounting all apply unchanged).
Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. Nothing in this file is tuned on results;
no result of this family has been looked at (only file existence and column availability were checked).

## 1. Hypothesis and economic rationale (ASSUMPTION, not established here)

Individual crypto predictors (trend, volatility, funding/basis, on-chain valuation, sentiment, macro/liquidity) are individually weak and
noisy. A regularised model that combines them into P(forward H-day return exceeds the round-trip cost) and trades only when that
probability exceeds the training base rate by a safety margin (and, optionally, when the implied expected value after cost is positive)
could raise the signal-to-noise ratio and avoid trades whose edge does not cover the 0.90% per side Firi cost.

**Expected sign: ~0 or negative.** Prior openly stated: ML on roughly 3000 to 4500 overlapping, regime-dependent daily samples overfits;
the earlier single-hypothesis run (h09, 16 configs) had VALIDATION Sharpe -1.10; most configurations will be net-negative or
indistinguishable from the vol-matched buy-and-hold, and the family-level expectation is a NULL result after deflation. All
configurations are nevertheless trials and all count toward N.

## 2. Assets, interval, data (EMPIRICAL facts from the catalog, applied by loaders)

* Interval: daily only (1d). Hourly and 4h are not tested in this family (declared limitation).
* Assets: BTC and ETH (Binance {A}USDT 1d; before listing the CoinMetrics PriceUSD reference close, open/high/low/volume NaN there);
  `BE` = equal-weight combination 0.5 * (BTC model weight) + 0.5 * (ETH model weight) with the same hyper-parameters, each leg using its
  own model and features (turnover and cost are charged on both legs). Long/flat only, weight in [0,1] per leg, gross <= 1.
* Search rows <= 2023-12-31 only (hard-truncated; every extra frame passes through `data.truncate`/`add_extra`). TEST is never opened.
* Features are the lagged series of all domains. Every source carries the catalog publication lag (the loaders of
  `onchain_macro.Features` and `derivs_signals._Run` are reused unchanged): CoinMetrics/DefiLlama/blockchain.com 2 days (revised),
  Fear and Greed 1 day, Yahoo closes 1 day, FRED `lag_days_conservative`, Fed net liquidity 1 day, Binance UM metrics and DVOL label
  moved forward 1 day, funding/premium/taker known at the end of their own day. `weights[t]` is decided with rows <= t-1 (one more lag1).
* Survivorship (ASSUMPTION): BTC/ETH are 2026 survivors; Binance USDT is the price proxy for Firi. Derivatives features exist from
  2020-01 (OI/long-short 2020-09, DVOL 2021-03), TVL from 2019-07, Fear and Greed from 2018-02: missing values are imputed with the
  training mean (0 after standardisation), so those inputs are uninformative before their start (declared; this is not look-ahead).

## 3. Feature sets (computed identically for BTC and ETH; all causal rolling/expanding transforms)

Block P (price/volume, 14): r1, r5, r20, r60, r120 (log returns), trend20/trend50/trend100 = (close/SMA_n - 1)/vol20, lvol20 = log vol20,
vr = log(vol20/vol100), dd90, dd365 (drawdown from rolling max), vz = log(volume/mean volume 60d), rng10 = log mean((high-low)/close, 10d).
Block P4 (small price set, 4): r20, trend50, lvol20, dd90.
Block D (derivatives, 8): fund3, fund7 (annualised mean funding), fund_z (z of fund7, 90d), prem_z (7d premium, z 90d), taker_z (7d log taker
buy/sell, z 90d), oi_c7 (log OI change 7d), ls_z (global long/short ratio, 7d, z 90d), dvol_z (7d DVOL, z 90d).
Block O (on-chain, 9): adr_c30, txc_c30, fee_c30 (30d log change), mvrv, mvrvz, nf7, nf30 (net exchange flow share), exsh_c30 (30d change of
exchange supply share), nvtc_z365.
Block M (sentiment/macro/liquidity, 14): fng, fng_chg7, vix_z90, vix_chg5, dxy_r30, spx_r30, gold_r30, hyg_r30, t10y2y, dgs10_chg30,
dfii10_chg30, netliq_g30, stbl_g30 (stablecoin supply growth), tvl_g30.
Feature sets (6, main family): `P4`=P4, `P`=P, `PD`=P+D, `PO`=P+O, `PM`=P+M, `ALL`=P+D+O+M (45 features).
Standardisation uses training-window mean/std only; NaN -> 0 after scaling; clip at +/-5 sd. A sample is eligible if r60, trend50 and
lvol20 are defined (about 100 days after the asset's first close).

## 4. Label, model protocol, probability conversion (fixed, not in the grid except where stated)

* Round-trip cost c = 0.018 (2 x 0.90% Firi). Label y_s = 1[fwd_s > c] with fwd_s = close[s+H]/close[s] - 1 (the return of the H days
  held from the close of s). Decision rows s use only features with rows <= s.
* Purged walk-forward with embargo: refits on a calendar anchored at 2017-12-31 and every 30 days thereafter (fixed). A refit at row r
  uses training samples s with s + H + E <= r, E = 5 (purge = label horizon H, plus embargo 5). Predictions for decision rows r..r+29 use the
  last refit only. At least 365 eligible training samples are required, otherwise flat. Window: `exp` (all eligible samples) or `roll730`
  (last 730 eligible samples). Training reaches back before 2018 (warm-up); only decisions from 2017-12-31 on earn returns in the matrix.
* Models (9, `model` axis): ridge with alpha 100 / 1000 / 10000 on the standardised forward return (p = Phi((mu - c/sd_fwd)/1));
  `bridge` = BayesianRidge (evidence-optimised, p = Phi((mu - c/sd_fwd)/sd_pred)); logistic L2 with C = 0.01 / 0.1; Gaussian naive Bayes
  (var_smoothing 1e-2); `gbmS` = HistGradientBoostingClassifier(60 iterations, depth 2, lr 0.1) and `gbmL` (150 iterations, depth 3, lr 0.03), both
  min_samples_leaf 30, max_bins 32, no early stopping, random_state 0 (pre-run implementation change from classic GradientBoosting for
  runtime only, ~10x faster; made before any matrix was generated or inspected, no configuration added or removed). A single-class training set gives p = base rate (no trade).
* Score s_t = p_t - p0 where p0 = mean in-sample p on the training window (the model's own base rate). EV_t = p_t*G + (1-p_t)*L - c with
  G, L the training means of fwd given y=1 / y=0.
* Policies (6, `policy` axis; weight decided at the close of row t, held over t+1 via lag1; undefined score -> flat):
  `bin_m0`: long iff s > 0; `bin_m5`: s > 0.05; `bin_m10`: s > 0.10 (safety margins 0 / 5 / 10 probability points);
  `hyst_m5`: enter s > 0.05, exit s < 0; `prop_m0`: w = floor(4*clip(s/0.20, 0, 1))/4; `ev_m5`: long iff s > 0.05 AND EV > 0.
* Horizon H in {5, 20, 60} days (3).

## 5. Parameter grid (exact; N = 8748 configurations; no additions without an amendment)

Axes: `kind`, `asset` in {BTC, ETH, BE}, `fset`, `model` (9), `H` in {5, 20, 60}, `window` in {exp, roll730}, `policy` (6).
* `kind = main`: fset in {P4, P, PD, PO, PM, ALL}: 3 x 6 x 9 x 3 x 2 x 6 = **5832** configurations.
* `kind = randfeat` (RANDOM-FEATURE NULL): the real pipeline with the features replaced by 20 iid N(0,1) series (seeded per asset on a fixed
  calendar 2010-01-01..2023-12-31, so they do not depend on the data end); fset = R20: 3 x 1 x 9 x 3 x 2 x 6 = **972**.
* `kind = shuffle` (SHUFFLED-LABEL NULL): the real features, but within every refit the training labels (y and fwd jointly) are randomly
  permuted relative to the features (seed = f(family seed, asset, fset, H, window, refit date)); fset in {P, ALL}: 3 x 2 x 9 x 3 x 2 x 6 = **1944**.
Total 5832 + 972 + 1944 = **8748**; 108 model-fitting units (asset, kind, fset, H, window) x 9 models = 972 prediction series.
The two null kinds are ordinary configurations in the matrix and count toward N_raw and N_eff; they are tagged in meta (`p_kind`) so that
analysis may subset them for calibration. Nothing is removed.

## 6. Null expectation (ASSUMPTION/PROOF-sketch), used to validate the DSR machinery
For `randfeat` the true edge over a vol-matched buy-and-hold is zero by construction (features independent of returns); for `shuffle` the
learned map is independent of the realised future by construction. Both can still carry a long-biased beta (fraction of days held), so
they are compared with the vol-matched benchmark, not with cash. Their net Sharpe differences are expected near 0 (negative after costs
through turnover). A DSR/SPA machinery that selects a null config as a finalist signals a calibration failure; zero null finalists is the
expected outcome. Reported, not used for decisions.

## 7. Costs and accounting
Firi 0.0090 per side on turnover = sum over legs |dw|, charged on the day the weight changes; entry from cash on 2018-01-01 pays. Cash 0.
No funding/borrow (long/flat spot). Every configuration is returned, including never-trading ones (flat columns, `failed` = never trades).
Nothing is ranked in this step; only sanity statistics (NaN rate, exposure range, turnover) are reported.

## 8. Limitations
One historical path; reported-vintage on-chain data; imputed pre-start features; overlapping labels (effective sample size < n); sklearn
default optimisers; iid-based DSR optimistic under volatility clustering. A null result is NOT proof of no edge.
