# Result: h04_vol_breakout_regime

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `volbreak` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `ade8ebb53840d259` (first seen: True) | FX assumed (not ECB): False

Long when close > SMA(N)+k*ATR(N) (optionally after a vol squeeze, and above SMA(R)); exit when close < SMA(N) or regime fails. Long/flat, no leverage.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (16 configs; selection metric `sharpe`, chosen {'N': 50, 'R': 0, 'k': 1.0, 'squeeze': 0})
| params | score |
|---|---|
| {'N': 20, 'R': 0, 'k': 1.0, 'squeeze': 0} | 1.238 |
| {'N': 20, 'R': 0, 'k': 1.0, 'squeeze': 1} | 0.939 |
| {'N': 20, 'R': 0, 'k': 2.0, 'squeeze': 0} | 1.012 |
| {'N': 20, 'R': 0, 'k': 2.0, 'squeeze': 1} | 0.776 |
| {'N': 20, 'R': 200, 'k': 1.0, 'squeeze': 0} | 0.746 |
| {'N': 20, 'R': 200, 'k': 1.0, 'squeeze': 1} | 0.775 |
| {'N': 20, 'R': 200, 'k': 2.0, 'squeeze': 0} | 0.688 |
| {'N': 20, 'R': 200, 'k': 2.0, 'squeeze': 1} | 0.725 |
| {'N': 50, 'R': 0, 'k': 1.0, 'squeeze': 0} | 1.308 |
| {'N': 50, 'R': 0, 'k': 1.0, 'squeeze': 1} | 1.180 |
| {'N': 50, 'R': 0, 'k': 2.0, 'squeeze': 0} | 1.227 |
| {'N': 50, 'R': 0, 'k': 2.0, 'squeeze': 1} | 1.098 |
| {'N': 50, 'R': 200, 'k': 1.0, 'squeeze': 0} | 0.914 |
| {'N': 50, 'R': 200, 'k': 1.0, 'squeeze': 1} | 1.036 |
| {'N': 50, 'R': 200, 'k': 2.0, 'squeeze': 0} | 0.968 |
| {'N': 50, 'R': 200, 'k': 2.0, 'squeeze': 1} | 1.024 |

## VALIDATION (chosen params {'N': 50, 'R': 0, 'k': 1.0, 'squeeze': 0}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.3 | 0.182 | False |
| min_net_cagr | 0.0 | -0.005 | False |
| min_excess_cagr_vs_bh | 0.0 | 0.079 | True |
| max_drawdown | 0.4 | 0.424 | False |
| min_round_trips | 4 | 9.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.036 | 0.273 | 0.472 | 9 | 0.002 | 0.023 |
| ETH | -0.046 | 0.091 | 0.377 | 9 | -0.169 | -0.040 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Honest summary (added by the author after the runner finished; prereg unchanged, no amendments)
* EMPIRICAL (VALIDATION 2022-2023, BTC+ETH, params chosen on TRAIN: N=50, k=1.0, R=0, squeeze=0, i.e. a plain ATR-channel
  breakout with no regime filter and no squeeze gate): Sharpe 0.18 (needed >= 0.3), net CAGR -0.5% (needed >= 0), max drawdown
  42.4% (needed <= 40%). Three of five declared criteria FAILED. Excess CAGR vs buy-and-hold was +7.9 pp and round trips 9 per asset
  (both passed), but that is mostly because B&H lost money (ETH -16.9%), not because the strategy earned any. Verdict: NOT SUPPORTED /
  no profitable strategy found. TEST (2024+) was never touched; no test lock taken (0 test records for h04 in the registry).
* TRAIN selection preferred the simplest variants (no regime filter, no squeeze); every TRAIN Sharpe of 0.69-1.31 is in-sample on
  2017-2021 (dominated by a few strong trends) and carried no information about 2022-23. The pre-declared "long-window regime filter"
  and "compression precondition" features were not selected on TRAIN and so were not even active in validation.
* DESCRIPTIVE sensitivity on VALIDATION only (params fixed, never used for selection; script
  `experiments/scripts/h04_sensitivity_validation.py`), mean over BTC/ETH. Capital barely matters (fees proportional; only min
  notional/lot differ). Drawdown overlays are noisy and not monotone: 10/20/30 throttle halves the drawdown (20.7%) at ~0 return
  and Sharpe 0.05; a single 10% kill hurts badly (-15.3% CAGR, whipsaw/re-arm timing); 20% kill looks best (+2.3%) but this is one of
  five ad-hoc variants on one 2-year window and must not be read as an edge.

