# Result: h02_tsmom_voltarget

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `trend_vt` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `376e4a9dcee254eb` (first seen: True) | FX assumed (not ECB): False

TSMOM (sign of L-day return) x min(1, target_vol/realised_vol_30d), with 10/20/30% drawdown throttle (0.5/0.25/kill, 30-bar re-arm). Long/flat, no leverage.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (9 configs; selection metric `sharpe`, chosen {'L': 30, 'target_vol': 0.6})
| params | score |
|---|---|
| {'L': 30, 'target_vol': 0.4} | 0.886 |
| {'L': 30, 'target_vol': 0.6} | 0.933 |
| {'L': 30, 'target_vol': 0.8} | 0.854 |
| {'L': 90, 'target_vol': 0.4} | 0.827 |
| {'L': 90, 'target_vol': 0.6} | 0.889 |
| {'L': 90, 'target_vol': 0.8} | 0.857 |
| {'L': 180, 'target_vol': 0.4} | 0.513 |
| {'L': 180, 'target_vol': 0.6} | 0.621 |
| {'L': 180, 'target_vol': 0.8} | 0.417 |

## VALIDATION (chosen params {'L': 30, 'target_vol': 0.6}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.3 | -0.427 | False |
| min_net_cagr | 0.0 | -0.055 | False |
| max_drawdown | 0.45 | 0.256 | True |
| min_round_trips | 4 | 28.500 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.011 | 0.151 | 0.255 | 27 | 0.002 | 0.024 |
| ETH | -0.121 | -1.006 | 0.257 | 30 | -0.169 | -0.001 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Honest summary (added by the author after the runner finished; prereg unchanged)
* EMPIRICAL (VALIDATION 2022-2023, BTC+ETH, params chosen on TRAIN: L=30, target_vol=0.6): Sharpe -0.43, net CAGR -5.5% (firi, after
  22% tax). Both required criteria (Sharpe >= 0.3, CAGR >= 0) FAILED, so TEST (2024+) was never touched and no TEST lock was taken.
  Verdict: NOT SUPPORTED / no profitable strategy found.
* The overlay did reduce risk: max drawdown 25.6% vs. 59.5% without throttle (descriptive). It cut losses vs. buy-and-hold on ETH
  (-12.1% vs -16.9% CAGR) but did not turn a profit, and ETH Sharpe was -1.0 (27-30 round trips in two years: whipsaw plus tax).
* TRAIN Sharpe of 0.4-0.9 across all 9 grid points was in-sample on 2017-2021, a period dominated by a few strong trends, so it
  carried no information about 2022-23 (EMPIRICAL, single path).
* DESCRIPTIVE sensitivity on VALIDATION only (never used for selection; script `experiments/results/h02_sensitivity_validation.py`).
  Mean over BTC/ETH, params fixed. Capital barely matters (fees are proportional; only min notional/lot differ):

| capital NOK | cost preset | overlay | net CAGR | Sharpe | maxDD |
|---|---|---|---|---|---|
| 10k / 50k / 100k | firi | throttle 10/20/30 | -5.8% / -5.6% / -5.5% | -0.45 / -0.43 / -0.43 | 25.6% |
| 10k / 50k / 100k | kraken_base | throttle 10/20/30 | -7.4% | -0.56 | 28.0% |
| 10k / 50k / 100k | kraken_10k | throttle 10/20/30 | -3.9% | -0.31 | 23.6% |
| 100k | firi | none (limits disabled) | -16.6% | -0.27 | 59.5% |
| 100k | kraken_base | none | -21.7% | -0.43 | 63.2% |

  Drawdown-limit variants other than 10/20/30 were not run (the prereg fixed them). The throttle lowers drawdown but, here, did
  not rescue returns; the Sharpe is similar with and without it, so no evidence of risk-adjusted benefit beyond lower drawdown.
* Trial accounting: 9 trials logged in the registry for family `trend_vt`. No amendments were made to the prereg.
* Limitations: only two assets and one validation window (a bear/recovery regime); a negative validation on 2 years is weak
  evidence against a trend effect in general, but the pre-declared bar was not met and no tuning followed.

## Skeptic review
Independent skeptic (did not edit strategy or prereg). Verdict: result TRUSTWORTHY as a negative result; one wording issue.
* Look-ahead (EMPIRICAL, BTC+ETH): signal computed on full history vs history truncated at 2023-12-31 differs by 0.0; scaling all prices after 2022-06-30 by 3.7x leaves signals up to that date unchanged; an independent re-implementation of trend/vol/weight matches `raw_weight` exactly (diff 0.0). The throttle reads shadow equity up to t only (code read). No leakage found.
* Prereg integrity: file sha256 equals the registry entry (376e4a9d...); no amendments; prereg row precedes runs in the registry. Caveat: prereg registration and runs were ~0.2 s apart in one script, so "written before any run" rests on the author's statement and git history, not on the registry timestamps.
* TEST split: no test runs or test_lock for h02 in the registry; data is truncated by `visible_until("validation")`. Used zero times.
* Re-run (EMPIRICAL): validation BTC CAGR 1.09%, Sharpe 0.151, maxDD 25.5%, 27 RT; ETH -12.12%, Sharpe -1.006, 30 RT; means Sharpe -0.427, CAGR -5.5%. Reproduces exactly. Tests: h02 file has 4 tests (author's "57" is presumably the whole suite).
* Trials: 9 configs x 2 assets = 18 train rows = 9 trials for `trend_vt`; correct. DSR was not reached, so moot.
* Wording issues: (1) the summary says throttle Sharpe is "similar" to no-throttle; actually -0.43 vs -0.27, i.e. the throttle did not help Sharpe, only drawdown (and CAGR -5.5% vs -16.6%). (2) Strategy CAGR was below vol-matched B&H on BOTH assets (BTC 1.1% vs 2.4%; ETH -12.1% vs -0.1%), which the summary omits; the "cut losses vs B&H" ETH claim compares with unmatched B&H only. (3) "mainly through lower drawdown" in the hypothesis is supported only vs the no-overlay variant, not vs B&H.
* Costs/tax: presets are ASSUMPTIONS; Binance USDT is a proxy; shadow-equity throttle is frictionless. None favours the strategy, and 2 years of validation, one regime, is weak evidence about trend in general. Selection rule used a TRAIN window dominated by 2017-21 trends, so selection was not informative (author notes this).
* Cherry-picking: none found; the sensitivity is labelled descriptive and post-hoc.
