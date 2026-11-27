# Result: h01_trend

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `trend` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `50959749f3cbe41e` (first seen: True) | FX assumed (not ECB): False

Long/flat SMA/EMA crossover, Donchian breakout and vol-scaled EWMAC on BTC/ETH daily bars.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (20 configs; selection metric `sharpe`, chosen {'model': 'ewmac', 'n': 50})
| params | score |
|---|---|
| {'model': 'sma', 'n': 10} | 0.506 |
| {'model': 'sma', 'n': 20} | 1.005 |
| {'model': 'sma', 'n': 50} | 1.093 |
| {'model': 'sma', 'n': 100} | 0.896 |
| {'model': 'sma', 'n': 200} | 0.693 |
| {'model': 'ema', 'n': 10} | 0.539 |
| {'model': 'ema', 'n': 20} | 1.029 |
| {'model': 'ema', 'n': 50} | 1.081 |
| {'model': 'ema', 'n': 100} | 0.816 |
| {'model': 'ema', 'n': 200} | 0.504 |
| {'model': 'donchian', 'n': 10} | 0.611 |
| {'model': 'donchian', 'n': 20} | 1.216 |
| {'model': 'donchian', 'n': 50} | 0.971 |
| {'model': 'donchian', 'n': 100} | 0.839 |
| {'model': 'donchian', 'n': 200} | 0.677 |
| {'model': 'ewmac', 'n': 10} | 0.788 |
| {'model': 'ewmac', 'n': 20} | 1.111 |
| {'model': 'ewmac', 'n': 50} | 1.258 |
| {'model': 'ewmac', 'n': 100} | 0.991 |
| {'model': 'ewmac', 'n': 200} | 0.523 |

## VALIDATION (chosen params {'model': 'ewmac', 'n': 50}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -0.009 | False |
| min_net_cagr | 0.04 | -0.037 | False |
| min_excess_cagr_vs_bh | 0.0 | 0.047 | True |
| max_drawdown | 0.4 | 0.278 | True |
| min_round_trips | 3 | 8.500 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.005 | 0.144 | 0.236 | 8 | 0.002 | 0.023 |
| ETH | -0.079 | -0.163 | 0.319 | 9 | -0.169 | -0.015 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

---
# h01 analyst summary (covers h01_trend daily and h01_trend_1h hourly; written after the runner output)

**Verdict: NO_PROFITABLE_STRATEGY. Both preregistrations (daily, hourly) failed their pre-declared VALIDATION criteria, so the
TEST split (2024-01-01..) was never opened for h01 (no test_lock in registry). No amendments were made; preregs unchanged
(sha256 daily 50959749..., hourly d70e8843...).** Hourly detail: `h01_trend_1h.md`; descriptive sensitivity:
`h01_sensitivity.json` (script `experiments/scripts/h01_sensitivity.py`; TRAIN and VALIDATION only, descriptive, not trials).

## Setup (PROOF/EMPIRICAL tags)
* ASSUMPTION: trend persistence in crypto. Grid: 4 models (sma, ema, donchian, ewmac) x 5 speeds = 20 configs per interval,
  40 trials in family `trend`. Daily n in {10..200} days; hourly n in {24..2160} hours. 4h bars not tested (no loader).
* Selection on TRAIN (to 2021-12-31), Firi costs, tax on, 100k NOK, mean Sharpe over BTC/ETH. Chosen: daily ewmac n=50
  (train Sharpe 1.26); hourly ewmac n=720 (train Sharpe 1.36). EMPIRICAL (n=2 assets, ~4.4 years train).

## Validation (2022-2023, 2 yrs, Firi costs, after tax) EMPIRICAL
| | net Sharpe | net CAGR | B&H CAGR | max DD | round trips (avg) | verdict |
|---|---|---|---|---|---|---|
| daily ewmac n=50 | -0.01 (need 0.5) | -3.7% (need 4%) | -7.4% (BTC 0.2%, ETH -16.9%) | 27.8% | 8.5 | FAIL (Sharpe, CAGR) |
| hourly ewmac n=720 | -0.30 | -12.6% | -7.6% | 45.6% | 13 | FAIL (4 of 5) |

Daily beat buy-and-hold by +4.7 pp CAGR (it lost less in the 2022 bear), but earned nothing in absolute terms: it was flat/
slightly negative after costs and tax, below the 4% cash hurdle.

## Fragility and cost findings (EMPIRICAL, full grid, descriptive)
* Validation, 100k NOK, mean BTC/ETH: of 20 daily configs only 2 had positive net CAGR under Firi costs (max Sharpe 0.27;
  none reached 0.5; 1 config above 4% CAGR under Firi, 0 under Kraken base). Hourly: 1 of 20 positive (max Sharpe 0.30).
  So the failure is not an unlucky selection: essentially the whole grid failed on validation. Train-to-validation Sharpe
  collapse for the best configs (1.26 -> -0.01; 1.36 -> -0.30) is consistent with regime dependence (2020-21 bull trends
  versus 2022 chop/crash) and/or train overfit; one cannot separate them with this sample.
* Hourly turnover decides everything (EMPIRICAL, TRAIN, Firi): n=24h turns the book ~278x/yr (cumulative fees ~109k NOK on
  100k capital) -> train Sharpe -2 to -4; n=72h ~99x/yr -> Sharpe about -0.4; only n>=720h (about 9x/yr or less) was net positive on
  TRAIN. Fast variants (daily n=10 and hourly n<=72) are net-negative or near zero under both venues; no frequency cap was
  imposed and costs eliminated the fast end on their own.
