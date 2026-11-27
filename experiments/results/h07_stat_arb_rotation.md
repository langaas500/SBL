# Result: h07_stat_arb_rotation

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `stat_arb` | interval 1d | assets ['ETH', 'SOL', 'XRP'] | expected sign 1
Prereg sha256 `4e2789fc7d5528a8` (first seen: True) | FX assumed (not ECB): False

Long-only alt/BTC log-ratio mean reversion (ratio z-score, optional rolling-beta + half-life gate), alt leg vs cash.

## Data
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)
- SOL: 2020-08-11 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (2299 bars, hash d1a6cca0ea5234ae)
- XRP: 2018-05-04 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3129 bars, hash d4d2d1f3ea6447eb)

## TRAIN grid (12 configs; selection metric `sharpe`, chosen {'k': 1, 'mode': 'coint', 'n': 60})
| params | score |
|---|---|
| {'k': 1, 'mode': 'ratio', 'n': 20} | 0.407 |
| {'k': 1, 'mode': 'ratio', 'n': 60} | 0.744 |
| {'k': 1, 'mode': 'ratio', 'n': 120} | 0.733 |
| {'k': 1, 'mode': 'coint', 'n': 20} | 0.371 |
| {'k': 1, 'mode': 'coint', 'n': 60} | 0.951 |
| {'k': 1, 'mode': 'coint', 'n': 120} | 0.348 |
| {'k': 2, 'mode': 'ratio', 'n': 20} | 0.543 |
| {'k': 2, 'mode': 'ratio', 'n': 60} | 0.818 |
| {'k': 2, 'mode': 'ratio', 'n': 120} | 0.726 |
| {'k': 2, 'mode': 'coint', 'n': 20} | 0.386 |
| {'k': 2, 'mode': 'coint', 'n': 60} | 0.873 |
| {'k': 2, 'mode': 'coint', 'n': 120} | 0.328 |

## VALIDATION (chosen params {'k': 1, 'mode': 'coint', 'n': 60}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | 0.186 | False |
| min_net_cagr | 0.04 | -0.049 | False |
| min_excess_cagr_vs_bh | 0.0 | 0.103 | True |
| max_drawdown | 0.4 | 0.670 | False |
| min_round_trips | 8 | 10.667 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| ETH | 0.027 | 0.282 | 0.540 | 9 | -0.169 | -0.049 |
| SOL | -0.416 | -0.322 | 0.877 | 12 | -0.195 | 0.007 |
| XRP | 0.240 | 0.597 | 0.594 | 11 | -0.092 | -0.027 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

# Interpretation (written after the single runner execution; TEST never touched)

**Outcome: FAIL at VALIDATION. The 2024+ TEST split was not read.** n_trials for family `stat_arb` = 12 (no amendments).
Pre-registered criteria vs measured (mean over ETH/SOL/XRP, Firi, after 22% tax, 100k NOK): Sharpe 0.19 (needed 0.5), net CAGR
-4.9% (needed 4%), max drawdown 67% (limit 40%); only "beats buy-and-hold" (+10.3 pp CAGR) and "round trips" (10.7) passed. The
"beats buy-and-hold" pass is NOT evidence of an edge: the alts lost money in 2022-2023 (B&H -9% to -20% CAGR per asset), so
being flat part of the time beats holding; the vol-matched B&H comparison (also in the table above) is the fairer benchmark and
the strategy beat it on ETH (+2.7% vs -4.9%) and XRP (+24.0% vs -2.7%) but lost badly on SOL (-41.6% vs +0.7%); the 3-asset mean fails the absolute criteria regardless.

EMPIRICAL findings (single path, sample stated per row; all descriptive, none used for selection):
* TRAIN looked good for all 12 configs (12/12 positive Sharpe, mean 0.63 median net at Firi), which is exactly the selection-bias
  setting the split design guards against: the chosen coint/n=60/k=1 (TRAIN Sharpe 0.95) fell to Sharpe 0.19 on VALIDATION.
  TRAIN->VALIDATION rank-order transfer is poor and the SOL TRAIN window is only ~17 months, dominated by the 2020-21 bull run
  (SOL B&H CAGR over TRAIN is mechanically huge because the sample starts at a ~$1 price). TRAIN is mostly directional beta, not spread alpha.
