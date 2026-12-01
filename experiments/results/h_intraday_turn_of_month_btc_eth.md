# Result: h_intraday_turn_of_month_btc_eth

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `explore` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `7b131833f777d91b` (first seen: False) | FX assumed (not ECB): False

Long BTC/ETH spot only during the last 3 calendar days of each month, flat otherwise (daily bars).

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (1 configs; selection metric `sharpe`, chosen {'window': 3})
| params | score |
|---|---|
| {'window': 3} | -0.066 |

## VALIDATION (chosen params {'window': 3}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -0.334 | False |
| min_net_cagr | 0.04 | -0.066 | False |
| min_excess_cagr_vs_bh | 0.0 | 0.018 | True |
| max_drawdown | 0.4 | 0.201 | True |
| min_round_trips | 15 | 24.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.076 | -0.439 | 0.207 | 24 | 0.002 | 0.020 |
| ETH | -0.056 | -0.230 | 0.194 | 24 | -0.169 | 0.005 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Supplementary validation gate (experiments/scripts/h_tom_validation.py; TRAIN and VALIDATION only, TEST untouched)
Mean over BTC/ETH, net of costs and 22% tax, capital 100,000 NOK, window=3 (single pre-registered point, no tuning).
| split / preset | net CAGR | Sharpe | B&H CAGR | vol-matched B&H CAGR | cash |
|---|---|---|---|---|---|
| TRAIN firi | BTC -9.5%, ETH +1.8% | -0.33 / +0.19 | +66.7% / +71.3% | +20.7% / +22.4% | 0 |
| TRAIN kraken_base | BTC -14.3%, ETH -3.3% | -0.56 / -0.00 | +66.5% / +71.1% | +20.7% / +22.3% | 0 |
| VAL firi | BTC -7.6%, ETH -5.6% | -0.44 / -0.23 | +0.2% / -16.9% | +2.0% / +0.5% | 0 |
| VAL kraken_base | BTC -12.5%, ETH -10.7% | -0.79 / -0.53 | +0.1% / -17.0% | +1.9% / +0.4% | 0 |

Verdict: the strategy loses money net of costs and tax on both assets and both venues in TRAIN (except ETH/Firi, +1.8%, still far below cash hurdle
and B&H) and VALIDATION. It "beats" B&H in VALIDATION only because B&H was flat/negative in 2022-2023; it loses to cash and to vol-matched B&H.
Gross edge (~0.8-2% per month) is eaten by ~1.4% (Firi) to ~2% (Kraken base) round-trip cost, 24 round trips in validation. Status: not_profitable.
TEST was not touched (no test_lock for this id). DSR trial count (family `explore`): 242 distinct (hypothesis, params) configurations. Tags: all numbers EMPIRICAL (single path);
cost presets ASSUMPTION.

## Skeptic review
Independent re-check (separate code, Binance 1h open resampled to daily open, rows before 2024-01-01 only; TEST not touched).
- Look-ahead/leakage: the signal is calendar-only (days_in_month, day), no price input. The re-implementation of enter at open of D-2, exit at open of day 1 gives the same trade set (24 val trades per asset). No leakage found. EMPIRICAL.
- Gross edge re-computed: BTC +90 bps/trade TRAIN (t=1.28, n=53), +57 bps VAL (t=1.06, n=24); ETH +150 bps TRAIN (t=1.92), +74 bps VAL (t=0.96). Prereg quoted +78/+77 (BTC) and +211/+94 (ETH) month-block figures; definitions differ slightly, but the conclusion is the same: no gross edge significant even before the ~170+ exploration looks, and well below the 140+ bps Firi round trip. EMPIRICAL.
- Arithmetic: mean Sharpe (-0.439-0.230)/2 = -0.334 and mean CAGR (-7.6-5.6)/2 = -6.6% match the table. Trials: registry now shows 285 distinct explore configs (author reported 242; the count grows as other hypotheses log). Immaterial here because no DSR was computed and the null stands under any N.
- TEST: no test_lock record for this id (the only test_lock is h00); no 'test' run rows for it. TEST used 0 times. Prereg hash matches the registry prereg record (7b131833...).
- Weak points (do not change the verdict): window=3 was picked after seeing pre-2024 data (declared); the registry holds duplicate run rows for the same config (the validation script re-logged runs), harmless to the distinct-trial count; "beats B&H" in VAL (+1.8% excess) is an artefact of a flat/negative 2022-23 benchmark and must not be quoted as a positive; vol-matched B&H and cash both win. Cost presets are ASSUMPTION; Binance USDT is a proxy for NOK venues; cash earns 0 (a nonzero cash rate would only worsen the strategy).
- Conclusion: NO_PROFITABLE_STRATEGY is trustworthy and is not over-claimed. A weaker residual statement: a turn-of-month effect in crypto is not distinguishable from zero in 2017-2023, and cannot cover spot costs. No forking paths seen (single grid point, TEST unopened).
