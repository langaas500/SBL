# Result: h09_bayes_ml_combo

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `ml_combo` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `873c9337090d2916` (first seen: True) | FX assumed (not ECB): False

Walk-forward Bayesian ridge / naive Bayes / logistic / GBM on price, volume, taker-flow, funding features: P(fwd return > cost) and EV net of cost -> long/flat with probability margin.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (16 configs; selection metric `sharpe`, chosen {'H': 20, 'margin': 0.0, 'model': 'gbm'})
| params | score |
|---|---|
| {'H': 5, 'margin': 0.0, 'model': 'bayes'} | 0.235 |
| {'H': 5, 'margin': 0.0, 'model': 'nb'} | 0.264 |
| {'H': 5, 'margin': 0.0, 'model': 'logit'} | -0.163 |
| {'H': 5, 'margin': 0.0, 'model': 'gbm'} | 0.269 |
| {'H': 5, 'margin': 0.05, 'model': 'bayes'} | 0.479 |
| {'H': 5, 'margin': 0.05, 'model': 'nb'} | 0.327 |
| {'H': 5, 'margin': 0.05, 'model': 'logit'} | 0.275 |
| {'H': 5, 'margin': 0.05, 'model': 'gbm'} | 0.213 |
| {'H': 20, 'margin': 0.0, 'model': 'bayes'} | 0.113 |
| {'H': 20, 'margin': 0.0, 'model': 'nb'} | 0.466 |
| {'H': 20, 'margin': 0.0, 'model': 'logit'} | 0.259 |
| {'H': 20, 'margin': 0.0, 'model': 'gbm'} | 0.735 |
| {'H': 20, 'margin': 0.05, 'model': 'bayes'} | 0.397 |
| {'H': 20, 'margin': 0.05, 'model': 'nb'} | 0.526 |
| {'H': 20, 'margin': 0.05, 'model': 'logit'} | 0.481 |
| {'H': 20, 'margin': 0.05, 'model': 'gbm'} | 0.693 |

## VALIDATION (chosen params {'H': 20, 'margin': 0.0, 'model': 'gbm'}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -1.102 | False |
| min_net_cagr | 0.04 | -0.478 | False |
| min_excess_cagr_vs_bh | 0.0 | -0.395 | False |
| max_drawdown | 0.4 | 0.762 | False |
| min_round_trips | 3 | 48.500 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.519 | -1.513 | 0.791 | 58 | 0.002 | 0.026 |
| ETH | -0.437 | -0.692 | 0.733 | 39 | -0.169 | -0.111 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Addendum (author notes; descriptive analyses from experiments/scripts/h09_descriptives.py, raw numbers in experiments/results/h09_descriptives.json)
All figures below are EMPIRICAL (BTC+ETH daily, equal-weight mean, preset `firi`, tax FIFO 22% carry-forward, 100k NOK unless stated),
computed on TRAIN and VALIDATION only. TEST was never touched, no comparator was run on TEST, nothing below was used for selection and
none of it is logged as a trial. Trials counted for the Deflated Sharpe: 16 (family `ml_combo`). No prereg amendment.

**Outcome: failure.** The TRAIN-selected config (GBM, H=20, margin 0, 62.5 round trips on TRAIN) had VALIDATION net Sharpe -1.10, net CAGR
-47.8% (BTC -51.9%, ETH -43.7%), max drawdown 76% (criteria: 0.5 / 4% / excess vs B&H >= 0 / <= 40%). 4 of 5 criteria failed.
Under `kraken_base` costs the chosen config is worse (Sharpe -1.32, CAGR -53.1%).

| VALIDATION 2022-23 (mean BTC/ETH) | net Sharpe | net CAGR | max DD | round trips |
|---|---|---|---|---|
| h09 chosen (gbm, H20, m0) | -1.10 | -47.8% | 0.76 | 48.5 |
| buy-and-hold | 0.20 | -8.4% | 0.66 | 1 |
| h01 simplest rules: ewmac n=50 (h01 chosen) | -0.01 | -3.7% | 0.28 | 8.5 |
| h01 SMA(12)>SMA(50) | -0.01 | -8.7% | 0.48 | 9.0 |
| cash | 0 | 0% | 0 | 0 |

