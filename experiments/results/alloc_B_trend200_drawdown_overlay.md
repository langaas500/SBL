# Result: alloc_B_trend200_drawdown_overlay

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria / extra gate not met; TEST split was not touched.**

Family `explore` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `018f5a8eec197e4b` (first seen: True) | FX assumed (not ECB): False

200d SMA long/flat overlay on a share (0.5 or 1.0) of a BTC/ETH spot position; remainder held as core.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (2 configs; selection metric `calmar`, chosen {'overlay_share': 0.5})
| params | score |
|---|---|
| {'overlay_share': 0.5} | 0.661 |
| {'overlay_share': 1.0} | 0.251 |

## VALIDATION (chosen params {'overlay_share': 0.5}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.3 | 0.360 | True |
| min_net_cagr | 0.04 | 0.062 | True |
| min_excess_cagr_vs_bh | 0.0 | 0.145 | True |
| max_drawdown | 0.45 | 0.427 | True |
| min_round_trips | 2 | 1.000 | False |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.146 | 0.541 | 0.363 | 1 | 0.002 | 0.029 |
| ETH | -0.023 | 0.179 | 0.491 | 1 | -0.169 | -0.066 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

---
# Analyst summary (written after the runner output; prereg sha256 018f5a8eec197e4b unchanged, first seen at this run)

**Status: not_profitable (NO_PROFITABLE_STRATEGY). TEST (2024+) was never opened; no test_lock in the registry for this id.**
Tradable for Norwegian retail (spot long/flat BTC/ETH), so the TEST gate was applicable but not earned.

## Extra gate (`PRE_TEST_GATE`, hard; TRAIN/VALIDATION rows only; mean BTC/ETH; chosen s=0.5, preset firi unless stated)
| item | strategy | comparator | pass |
|---|---|---|---|
| T1 TRAIN max drawdown < B&H | 0.718 | 0.881 | yes |
| T2 TRAIN Sharpe >= B&H | 0.909 | 1.043 | **no** |
| T3 TRAIN net CAGR >= vol-matched B&H | 48.1% | 55.5% | **no** |
| V1 VAL net CAGR >= vol-matched B&H (firi) | 6.2% | -1.9% (B&H -8.4%) | yes |
| V1 same under kraken_base | 5.7% | -2.0% | yes |
| V2 kraken_base VAL net CAGR >= 4% and Sharpe >= 0.30 | 5.7% / 0.35 | | yes |
| V3 beats cash under both | | | yes |
Runner VALIDATION criteria (firi): Sharpe 0.36 (pass), net CAGR 6.2% (pass), excess vs B&H +14.5 pp (pass), max DD 0.427 <= 0.45
(pass, barely), **round trips 1.0 < 2 (fail)**. The round-trip failure is a plumbing artefact of s=0.5 (the core is never closed, the
engine counts one completed round trip), but it is a declared criterion and was not relaxed. The verdict does not depend on it:
T2 and T3 also fail independently.

## Descriptive sensitivity (`experiments/scripts/alloc_B_sensitivity.py`, JSON next to this file; TRAIN/VALIDATION only, 2 extra explore trials logged, explore n_trials now 302)
| config | TRAIN net CAGR / maxDD | VAL net CAGR / maxDD | VAL B&H | VAL vol-matched B&H |
|---|---|---|---|---|
| s=0.5 firi | 48.1% / 0.72 | 6.2% / 0.43 | -8.4% / 0.66 | -1.9% |
| s=1.0 firi | 18.5% / 0.73 | 15.7% / 0.22 | -8.4% / 0.66 | +0.4% |
| s=0.5 kraken_base | 47.0% / 0.72 | 5.7% / 0.43 | | -2.0% |
| s=1.0 kraken_base | 16.8% / 0.74 | 14.9% / 0.22 | | +0.3% |
TRAIN B&H (mean BTC/ETH) 69.0% CAGR, maxDD 0.88. FIFO vs AVERAGE tax method: practically identical (s=0.5 TRAIN tax paid 11.0k vs 9.5k
NOK; no effect in VAL because there was no net realised gain), so the "core keeps its deferral" argument gives no measurable benefit here.

## Honest reading
* EMPIRICAL: the overlay reduces drawdown in both windows (VAL 0.22-0.43 vs 0.66) and beat vol-matched B&H net of costs/tax in the 2022-23 bear
  window under both Firi and Kraken costs. This is one regime (2022), the window was known to favour the overlay before the criteria were set.
