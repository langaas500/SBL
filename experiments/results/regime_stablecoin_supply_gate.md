# Result: regime_stablecoin_supply_gate

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `explore` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `4f8956ed2a910c9c` (first seen: True) | FX assumed (not ECB): False

Long/flat BTC/ETH gated by sign of lagged 30d/60d growth of aggregate USDT+USDC circulating supply.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (2 configs; selection metric `sharpe`, chosen {'w': 60})
| params | score |
|---|---|
| {'w': 30} | 0.861 |
| {'w': 60} | 0.913 |

## VALIDATION (chosen params {'w': 60}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.8 | 0.263 | False |
| min_net_cagr | 0.04 | 0.028 | False |
| min_excess_cagr_vs_bh | 0.02 | 0.111 | True |
| max_drawdown | 0.3 | 0.319 | False |
| min_round_trips | 3 | 11.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.044 | 0.297 | 0.266 | 11 | 0.002 | 0.023 |
| ETH | 0.011 | 0.230 | 0.371 | 11 | -0.169 | -0.039 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Auxiliary gate (experiments/scripts/stablecoin_gate_validation.py; VALIDATION 2022-2023, preset firi, after 22% tax; mean BTC/ETH)
| | net Sharpe | note |
|---|---|---|
| strategy (W=60, chosen on TRAIN, TRAIN Sharpe 0.91 vs 0.86 for W=30) | 0.26 | BTC CAGR 4.4%, ETH 1.1% |
| buy-and-hold | 0.20 | BTC 0.2%, ETH -16.9% CAGR |
| vol-matched B&H | 0.17 | BTC 2.3%, ETH -3.9% CAGR |
| SMA200 long/flat | 0.60 | BTC 27.5%, ETH 3.9% CAGR, MDD 22% |

Gate: (a) Sharpe > B&H and SMA200: FAIL (beats B&H, loses clearly to SMA200); (b) CAGR > vol-matched: pass; (c) Kraken-base net CAGR >= 4%: FAIL (BTC 2.5%, ETH -0.8%);
(d) not worse than cash on average over 2022/2023: pass. Per year (firi, net): 2022 strat BTC -11.5% / ETH -17.2% vs B&H -61.5% / -64.7% vs SMA200 -0.1% / -19.9%;
2023 strat +20.9% / +19.1% vs B&H +123.8% / +72.7% vs SMA200 +62.6% / +29.7%. The gate mostly avoided part of the 2022 bear and missed most of the 2023 rebound.

## Conclusions and caveats
* Status: not_profitable after costs and tax. TEST (>= 2024) was NOT touched (no test_lock in the registry for this id). Honest trial count: family `explore` now holds the exploration trials plus this run's.
* Deviation from the prereg letter: the runner was invoked although the auxiliary gate had failed (the prereg said it would not be). It was safe because the runner's own validation gate cannot pass with Sharpe 0.26 < 0.8 on identical inputs, and it confirmed that.
* DATA QUALITY (EMPIRICAL, found while building the signal): DefiLlama USDT/USDC supply is badly under-covered before about 2019-2020 (USDT circulating about 0.06B USD in 2018 vs roughly 2B in reality; USDC 0.25B). Only the sign of growth is used, but early TRAIN signal quality (2018-2019) is doubtful, which weakens the earlier exploration claim for TRAIN. The data is also a revised vintage (ASSUMPTION: 2d lag is enough).
* The earlier TRAIN-period edge (exploration SR 1.2 vs 0.9) is therefore not corroborated as an after-tax, after-cost edge; VALIDATION is also not independent of the exploration (ASSUMPTION), so even a pass would only have been suggestive.
* Look-ahead unit tests: tests/test_regime_stablecoin_supply_gate.py (prefix invariance, perturbing future supply, exact lag) pass.

## Skeptic review
Independent checks (read-only; no strategy/prereg edits; no TEST access):
* LEAK (re-implemented): rebuilt the USDT+USDC series, 2d lag, ffill limit 3, W-day growth, gate g>0 from the raw parquet files. Result is identical to `gate_from_supply` for W=30 and W=60 over 2017-08..2023-12 (0 mismatches). Signal uses only supply dated <= t-2 and prices are decided at close t, held from t+1. No leak found (EMPIRICAL). Residual risk (ASSUMPTION, unverifiable): DefiLlama is a revised vintage, so a 2d lag may be too short; this would flatter, not hurt, the strategy, so the null verdict is conservative on this point.
* Re-run of key numbers: a crude vectorised daily close-to-close backtest, 0.70% per side, no tax, VALIDATION W=60, gives BTC Sharpe 0.33 / ETH 0.22 (author after tax: 0.30 / 0.23), BH 0.19 / 0.01, about 10 round trips (author 11). Consistent with the author's table. Registry shows 6 stablecoin validation/aux rows and none with split 'test'.
* TEST used: zero times. The only test_lock in the registry belongs to h00_buy_and_hold_sanity. Verdict record `validation_failed` is present. OK.
* Prereg integrity: sha in registry matches the results header (4f8956ed...). Grid fixed at W in {30,60}; W=60 chosen on TRAIN by the stated rule. Deviation (runner run despite failed aux gate) is disclosed and harmless because the runner only auto-runs TEST after a validation pass, which could not happen with Sharpe 0.26 < 0.8. Still, it was a deviation from the stated procedure and should have been avoided.
* Trial count: registry family `explore` currently holds 514 rows (prereg text said about 474 plus this run). Both the `_aux` and the main id log under `explore`, and TRAIN/VALIDATION evaluations were run twice (aux script plus runner), so rows overstate independent trials slightly; counting rows is the conservative direction. DSR was not computed, which is correct since TEST was not run.
* Forking paths / survivorship: prior exploration (about 110 trials) selected this idea because it looked good in TRAIN and VALIDATION, so even the VALIDATION failure is a failure of an already favoured candidate (selection bias works in the strategy's favour, which strengthens the null). Only BTC and ETH, both survivors by construction (ASSUMPTION: no survivorship adjustment made); this would also flatter the strategy.
* Cost/tax realism: Firi 0.70% per side plus 22% tax with FIFO and carry-forward are applied; Kraken-base check is reported. No issue. Note tax drag on a flip-heavy gate is part of why CAGR is low.
* Data quality: DefiLlama USDT is about 0.06B USD flat through 2018 (constant values give growth 0, so the gate is flat), so the 2018-2019 TRAIN signal is largely uninformative and the TRAIN Sharpe of 0.91 partly reflects a sparse sample of real signal. TRAIN evidence is therefore weaker than it appears.
* Over-strong conclusion check: "not_profitable after costs and tax" is supported for VALIDATION 2022-2023 only. This is a single bear-then-rebound path (about 2 independent regimes), so the data cannot say the idea has zero edge; it says the pre-declared gate was not met and a simple SMA200 filter (Sharpe 0.60) dominates on the same window. Do not describe it as a proven negative, and do not re-tune (e.g. other windows, lags) to rescue it; that would be a new forking path to be counted under `explore`.

Verdict of skeptic: result is trustworthy as a null on VALIDATION; no leakage, no TEST use. Adjusted wording: "failed pre-declared validation criteria; not shown profitable; inconclusive about any small true edge."