* Cointegration is weak and unstable: Engle-Granger ADF t-statistics on the full TRAIN/VALIDATION windows are -0.7 to -2.95, none
  below the -3.34 critical value (ASSUMED approximate). In rolling 365-day windows (step 90 d) EG rejects no-cointegration in 9%
  (ETH), 20% (SOL, 10 windows) and 0% (XRP) of windows. The hedge ratio beta swings 0.49-1.93 (ETH), 0.37-3.03 (SOL), -0.01-1.26
  (XRP): not a stable ratio-1 relationship. Residual half-lives (median 30-43 d in rolling windows, but P10-P90 15-107 d; full-sample
  TRAIN half-lives 71-246 d, 9090 d for the SOL ln-ratio) shift by a factor of several across windows. There is no stable cointegrating pair here.
* Costs/tax: gross (zero cost, no tax) VALIDATION median Sharpe is only 0.35 and net median CAGR -4.4%; the edge was never
  large relative to Firi's 0.70%/side (~11 round trips per asset), and tax removes more on the winning legs.
* Long-only residue: the descriptive pre-tax alt-or-BTC rotation (hold BTC when not in the alt) does worse than BTC buy-and-hold
  on VALIDATION for ETH and SOL (CAGR -23% / -43% vs BTC -4%) even before tax, i.e. buying the "cheap" alt kept losing ('cheap
  got cheaper', as the prior said). XRP/BTC rotation was marginally better (+1.2% vs -4.3%, Sharpe 0.37 vs 0.19, 49 switches, pre-tax,
  optimistic cost assumption) - 1 of 3 pairs, not significant, and not a pre-registered criterion.
* Capital: results are essentially identical for 10k/50k/100k NOK (no fixed costs/min-notional bind at these sizes in the model;
  EMPIRICAL on this sim). Drawdown throttles at 10/20/30% cut validation max drawdown from 67% to 36-44% and turned mean net CAGR
  from -5% to +12.6% (10%), +3.9% (20%), +2.5% (30%) - but the overlay is only a protective de-risking of a losing position stream
  (it was not in the pre-registered selection, uses the same validation period just read, mean DD still 36-44% > the 40% limit
  at 20/30%) and it chooses between 3 post-hoc settings: treat as DESCRIPTIVE, NOT as a result. Using it to claim a pass would be p-hacking.

Falsification checklist from the prereg: validation criteria failed (yes); unstable cointegration (yes); TEST criteria not evaluated.
**Conclusion: NO_PROFITABLE_STRATEGY for long-only alt/BTC ratio mean reversion in this sample.** This does not prove no
stat-arb exists (a market-neutral long/short version on futures with funding is outside the spot-only constraint and untested;
and 2 years of validation is one regime). It does say that the long-only spot implementation tested here is not supported.

## Limitations / assumptions
ASSUMPTION: Binance USDT prices proxy NOK venues; EG critical value -3.34 is an approximation (no statsmodels in env; own ADF with
1 lag); per-asset backtests with equal-weight averaging, not a joint portfolio; SOL has a short history and survivor bias; ratio
uses USDT quotes for both legs (stablecoin basis ignored); closed-form rolling beta/half-life windows count L (x_s, x_{s-1}) pairs
(documented in module/test); DSR/bootstrap iid-based (not reached here). Descriptive sections used TRAIN+VALIDATION only.

Files: cre/hypotheses/h07_stat_arb_rotation.py, tests/test_h07_stat_arb_rotation.py, experiments/prereg/h07_stat_arb_rotation.md,
experiments/results/h07_stat_arb_rotation.{md,json}, experiments/results/h07_sensitivity.{py,md}.

# Descriptive sensitivity and diagnostics (TRAIN+VALIDATION only)
## Cointegration / half-life diagnostics (descriptive; EG 5% critical value -3.34 ASSUMED, 2-variable MacKinnon-style)

| pair | window | beta | EG ADF t | resid half-life (d) | ln-ratio half-life (d) |
|---|---|---|---|---|---|
| ETH/BTC | train (1598 d) | 1.18 | -1.96 | 201 | 305 |
| ETH/BTC | validation (730 d) | 0.90 | -2.63 | 42 | 56 |
| SOL/BTC | train (508 d) | 2.28 | -0.74 | 246 | 9090 |
| SOL/BTC | validation (730 d) | 1.78 | -1.75 | 119 | 114 |
| XRP/BTC | train (1338 d) | 0.45 | -2.86 | 71 | 187 |
| XRP/BTC | validation (730 d) | 0.81 | -2.95 | 25 | 31 |

