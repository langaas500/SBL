# Pre-registration: h09_bayes_ml_combo (daily, BTC/ETH) - Bayesian / ML combination of independent signals

Written BEFORE any h09 result exists. Disclosure: before writing this I had read the existing h01 and h06 result files (h01: chosen
ewmac n=50 failed validation; h06: failed validation on drawdown). I have seen NO h09 numbers. The data windows (2022 bear market,
2024-25 bull) are known to me in general terms, so no split is a pristine out-of-sample (ASSUMPTION).

## Hypothesis
A probabilistic model that combines weakly informative, partly independent features (price/trend, volatility, volume, taker-flow
and perp-funding) into P(forward H-day return exceeds round-trip cost) and an expected value net of cost, then acts only when
both P and EV clear a safety margin, earns a positive NET (after Firi and Kraken costs and 22% Norwegian tax) edge over cash and
adds value over the simplest trend rule (h01) and over a random-feature null.

## Economic rationale (ASSUMPTION, not established here)
Individual crypto signals are weak and noisy; combining several roughly independent weak signals with regularisation could raise
the signal-to-noise ratio, while an explicit EV-after-cost gate and a probability margin avoid trading when the edge does not
cover the 1.4-2% round trip. Expected sign: +1 (positive net Sharpe, lower drawdown than B&H). I record the prior openly that
crypto daily/weekly predictability is small and that ML on ~3000 overlapping, regime-dependent daily samples is very likely to
overfit; the most probable outcome is no net edge (the simplest trend rule already failed validation in h01).

## Features (all computed from rows <= t; decided at close of day t, executed by the engine at the next open)
Price: r5, r20, r60 (log returns), trend50 = (close/SMA50 - 1)/vol20, lvol = log(vol20), dd90 = close/max(close, 90d) - 1.
Volume: vz = log(volume_t / mean(volume, 60d)).
Flow: tk5 = 5-day mean of daily taker imbalance 2*taker_buy_base/volume - 1 (Binance hourly klines, aggregated per UTC day).
Funding: fund3 = mean of Binance USD-M perp funding events whose calc_time lies in the last 3 UTC days, x1e4
(available from 2020-01-01 only; earlier rows imputed to the training mean, i.e. 0 after standardisation).
On-chain: NOT used. The only cached "on-chain" source (CoinMetrics community) holds PriceUSD only, which is price, not on-chain.
This is a declared data limitation. Features are standardised with train-window statistics only (NaN -> 0 after scaling).

## Cost-aware label and model protocol
Round-trip cost constant c_rt = 0.016 (Firi 0.70% x 2 plus 0.2% allowance; ASSUMPTION). Forward return
fwd_t = open[t+1+H] / open[t+1] - 1; label y_t = 1 if fwd_t > c_rt (continuous target fwd_t for the Bayesian regression).
Expanding-window walk-forward with a purge and embargo: at refit position r the training samples are those s with
s + 1 + H + E <= r (purge = label horizon H+1, embargo E = 5 bars), at least 250 samples, refit every 30 bars from the first
position satisfying that. Predictions for the next 30 bars use the last refit only. All settings fixed, not in the grid.
Models: `bayes` = conjugate Bayesian ridge regression (sklearn BayesianRidge, evidence-optimised prior), P = 1 - Phi((c_rt - mu)/sd_pred);
`nb` = Gaussian naive Bayes (independent per-feature likelihood ratios summed with the log prior odds);
`logit` = L2 logistic regression C=0.1; `gbm` = GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.05,
subsample=0.8, min_samples_leaf=20, random_state=0). EV = p*G + (1-p)*L - c_rt where G, L are the train means of fwd given y=1 / y=0.
Policy (long/flat, weight 0 or 1): flat -> buy when p >= 0.5 + margin AND EV > 0; in position -> sell when p < 0.5 OR EV <= 0; otherwise hold.
No position before the first refit.

## Parameter grid (fixed now; no additions after seeing results; 16 trials, family `ml_combo`)
* model in {bayes, nb, logit, gbm}; H in {5, 20} days; margin in {0.0, 0.05}.
Assets BTC, ETH (Binance spot USDT proxy), interval 1d. 4h/1h are not tested. The runner aggregates as the equal-weight mean
across the two assets and uses the same params for both.

## Selection rule on TRAIN (start..2021-12-31)
Config maximising mean-across-assets net Sharpe at cost preset `firi`, tax on (22%, FIFO, loss carry-forward), capital 100,000 NOK.
Ties -> first in grid order. No manual override. Carried unchanged to VALIDATION and TEST.

## Validation (2022-01-01..2023-12-31) success criteria, all must hold (mean over BTC/ETH, preset `firi`, after tax)
Net Sharpe >= 0.5; net CAGR >= 0.04; net CAGR minus buy-and-hold net CAGR >= 0; max drawdown <= 0.40; round trips >= 3 (avg per asset).
(Identical to the h01 thresholds so the comparison with the simplest rule is like for like.)

## TEST (2024-01-01..end), run ONCE only if validation passes
Runner criteria: mean net CAGR > 0.04 (preset `firi`) and DSR >= 0.95 (n_trials from the registry for family `ml_combo`).
Additional pre-declared conditions for the headline "profitable after costs and tax": (a) net CAGR > 0.04 also under `kraken_base`;
(b) net CAGR >= the vol-matched buy-and-hold net CAGR under both presets (cash and buy-and-hold are reported too); (c) stress presets
reported, not pass/fail; (d) paired block-bootstrap CI vs buy-and-hold reported; "adds value vs buy-and-hold" only if the lower CI bound
of the Sharpe difference > 0.
"ML adds value over simple models" (separate claim) requires: (i) net Sharpe above the h01 comparators on the same split/preset
(comparators fixed now: h01 TRAIN-selected `ewmac n=50`, and the simplest rule SMA(12) > SMA(50)); (ii) the chosen config's net Sharpe
exceeds the 95th percentile of a random-feature null (same pipeline and config, the 9 features replaced by iid N(0,1) noise,
20 seeds 0..19; p = (1 + #null >= real)/21 must be <= 0.05). Comparators/null are evaluated on VALIDATION always, and on TEST only if
the TEST stage was legitimately run.

## Capital and risk sensitivity (descriptive only; cannot change the verdict)
For the chosen config: capitals 10k/50k/100k NOK and the 10/20/30% drawdown-throttle overlay (cre.risk) on TRAIN and VALIDATION;
replayed on TEST only if the TEST stage runs. Exploratory ablations (price-only features; full minus funding/taker) are reported on
VALIDATION as descriptive, not used for any decision, and not logged as trials.

## What would falsify the hypothesis
Any validation criterion failing (TEST untouched); TEST net CAGR <= 0.04 under Firi or Kraken base; DSR < 0.95; underperforming the
vol-matched B&H; not beating the simple h01 rule or the random-feature null (then ML adds nothing); the result vanishing under stress costs.
Negative results are accepted.

## Caveats declared in advance
Single historical path; labels overlap (H up to 20 days) so effective samples are far fewer than rows; funding exists from 2020 only;
4 correlated model types x 2 horizons are over-counted as trials, but iid-based DSR/bootstrap is optimistic under volatility clustering;
Binance USDT prices are a proxy for NOK venues; no LLM is used for decisions.

## Machine-readable declaration

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 3},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