* Firi vs Kraken base costs: small differences for slow variants (e.g. daily sma n=50 train CAGR 68% vs 65%); fast variants worse on
  Kraken because of the 0.80% taker. Neither cost set rescues any validation result.
* Capital 10k/50k/100k: results nearly identical (daily chosen val Sharpe -0.02/-0.01/-0.01; CAGR -4.0/-3.7/-3.7%); at 10k the
  100 NOK min notional and lot sizes matter negligibly. Capital size is not the binding constraint; the signal is.
* Drawdown overlay 10/20/30% (descriptive): daily chosen val max DD 27.8% -> 12.1%, CAGR -3.7% -> -2.9% (Sharpe computed on
  the throttled path is lower, -0.27, because exposure is cut after losses and the series is mostly flat); on TRAIN CAGR fell
  47% -> 32% for DD 35% -> 30%. Hourly overlay raised fees (re-scaling churn). Overlay reduces drawdown but does not create edge.

## What this does and does not show
* EMPIRICAL: on a 2022-2023 window including the 2022 crash and chop, daily/hourly long/flat trend rules on BTC/ETH did not clear
  a 4% hurdle net of Firi costs and Norwegian tax; selected configs lost Sharpe out of sample. The pre-declared test was not run.
* NOT shown: that trend following has no edge in 2024+ (test untouched, deliberately), at other venues/horizons (4h), or that
  a 2-year window is representative. Absence of evidence on one 2-year, 2-asset path. Trial count 40 (plus the h00 plumbing run).
* ASSUMPTIONS: cost presets are scenarios; USDT prices proxy NOK venues; cash earns 0% in the engine while the criteria use a 4%
  hurdle; iid-based PSR/DSR not reached (not computed because test was not run); the researcher knows the broad BTC history.

## Reproduce
`python3 -m cre.runner h01_trend; python3 -m cre.runner h01_trend_1h; python3 experiments/scripts/h01_sensitivity.py`;
unit tests `tests/test_h01_trend.py` (causality, future-shock look-ahead, trend up/down, grid size).


---
## Skeptic review

Reviewer: independent skeptic (did not edit strategy or prereg). Tags: PROOF / EMPIRICAL / ASSUMPTION.

**Verdict on the result: trustworthy. Conclusion NO_PROFITABLE_STRATEGY on this sample is supported; it is correctly worded as "no evidence", not "proof of no edge".**

Checks performed
* Prereg integrity (EMPIRICAL): sha256 of experiments/prereg/h01_trend.md (50959749...) and h01_trend_1h.md (d70e8843...) match the registry records (lines 33, 77). Each prereg record precedes all its run records and its verdict. No amendment records for h01.
* Test split (EMPIRICAL): registry has no test_lock for h01_trend or h01_trend_1h; only train (40 runs each = 20 configs x 2 assets) and validation (2 each) runs exist. TEST was never opened, so "used only once" holds trivially.
* Look-ahead (EMPIRICAL, independent re-implementation): I re-wrote the daily ewmac n=50 signal from the prereg text. Truncating the series at bar 2000 gives identical signals (max diff 0.0) for BTC and ETH, so it is causal. I also built my own open-execution backtest (signal at close t-1, trade at open t). It reproduces the same qualitative result. The tests (18 in test_h01_trend.py) pass.
* Re-run (EMPIRICAL, USD prices, pre-tax, validation 2022-23): BTC Sharpe 0.57 with zero fees and 0.37 with 0.7%/side. ETH Sharpe 0.18 and -0.02. Mean across the two assets is about 0.37 with zero costs and 0.18 with fees. That is below the 0.5 threshold even with NO costs. The failure is therefore not an artefact of cost or tax modelling. The author's lower numbers (-0.01) come from added spread/slippage, NOK conversion and tax, as expected.
* Trial count: 40 (20 daily + 20 hourly) is correct. Unlogged sensitivity variants (capital, overlay) would add trials if a test were ever run. DSR was not computed, which is fine.
* Survivorship: only BTC/ETH, chosen as the largest assets ex ante and not selected on results; survivorship risk is not eliminated (ASSUMPTION), but it would flatter trend, so the negative result is conservative.

Issues found (none change the verdict)
1. Reporting typo: the summary table says daily buy-and-hold CAGR is -7.4%. The BTC (0.2%) and ETH (-16.9%) figures average to -8.4%, which matches the stated +4.7pp excess (-3.7% minus -8.4%). -7.4% is wrong.
2. The hourly prereg was registered a few seconds after the daily verdict, so it was not blind to the daily failure. Its grid and criteria are still pre-declared, and it also failed, so no inflation of a positive claim results.
3. Positive Sharpe alongside negative CAGR for buy-and-hold ETH (Sharpe 0.10, CAGR -16.9%) is an arithmetic-mean volatility-drag artefact. Beating B&H is a weak criterion in a bear window, as the author already notes.
4. The tax and cost setup is conservative, not generous: Firi 0.70% fee plus 15 bp half-spread and 5 bp slippage, 22% tax with cash drag. The cost preset is an ASSUMPTION, but my zero-cost run shows costs are not decisive.
5. The test period 2024+ and 4h bars remain untested. "Not profitable" applies to 2017-2023 daily/hourly long/flat trend only. Findings rest on 2 assets and one 2-year validation window (EMPIRICAL, low power).

Adjusted conclusion: keep NO_PROFITABLE_STRATEGY for the pre-registered scope, fix the -7.4% typo to -8.4%, and read it as "no evidence of a net edge in validation", with TEST still unopened.