### Rolling 365-day windows, step 90 d (train+validation data only)

| pair | #windows | frac EG t < -3.34 | median EG t | median resid half-life [P10,P90] | frac no half-life (phi>=1 or <=0) | beta median [min,max] |
|---|---|---|---|---|---|---|
| ETH/BTC | 22 | 0.09 | -1.91 | 30 [15, 103] | 0.05 | 1.12 [0.49, 1.93] |
| SOL/BTC | 10 | 0.20 | -2.07 | 43 [18, 107] | 0.00 | 1.61 [0.37, 3.03] |
| XRP/BTC | 19 | 0.00 | -2.31 | 30 [18, 45] | 0.00 | 0.67 [-0.01, 1.26] |

## Full grid: gross (zero cost, no tax) vs net (firi, tax), mean over ETH/SOL/XRP, capital 100k

| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |
|---|---|---|---|---|---|---|---|
| train | gross | 0.85 | 1.20 | 12/12 | 0.481 | 0.656 | 4.567 |
| train | firi, tax | 0.63 | 0.95 | 12/12 | 0.293 | 0.431 | 4.567 |
| train | kraken_base, tax | 0.67 | 0.94 | 12/12 | 0.286 | 0.424 | 4.567 |
| train | kraken_10k, tax | 0.69 | 0.96 | 12/12 | 0.306 | 0.436 | 4.567 |
| validation | gross | 0.35 | 0.63 | 9/12 | 0.032 | 0.204 | -0.152 |
| validation | firi, tax | 0.20 | 0.47 | 8/12 | -0.044 | 0.086 | -0.152 |
| validation | kraken_base, tax | 0.17 | 0.46 | 8/12 | -0.060 | 0.075 | -0.152 |
| validation | kraken_10k, tax | 0.23 | 0.49 | 8/12 | -0.030 | 0.096 | -0.152 |

## Runner-chosen config {'k': 1, 'mode': 'coint', 'n': 60}: capital x drawdown-throttle (firi, market, tax)

Overlay X% = drawdown throttle with limits (X/3, 2X/3, X), scales 0.5/0.25/0 (kill at X), 30-bar cooldown re-arm.

| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |
|---|---|---|---|---|---|---|
| train | 10000 | none | 0.332 | 0.95 | 0.416 | 8.3 |
| train | 10000 | 10% | 0.167 | 0.68 | 0.329 | 12.0 |
| train | 10000 | 20% | 0.253 | 0.86 | 0.299 | 9.7 |
| train | 10000 | 30% | 0.205 | 0.72 | 0.371 | 8.7 |
| train | 50000 | none | 0.333 | 0.95 | 0.415 | 8.3 |
| train | 50000 | 10% | 0.169 | 0.68 | 0.328 | 12.0 |
| train | 50000 | 20% | 0.255 | 0.87 | 0.298 | 9.7 |
| train | 50000 | 30% | 0.207 | 0.72 | 0.370 | 8.7 |
| train | 100000 | none | 0.334 | 0.95 | 0.415 | 8.3 |
| train | 100000 | 10% | 0.169 | 0.68 | 0.328 | 12.0 |
| train | 100000 | 20% | 0.255 | 0.87 | 0.298 | 9.7 |
| train | 100000 | 30% | 0.207 | 0.73 | 0.370 | 8.7 |
| validation | 10000 | none | -0.053 | 0.18 | 0.670 | 10.7 |
| validation | 10000 | 10% | 0.124 | 0.33 | 0.357 | 12.0 |
| validation | 10000 | 20% | 0.036 | 0.26 | 0.391 | 11.3 |
| validation | 10000 | 30% | 0.022 | 0.05 | 0.439 | 10.7 |
| validation | 50000 | none | -0.050 | 0.18 | 0.670 | 10.7 |
| validation | 50000 | 10% | 0.126 | 0.34 | 0.357 | 12.0 |
| validation | 50000 | 20% | 0.039 | 0.26 | 0.391 | 11.3 |
| validation | 50000 | 30% | 0.025 | 0.06 | 0.439 | 10.7 |
| validation | 100000 | none | -0.049 | 0.19 | 0.670 | 10.7 |
| validation | 100000 | 10% | 0.126 | 0.34 | 0.357 | 12.0 |
| validation | 100000 | 20% | 0.039 | 0.27 | 0.391 | 11.3 |
| validation | 100000 | 30% | 0.025 | 0.06 | 0.439 | 10.7 |