**Does ML add value over simple models? No (EMPIRICAL, this sample).** On VALIDATION the ML combo is worse than buy-and-hold, cash and both
h01 rules, because it trades ~5x as often (48.5 vs 8.5-9 round trips) in a bear market and pays costs plus realised-loss tax drag. On TRAIN the chosen
config (Sharpe 0.74, CAGR 37%) also lost to h01 ewmac50 (Sharpe 1.26, CAGR 47%) and to B&H on CAGR (69%), so the model did not beat the
simplest rule even in-sample. Across all 16 grid configs, VALIDATION Sharpe is negative for every one (best: bayes H5 m0.05 at -0.22,
logit H5 m0.05 at -0.50); the TRAIN->VALIDATION ranking does not carry over (the TRAIN-best GBM family is among the worst on VALIDATION).

**Random-feature null (chosen config, features replaced by iid N(0,1), seeds 0..19).** Null Sharpe: TRAIN mean -1.59 (max -1.12); VALIDATION mean -3.81
(max -2.96). The real config beats all 20 nulls on both splits (p = 1/21 = 0.048), so the real features carry some information relative to noise, but
this null is a weak benchmark: noise features make the model flip positions constantly, so the null is dominated by cost drag and is far below
cash. Beating it is necessary, not sufficient; the pre-declared "ML adds value" claim also required beating the h01 comparators, which fails.

**Ablations (chosen config; descriptive).** VALIDATION Sharpe: all features -1.10; price only -0.76; price+volume -0.79; without funding -1.12; without
taker flow -1.06. TRAIN: all 0.74; price only 0.26; without funding 0.18; without taker 0.72. So the TRAIN result depended on funding/taker
information (consistent with funding being a 2020-2021 regime variable), and none of the subsets generalised. Taker flow and funding did not rescue the
model out of sample. Note funding covers only 2020-01 onward (earlier rows imputed), a data limitation. On-chain features were not available
(CoinMetrics community cache is PriceUSD only).

**Capital and drawdown limits.** Capital 10k/50k/100k NOK gives essentially identical percentage results (VALIDATION Sharpe -1.12/-1.10/-1.10), i.e. at
these sizes fixed costs and lot constraints are immaterial in the model. The 10/20/30% drawdown overlay (kill switch at 30%, no re-arm) on VALIDATION
turned CAGR -47.8% into about 0% by going flat after the first breach, with Sharpe -0.71 (a tiny near-zero-return series); on TRAIN the overlay hurt
(CAGR 37% -> -8.6%, whipsaw out of the early rallies). The overlay limits loss; it does not create an edge.

**Honest limitations.** (1) One historical path; validation is the 2022-23 bear/recovery regime. (2) Daily labels at H=5/20 overlap, so effective
sample size is small and GBM/logit overfit risk is high; 250-sample minimum training means the first predictions start in 2019. (3) Probabilities from
naive Bayes are miscalibrated by correlated features; the Bayesian ridge assumes Gaussian returns. (4) Costs: Firi/Kraken are scenario presets; USDT
prices are a proxy. (5) The null and ablation results are descriptive and were chosen before seeing results (prereg) but not logged as trials.
(6) No LLM is involved in any decision. Verdict stands: NO_PROFITABLE_STRATEGY (VALIDATION failed; TEST untouched, so no out-of-sample evidence either way beyond VALIDATION).

## Skeptic review
Independent review (EMPIRICAL unless marked). Prereg sha256 873c9337... matches registry line (single prereg entry, no amendment). Registry holds 1 prereg, 34 runs (16 grid x 2 assets TRAIN + 2 VALIDATION), 1 verdict `validation_failed`; no TEST runs, so TEST was never used. DSR trial count 16 is correct (and moot, TEST not reached).
Leak check (own re-implementation of a test, gbm/H20/m0, BTC and ETH): signal on data truncated at 2021-12-31 and 2023-12-31 equals the prefix of the full-data signal (exact); scaling all post-2022 OHLCV by random factors leaves all pre-2022 positions unchanged (BTC), while post-2022 positions change. Code review: labels purged/embargoed, standardisation train-only, taker/funding use completed UTC days. No look-ahead found. 11 tests pass.
Caveats: (1) the negative result is for one TRAIN-selected config on a single 2022-23 bear path; "no profitable strategy" means "none demonstrated here", not proof none exists. (2) The random-feature null (real -1.10 vs null -3.81) is cost-churn dominated, so "beats null, p=0.048" is not evidence of edge; the author already says so. (3) Descriptive comparators/ablations were not logged as trials but also not used for selection; fine. (4) Survivorship: only BTC/ETH, which is mild for a failed result. (5) Cost realism: 1.6% round-trip label cost and Firi/Kraken presets are assumptions; result is worse, not better, under Kraken, so the conclusion is not cost-sensitive in the favourable direction.
Verdict: result trustworthy; conclusion appropriately stated (slightly strong only in the label NO_PROFITABLE_STRATEGY, which should read "no edge demonstrated on VALIDATION").
