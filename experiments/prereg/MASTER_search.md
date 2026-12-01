# MASTER_search: pre-registration of the mass hypothesis search

Written BEFORE any search code, any family code or any trial matrix exists. Its sha256 is recorded in `experiments/registry.jsonl`
(kind `prereg`, hypothesis_id `MASTER_search`) at first sight. Any later edit changes the sha256 and is reported as an AMENDMENT
(counts as extra trials, see section 8). The decision rule in section 6 is declared now and is never changed.

Claim tags used throughout: **PROOF** (mathematical), **EMPIRICAL** (observed in a stated sample), **ASSUMPTION**.

## 1. Objective

Find out whether ANY systematic, long/flat (or at most 1x gross, optionally short via perp funding-costed) daily crypto strategy
available to a Norwegian retail investor on Firi earns a net-of-cost, net-of-22%-tax edge over passive alternatives, while
controlling for the very large number of configurations tried. The question is deliberately framed as a multiple-testing problem:
with N configurations the best in-sample Sharpe ratio is inflated by roughly sqrt(2 ln N)/sqrt(T) in per-period units
([PROOF] under iid noise, Bailey and Lopez de Prado), so a selected winner is only credible after deflation.
A NULL RESULT (zero finalists) is a valid, expected and acceptable outcome and will be reported plainly as such.

Benchmarks (all computed on the same window and net of the same costs): (a) buy-and-hold BTC; (b) cash (zero return);
(c) vol-matched buy-and-hold: BTC held with constant weight w = min(1, vol(strategy)/vol(BTC)), remainder cash, one entry cost
paid on day 1. The benchmark that the decision rule uses is (c).

## 2. Data discipline

* The search uses ONLY rows dated <= 2023-12-31 (UTC). The loader hard-truncates every frame and asserts it; each trial matrix is
  asserted to end <= 2023-12-31. TEST is 2024-01-01 and later. It is locked and is touched only in the final TEST phase (section 7),
  through the one-shot registry lock (`Registry.acquire_test_lock`), once per finalist.
* Data catalog filters and publication lags (docs/data/datakatalog.md) are applied by family authors: reported-vintage lags >= 1 day
  (2 days for revised on-chain and exchange-flow data), universe lag >= 1 day, Binance metrics lag >= 1 bar, no Coinbase future
  bars, no partial last days. Signals use rows <= t-1 for the position held over day t (weights[t] decided at the close of t-1).
* Causality is verified mechanically: regenerating a family on data truncated at an earlier cut date must reproduce the already
  generated returns up to that date (`assert_causal`).
* Survivorship (ASSUMPTION/EMPIRICAL, catalog): CoinMetrics and the Binance archive keep dead assets, venue-specific lists are
  survivors. Families must state which. It biases any cross-asset result UPWARD, so it can only make a null result more robust.

## 3. Search period and calendar

Analysis window for ALL global statistics: 2018-01-01 .. 2023-12-31 daily (UTC date index, T = 2191 days). Earlier data are
warm-up only. A configuration that cannot trade early in the window is flat (zero return) there; it keeps the FULL window T (this
is conservative for late-start strategies, it is never shortened). Interior or leading NaN returns are set to 0 (flat), counted in
the meta column `n_nan_filled`, and the configuration stays in the matrix. Annualisation: 365 periods per year, risk-free = 0,
Sharpe = mean/std(ddof=1)*sqrt(365).

## 4. The ten families (every configuration of every family counts as a trial)

1. `trend`: moving-average / EMA / Donchian / EWMAC / time-series-momentum sign rules, lookbacks, single and multi asset, filters.
2. `momentum_vol`: momentum and volatility-targeted/managed exposures (vol targets, lookbacks, caps, vol-of-vol scaling).
3. `mean_reversion`: short-horizon reversal, RSI/z-score/Bollinger rules, oversold buys with exits, time stops.
4. `vol_regime`: volatility breakouts and regime filters (realised vol, ATR, GARCH-style scores, drawdown regimes, range expansion).
5. `derivs_signals`: funding rate, basis, premium, open interest, DVOL/BVOL, long/short ratio and carry-based signals (data from 2019/2020,
   so flat before availability).