* EMPIRICAL: over TRAIN (2017-08..2021, one strongly bullish path with data starting 2017-08, so the 200-day warm-up keeps the overlay flat during the first
  ~7 months and the engine start is a single path) it lagged B&H and vol-matched B&H on Sharpe and CAGR, even at s=0.5. Part of this gap is the warm-up and start-date artefact, which
  we cannot separate from a true cost of trend filtering without more tests (not run, no tuning).
* Costs matter little vs Kraken (CAGR difference about 0.5-1.7 pp); the failure is not a cost story but a missed-upside story.
* ASSUMPTION: no claim of edge beyond risk reduction. A 200d filter is a drawdown tool, not a demonstrated return enhancer. Since the gate failed, DSR was never computed;
  with n_trials about 300 the bar would have been very high.
* TEST remains unspent; nothing here supports opening it.

---
# Skeptic review (independent)

**Verdict on the author's conclusion: null result is trustworthy; it is slightly over-explained, not over-claimed.**

Checks done
- Prereg sha256 on disk equals the registry prereg entry (018f5a8e...); no edits after first run. EMPIRICAL (re-computed).
- Look-ahead: independent numpy re-implementation of SMA200 (rows t-199..t, flat during warm-up) gives max |diff| = 0.0 against `signal()`; truncating the data to 2000 rows leaves earlier weights identical (max diff 0.0). No external series, so no publication lags apply. The three unit tests pass.
- TEST: no `test_lock` row for this id; no run rows with split 'test'. TEST was used 0 times. PROOF (registry scan).
- Trial count: `Registry.n_trials('explore')` = 302, counted as distinct (hypothesis_id, params). The sensitivity script's configs are logged under `..._sens` with a `tax` param, so they do count. DSR was never computed because the gate failed, so the count does not affect the verdict.
- Costs/tax: Firi 0.70%/side plus Kraken tier-1 were both evaluated; FIFO with 22% tax and latent tax at the end were used. The failure is not a cost artefact (Kraken is only 0.5-1.7 pp better).
- The `PRE_TEST_GATE` hook in runner.py runs before `acquire_test_lock` and only adds a stricter block, so it cannot leak TEST. It is backward compatible.

Issues / caveats (none changes the verdict)
1. Design weakness: the Calmar selection on TRAIN picks s=0.5, a near-B&H blend (core always held, so TRAIN Sharpe and CAGR sit near B&H). The only version that really tests the trend filter, s=1.0, scored a much lower TRAIN calmar (0.25) and was never eligible for VALIDATION. Its good VALIDATION numbers (15.7% net CAGR, maxDD 0.22) are descriptive only and were seen after selection; do not cite them as evidence.
2. The round-trip criterion (1 < 2) is an engine artefact at s=0.5. Counting it as a fail is formally right, but the real reasons are T2 (Sharpe 0.91 < 1.04) and T3 (48.1% < 55.5%). Do not present the round-trip failure as substantive.
3. T2/T3 are confounded by the 200-day warm-up (data starts 2017-08, so the overlay is flat for about 7 months of the strongest bull leg) and by a single bull path. This weakens the "trend filtering costs return" reading, but no rescue test should be run now; it would only be a new, post-hoc trial.
4. Prereg text mentions "TRAIN 2013-2021" and exploration numbers (Sharpe 0.76, 103% vs 120% CAGR) from the brief. The data begins 2017-08, so those numbers do not match any run in the registry. This is a documentation inconsistency, not a leak.
5. Evidence is one regime (2022 bear), BTC/ETH survivor bias, mean over only two assets; ETH VALIDATION is negative (-2.3%) even at s=0.5 and maxDD 0.49 for ETH alone exceeds the 0.45 cap (only the mean passes). No sign of anything beyond risk reduction.
6. DSR cannot be reported; if TEST had been opened, n_trials about 300 would have made DSR >= 0.95 very unlikely for a strategy with Sharpe below B&H.

Adjusted conclusion: NOT PROFITABLE / null. The 200d overlay is a drawdown-reduction tool (EMPIRICAL, one bear regime). It did not beat B&H or vol-matched B&H in TRAIN after costs and 22% tax. The 2022-23 validation outperformance was known beforehand and is not independent evidence. Keep TEST locked.
