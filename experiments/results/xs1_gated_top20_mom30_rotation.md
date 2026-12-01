# Result: xs1_gated_top20_mom30_rotation

**Verdict: NO_PROFITABLE_STRATEGY (relative to gated BTC). Pre-registered VALIDATION criteria failed; the TEST split was NOT touched and `cre/runner.py` was not invoked (no `test_lock` record).**

Prereg `experiments/prereg/xs1_gated_top20_mom30_rotation.md` (sha256 bb1d86a7e9f3f42f, unmodified). Family `explore`; registry now holds 285 distinct
`explore` trials (497 across all families, so any DSR would be even stricter). Code: `cre/hypotheses/xs1_gated_top20_mom30_rotation.py`,
driver `experiments/scripts/xs1_run.py`, look-ahead tests `tests/test_xs1_gated_top20_mom30_rotation.py` (6 pass: truncation invariance,
future-perturbation invariance, next-close entry / 7-day blocks, execution-day shock not used in the pick, lag-1 rank, <8 eligible = cash).
Raw numbers: `experiments/results/xs1_precheck_validation.json`.

## Setup actually run (EMPIRICAL on the single historical path; costs ASSUMPTION)
Weekly decision, 7 phases (weekday), top-4 by 30d return among PIT top-20 (lag-1 mcap) with Binance-USDT tradability proxy, BTC close > MA100 gate,
entry at the next daily close, 7-day hold. Engine costs + 22% tax (FIFO, loss carry-forward, latent tax included) via `cre/backtest.py`/`cre/tax.py`;
rotation turnover cost embedded at Firi 0.90%/side (venue F) or Kraken-base 1.13%/side (venue K). Mean weekly turnover sum|dw| = 0.74 when held,
i.e. about 0.67% (Firi) of equity per rotation week. Gated BTC = same MA100 gate, same phases, same next-close entry, same venue engine costs and tax.

## Numbers: mean over the 7 phases, after costs and tax (net CAGR)
| split | venue | xs1 | gated BTC | excess (min..max phase) | BTC B&H | vol-matched BTC | xs1 Sharpe | xs1 maxDD |
|---|---|---|---|---|---|---|---|---|
| TRAIN <=2021 | Firi | +38.7% | +36.5% | +2.1pp (-5.8..+17.4) | +66.7% | +61.1% | 0.82 | 0.62 |
| TRAIN <=2021 | Kraken | +32.9% | +35.3% | -2.4pp (-9.4..+12.1) | +66.5% | +60.9% | 0.76 | 0.63 |
| VALIDATION 2022-23 | Firi | +1.6% | +4.3% | -2.7pp (-14.7..+8.2) | +0.2% | +1.8% | 0.27 | 0.53 |
| VALIDATION 2022-23 | Kraken | -2.5% | +3.2% | -5.7pp (-17.4..+4.9) | +0.1% | +1.6% | 0.18 | 0.56 |

Cash (0%) beats xs1 on Kraken costs in VALIDATION; tax-free xs1 would be +3.0% (Firi) and -1.6% (Kraken), i.e. still not above the 4% hurdle.
Per phase (Firi, VALIDATION): xs1 minus gated BTC = -0.5, -7.0, -14.7, -0.7, +8.2, -1.4, -3.0 pp; only phase 4 beat gated BTC by 3pp or more
(+8.2pp, a year in which both lose money). Phase dispersion (about +/-10pp) is larger than any mean edge, as warned in the prereg.

## Pre-declared VALIDATION checks (all required)
| check | Firi | Kraken |
|---|---|---|
| every phase >= gated BTC + 3pp | FAIL | FAIL |
| mean excess >= +3pp | FAIL (-2.7pp) | FAIL (-5.7pp) |
| mean net CAGR >= 4% | FAIL (1.6%) | FAIL (-2.5%) |
| beats BTC B&H and vol-matched BTC | FAIL (1.6% vs 1.8%) | FAIL |
| runner: mean Sharpe >= 0.5 | FAIL (0.27) | n/a |
| runner: mean round trips >= 2 / max DD <= 0.6 | pass / pass | n/a |

## Interpretation
* The TRAIN permutation-style advantage (momentum picks over random picks) does not survive turnover cost: the TRAIN excess over gated BTC is +2.1pp on
  Firi and -2.4pp on Kraken costs, below the 3pp bar even in-sample, and negative on average out-of-TRAIN. Most of what xs1 earns is the BTC trend gate
  (EMPIRICAL: gated BTC earns 36% of TRAIN and 4% of VAL on its own) plus a high-beta alt tilt (the always-on rotation lost about 13% CAGR on average in VALIDATION).
* The decisive comparator, gated BTC, is better or equal on average in both venues and both out-of-sample years of VALIDATION. Nothing here supports
  trading the rotation instead of the simple gate; and the gate itself (about +4% net in 2022-23) is not clearly better than cash/deposit after tax.