6. `onchain_macro`: on-chain valuation/activity (MVRV, NVT, active addresses, hash rate, supply), stablecoin supply, sentiment
   (fear and greed), macro series (rates, dollar, equities) with publication lags.
7. `cross_section`: rank-based rotation, long-top-k portfolios over the point-in-time universe, relative momentum/low-vol/size, BTC dominance rotation.
8. `calendar_flow`: day-of-week, turn-of-month, month-of-year, halving-cycle and holiday effects, flow/seasonality rules.
9. `ml_combo`: expanding/rolling-window regularised linear models, trees and simple ensembles over lagged features, purged walk-forward,
   Bayesian combinations of the other signals. Every hyper-parameter setting is a separate configuration.
10. `allocation_overlays`: BTC/ETH weights and rebalancing bands, DCA schedules, drawdown/vol overlays, trend overlays on core holdings,
    stablecoin/cash switches.

Each family returns a T x N matrix of daily NET-of-cost returns plus a meta table with all parameters. A family may not delete,
hide or skip configurations: configurations that fail, never trade, or error out stay in the matrix (as zero-return strategies with
a failure flag in meta). If a whole family fails to run, it is reported as ERROR with N = 0 in the final report, never silently
omitted.

## 5. Cost model (search period)

Per side (every unit of turnover |w_t - w_(t-1)| summed over assets), Firi preset from `cre/costs.py`:
fee 0.70% + half spread 15 bps + slippage 5 bps = 0.90% per side (0.0090). All orders are modelled as market (taker) orders with
fee 0.70% (the maker/taker split is unverified, ASSUMPTION), so limit-order non-fill risk is avoided by construction and the
price impact term (sqrt participation) is NOT modelled (ASSUMPTION; position sizes are retail-scale). Costs are charged on the day
the position changes. Carry (funding paid/received on perp shorts or longs), borrow costs and any stablecoin yield must be inside
the family's gross returns. Cash earns 0. Net return_t = gross_t - turnover_t * 0.0090 (cost recomputable from stored turnover).
Sensitivity (reported, NOT used for decisions): cost x0.5 and x2.0.

## 6. Decision rule (declared now, never changed)

All quantities are on the analysis window, net of the Firi costs of section 5.

Global quantities (computed on the FULL merged matrix of all families):
* N_raw = number of distinct configurations ever evaluated (union over all stored versions, section 8).
* N_eff = number of clusters from optimal-number-of-clusters (ONC-lite: k-means on the correlation-distance embedding of the trial
  returns, k chosen by silhouette) + the configurations that exist only in earlier versions (amendment penalty). Sensitivity:
  the eigenvalue participation ratio (sum lambda)^2/sum lambda^2.
* V = cross-sectional variance of the per-period Sharpe ratios of all configurations; E[max SR] =
  sqrt(V) * ((1-g) Phi^-1(1-1/N) + g Phi^-1(1-1/(N e))), g = Euler-Mascheroni ([PROOF], Bailey and Lopez de Prado 2014).