| capital NOK | cost preset | overlay | net CAGR | Sharpe | maxDD |
|---|---|---|---|---|---|
| 10k / 50k / 100k | firi | none | -0.8% / -0.5% / -0.5% | 0.17 / 0.18 / 0.18 | 42.4% |
| 100k | kraken_base | none | -2.3% | 0.13 | 43.5% |
| 100k | kraken_10k | none | +1.1% | 0.22 | 41.6% |
| 100k | firi | throttle 10/20/30 | +0.7% | 0.05 | 20.7% |
| 100k | firi | kill at 10% / 20% / 30% | -15.3% / +2.3% / -1.8% | -0.37 / 0.24 / 0.14 | 43.4% / 40.5% / 44.1% |

* Trial accounting: 16 trials logged for family `volbreak`; sensitivity variants are not counted as trials but are descriptive only.
  Under Kraken base costs the plain strategy is worse than under Firi; the cheaper kraken_10k preset makes it marginally positive,
  still below every declared bar.
* Limitations: two assets, one 2-year validation window (bear then recovery), daily bars only, single historical path, iid-based
  statistics; a failed validation on this window is weak evidence against volatility breakouts in general, but the declared bar was
  not met and nothing was tuned afterwards.

## Skeptic review
Independent review (no strategy or prereg edits; registry only read).
* PROOF/EMPIRICAL look-ahead: I re-implemented the plain breakout (N=50, k=1, R=0, squeeze=0) with a slow loop; 0 mismatches vs the strategy on BTC and ETH (3389 bars each). Truncation test (signal on first 30/60/90% of data vs same prefix of full signal, with R=200 and squeeze=1) gave 0 differences. The engine lags positions by 1 bar (+delay) on the full series. No leak found.
* EMPIRICAL re-run (engine called directly, no registry writes): VALIDATION firi, 100k NOK: BTC net CAGR +3.6%, Sharpe 0.273, maxDD 47.2%; ETH -4.6%, 0.091, 37.7%. Matches the reported figures. Under kraken_base: BTC +2.0%, ETH -6.5%. Turning tax off changes BTC only slightly (+4.6%) and does not rescue ETH, so tax is not what decides the result; the 0.70% Firi fee per side plus spread (ASSUMPTION-grade preset) is a large drag on a ~9-trade/yr strategy. A crude gross (no cost, no tax) check gave about +16% (BTC) and +11% (ETH) annualised on validation, so the sign of the verdict is cost-sensitive.
* Prereg integrity: sha256 of the file equals the registry record (ade8ebb5...); prereg record is the earliest h04 entry; no amendments. Registry has 32 train rows (16 configs x 2 assets), 2 validation rows, 1 verdict, no test lock for h04. Test split not used. (Caveat: the test lock is process discipline; the loaded data contains bars to 2026-11, so non-use rests on the registry and code path, which I confirmed.)
* Trial count: 16 configs = 16 trials; fine. DSR was never computed, so it is moot. The extra descriptive sensitivity runs touch validation repeatedly and are not counted as trials; harmless for the verdict (already FAIL) but they must not be used to claim a rescue (kill-20% +2.3%, kraken_10k +1.1% are both below the declared bars and chosen post hoc).
* Survivorship/selection: BTC and ETH are survivors chosen with hindsight; this biases toward finding an edge, so a failure is, if anything, stronger than it looks, but 2 assets in one 2-year window is weak evidence either way.
* Wording: the claim "NOT SUPPORTED on the declared criteria under Firi costs" is correct. Statements such as "no robust edge" are fine; "vol breakouts do not work" would be too strong. The Sharpe miss (0.18 vs 0.3) and drawdown miss (42.4% vs 40%) are narrow and the pooled mean hides that BTC alone had positive CAGR. The +7.9pp excess vs B&H is a bear-market artefact, as the author says. Uncommitted changes to cre/data.py were noted but cannot be inspected without git; data hashes in the results match my loaded data.
* Verdict: result trustworthy; conclusion stands as stated, with the cost-sensitivity caveat above.