* Tax: the engine realises rotation gains late (deferral benefit to the strategy), so a per-coin weekly-realisation tax would only lower xs1; the
  cross-check was therefore not run (it cannot change a failing verdict).
* TEST was never opened for this hypothesis; no DSR on TEST exists. Not a statement about 2024+ performance.

## Limitations (stated in advance and confirmed)
Binance-USDT tradability proxy (no historical Kraken/Firi listing data; Firi lists far fewer coins); 23 top-20-ever coins have no Binance USDT file
(e.g. miota, bsv, cro, ht, okb, leo, kas, mnt, tao) and are excluded, a symbol-mapping limitation not tuned; CoinMetrics rank is a revised vintage
(lag-1 used); 7 phases are strongly dependent; Binance prices proxy NOK venues; one historical path. Status: not tradable-research-only issue; spot long/flat is
tradable via Kraken, but the idea failed its own bar. Claims: results EMPIRICAL; cost levels and tradability proxy ASSUMPTION; look-ahead freedom of the signal PROOF-by-test (unit tests), not by construction.

## Skeptic review
Reviewer: independent skeptic. Strategy files and prereg not edited. Findings:
* Prereg integrity (verified): sha256 of the prereg file equals the registry value bb1d86a7e9f3f42f...; no `test_lock` record exists for xs1 (the single `test_lock` in the registry belongs to h00_buy_and_hold_sanity). TEST used 0 times for this hypothesis. xs1_run.py only reaches `Runner.run` in a `run` mode that was not executed.
* Look-ahead (independent re-implementation, EMPIRICAL): I rebuilt the weekly pick in pandas without using the author's code (lag-1 rank, 30d momentum, 30d median Binance volume, BTC>MA100, entry at close t+1, exit at close t+8). Timing is causal and consistent with the author's index (returns t+2..t+8, pos[t+1..t+7]). Gross, pre-cost, pre-tax VALIDATION (2022-01..2023-12), 7 phases: xs1 about +19.7% CAGR vs gated BTC about +11.1% (my numbers are gross and use no ffill/tolerance filter, so only the direction and scale are comparable). Gross edge about +8.6pp; the author's net result (excess -2.7pp Firi) implies cost drag of roughly 11pp/yr, consistent with 0.74 turnover x 0.90% x ~30 held weeks. The numbers are therefore plausible; I found no leakage.
* The "null" is robust to leakage direction (a leak would inflate, not deflate, xs1), so the not_profitable verdict is not at risk from look-ahead. Remaining bias runs in xs1's favour (engine tax deferral on rotation gains; forward-fill of delisted coins up to 7 days; Binance listing proxy overstating Firi tradability), so the failure is, if anything, understated.
* Cost sensitivity (important nuance): the verdict hinges on the fixed ASSUMED cost level. Gross edge over gated BTC is positive (~+8pp in VALIDATION, +2pp TRAIN net on Firi); it is the 0.90%/1.13% per-side all-in cost that removes it. At materially lower real costs (Kraken maker/limit, high-tier fees) the mean excess could turn positive, but the pre-registered 3pp-in-every-phase bar would still very likely fail given +/-10pp phase dispersion (only phase 4 passes). Do not read the result as "no gross edge"; read it as "no net edge at retail costs, not distinguishable from noise across phases".
* Forking paths / non-pristine VALIDATION: the candidate was selected after pre-2024 exploration that already used VALIDATION (prereg discloses this). So VALIDATION is not clean OOS, which would bias towards passing, yet it failed. The prior-screens count of 24 is requester-reported and charged as placeholders (unverifiable). My count of distinct explore (hypothesis, params) entries is 298 (includes xs1 benchmark records), versus the author's 285; immaterial since no DSR was computed on TEST.
* Trial logging: 14 train + 14 validation xs1 runs and 14+14 gated-BTC runs logged; these share one params key, so they count once in distinct-trial DSR accounting (as the registry defines it). Acceptable.
* Overclaims: the statement "BTC gate explains almost all of the return" is supported on VALIDATION but not TRAIN-Kraken sign-consistent; wording is fine. "Gated BTC ~ +4% net not clearly better than cash/deposit" is EMPIRICAL on one 2-year path (a bear/recovery period); not generalisable. The 7 phases are dependent, so phase counts (1 of 7) are not independent evidence.
* Not checked: tax cross-check was skipped (reasoned not to matter for a fail; agreed). Unit tests were not re-run beyond reading the author's claim.

Skeptic conclusion: result_trustworthy = yes for NO_PROFITABLE_STRATEGY (net, retail costs, relative to gated BTC). No evidence for a tradable edge; TEST correctly left locked.