* DSR_i = PSR of config i against SR0 = E[max SR] (PSR uses the config's own skewness and kurtosis), once with N = N_eff and once with N = N_raw.
* PBO by CSCV: S = 16 equal time partitions, all C(16,8) = 12870 IS/OOS splits, performance = Sharpe, PBO = share of splits where the
  IS-best config has OOS rank at or below the median. If N exceeds 20000 columns, a seeded random subsample of 20000 columns is used (documented, reported).
* White reality check and Hansen SPA (consistent recentring, studentised) with stationary bootstrap (mean block length 10,
  B = 2000, seed fixed), one-sided, null "no configuration beats its own vol-matched buy-and-hold benchmark". The loss
  differential of config k is d_kt = r_kt - w_k r_BTC,t (benchmark c of section 1, includes its entry cost).

A configuration is a FINALIST CANDIDATE if and only if ALL of:
1. DSR (N = N_eff) > 0.95 AND DSR (N = N_raw) > 0.95;
2. PBO(CSCV, full matrix) < 0.5 (a global condition: if it fails, there are no finalists);
3. net-of-cost Sharpe ratio strictly greater than the Sharpe ratio of its vol-matched buy-and-hold;
4. Hansen SPA p-value (consistent) < 0.05 AND White reality-check p-value < 0.05 (global conditions, the same for every config).

FINALISTS = the candidates ranked by DSR (N = N_eff) descending (ties by net Sharpe), keeping at most ONE candidate per ONC cluster
(near-duplicate clones are not independent finalists), truncated to at most 3. Zero finalists is an acceptable outcome and is
then reported as "no strategy survives the pre-declared rule", with no post-hoc relaxation.

## 7. TEST phase (2024-01-01 and later), only for finalists, ONE run each

For each finalist the family regenerates the configuration on the full data (a one-shot registry test lock per finalist; the
regenerated returns on the search window must equal the stored ones, otherwise the finalist FAILS on integrity). The held weights are run through
the Norwegian tax ledger (`cre/tax.py`: 22%, FIFO, loss carry-forward, costs added to basis, tax assessed per calendar year and
paid from cash the following year, liquidation at the end with latent tax deducted; USD prices as the NOK proxy unless a USDNOK
series is supplied, ASSUMPTION) with the Firi cost per side of section 5. The vol-matched buy-and-hold BTC benchmark (weight w from the strategy's TEST volatility,
capped at 1) goes through the identical ledger. Let n_finalists be the number of finalists; alpha = 0.05 / n_finalists
(Bonferroni). A finalist PASSES TEST if and only if ALL of:
1. net after-tax total return over TEST > 0 (liquidated, latent tax deducted);
2. after-tax terminal wealth > after-tax terminal wealth of the vol-matched buy-and-hold;
3. pre-tax net-of-cost Sharpe > Sharpe of the vol-matched buy-and-hold on TEST;
4. one-sided stationary-bootstrap p-value (mean block 10, B = 2000) for mean(r_strategy - r_vol-matched B&H) > 0 is < alpha.

No result of the TEST phase may be used to change anything. If there are no finalists the TEST split is never opened by the search.

## 8. Trials accounting and amendments

* Every evaluated configuration is a trial. Failures stay in the matrix. Nothing is dropped.
* The registry records, per family, N, the matrix sha256, the seed and the code/grid fingerprint. A family version that changes the
  configuration set after a first run is an AMENDMENT: the configurations of ALL versions ever evaluated (param hashes, kept in an append-only file per
  family) count toward N_raw and (as independent worst case) toward N_eff.
* Seeds are deterministic (default 20231231 combined with the family name); the runner never reads wall-clock time into a result.
* We never tune after seeing results. Bug fixes that do not change the configuration set are allowed but are documented.

## 9. Known limitations (stated up front)

One historical path with a handful of regimes; 2018-2023 contains two bull/bear cycles; ex-post survivor assets; Binance USDT
prices as a proxy for Firi prices; reported-vintage on-chain data; iid-based DSR/PSR is optimistic under volatility clustering
(a GARCH null calibration is run and reported); the decision rule has low power against small true edges, so a null result is
NOT proof of no edge, it means "no edge detectable after this much searching".

```json
{
  "id": "MASTER_search",
  "search_end": "2023-12-31",
  "analysis_start": "2018-01-01",
  "test_start": "2024-01-01",
  "periods_per_year": 365,
  "cost_preset": "firi",
  "cost_per_side": 0.009,
  "families": ["trend", "momentum_vol", "mean_reversion", "vol_regime", "derivs_signals", "onchain_macro", "cross_section", "calendar_flow", "ml_combo", "allocation_overlays"],
  "default_seed": 20231231,
  "dsr_threshold": 0.95,
  "pbo_max": 0.5,
  "pbo_partitions": 16,
  "pbo_max_columns": 20000,
  "spa_alpha": 0.05,
  "bootstrap_B": 2000,
  "bootstrap_mean_block": 10,
  "max_finalists": 3,
  "one_finalist_per_cluster": true,
  "test": {"tax_rate": 0.22, "tax_method": "FIFO", "loss_mode": "carry_forward", "family_alpha": 0.05, "bonferroni": true, "bootstrap_B": 2000, "bootstrap_mean_block": 10},
  "cost_sensitivity_multipliers": [0.5, 2.0]
}
```