## DESCRIPTIVE pre-tax 'alt-or-BTC' rotation (chosen config; hold alt when long, else BTC) vs BTC buy-and-hold

Daily close-to-close returns, signal lagged one bar, cost = 0.80% per leg (ASSUMED all-in Firi-like one-way), a full alt<->BTC switch pays two legs (1.60%); no tax, no volume cap. Optimistic.

| pair | split | rotation CAGR | BTC B&H CAGR | alt B&H CAGR | rotation Sharpe | BTC Sharpe | switches |
|---|---|---|---|---|---|---|---|
| ETH/BTC | train | 0.366 | 0.722 | 0.770 | 0.80 | 1.08 | 20 |
| SOL/BTC | train | 2.821 | 1.741 | 16.084 | 2.09 | 1.72 | 2 |
| XRP/BTC | train | 0.129 | 0.531 | -0.019 | 0.56 | 0.96 | 28 |
| ETH/BTC | validation | -0.231 | -0.043 | -0.212 | -0.15 | 0.19 | 38 |
| SOL/BTC | validation | -0.432 | -0.043 | -0.226 | -0.24 | 0.19 | 26 |
| XRP/BTC | validation | 0.012 | -0.043 | -0.139 | 0.37 | 0.19 | 49 |

# Skeptic review

Independent review (skeptic). Nothing in the strategy or prereg was edited.

* Prereg integrity: PROOF the sha256 of the prereg file (4e2789fc...a503a16) equals the registry `prereg` row; no amendment files; `prereg_modified_since_first` is false.
* Look-ahead/leakage: re-implemented independently. EMPIRICAL (ETH/SOL/XRP, 2 configs each, truncation at 4 cut points): `signal()` on truncated data equals the full-data signal prefix exactly (0 mismatches), so no future rows enter. A hand-written ratio z-score (rolling window, ddof=1) matches the code at the probed date. Partner BTC is reindexed without fill. No leakage found.
* TEST split: registry has 0 rows with split=test; the sensitivity script uses TRAIN and VALIDATION only. Test used zero times (and so not "once", which is correct given the validation fail).
* Trial count: 12 configs, registry shows 36 train runs plus 3 validation runs for the chosen config. n_trials=12 is right. DSR was not reached, so it is moot.
* Reproduction: registry validation rows give Sharpe 0.282 / -0.322 / 0.597 and net CAGR 2.7% / -41.6% / 24.0% (ETH/SOL/XRP), mean Sharpe 0.186, mean CAGR -4.9%, mean max drawdown 67%, matching the report. Tests: 10 passed in the h07 test file.
* Caveats the author understates or that the reader should keep in mind:
  - VALIDATION has been looked at extensively by the post-hoc sensitivity/throttle analyses (descriptive only, no selection). The validation window is now burned for any h07 variant; a new variant needs a fresh holdout, not a re-look.
  - The 'excess CAGR vs B&H' pass (+10.3pp) is an artefact of the 2022-23 alt bear market. EMPIRICAL, one regime. It is not evidence of edge.
  - Result is very dispersed per asset (XRP +24%, SOL -42%) from only ~11 trades each; with n this small, even the -4.9% mean has a wide uncertainty band. The honest reading is "no evidence of edge", not "evidence of no edge".
  - SOL TRAIN has only ~17 months, and SOL/XRP are survivors; this flatters TRAIN and cannot rescue a failed validation.
  - The chosen config's TRAIN Sharpe 0.95 vs validation 0.19, with all 12 configs positive on TRAIN, is consistent with beta in a bull market, not stat-arb skill. This is an inference, not proven.
* Conclusion strength: "failed pre-declared validation, TEST untouched, NO_PROFITABLE_STRATEGY" is supported. Statements that cointegration is "weak and unstable" rest on a hand-rolled ADF with approximate critical value and are EMPIRICAL/descriptive only. The conclusion applies only to long-only spot alt-vs-BTC ratio reversion on Binance USDT proxies and says nothing about long/short futures stat-arb.
* Cost/tax realism: Firi costs and 22% tax with loss carry-forward are plausible ASSUMPTIONS; the gross (no cost, no tax) validation median Sharpe of 0.35 shows the failure is not just cost drag.

Verdict: result trustworthy; no leakage, prereg intact, test unused, trial count correct. Adjusted conclusion: no evidence of a profitable long-only alt/BTC mean-reversion rotation; failure is robust to cost and tax assumptions, but small-sample and single-path caveats apply.
