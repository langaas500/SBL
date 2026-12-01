# Result: alloc_A_core_hold_btceth_band

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `explore` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `04e59f72e523a6cf` (first seen: True) | FX assumed (not ECB): False

Passive spot core hold of BTC and ETH, monthly DCA over 6 or 12 months from the first bar, then hold (no timing).

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (2 configs; selection metric `net_cagr`, chosen {'dca_months': 6})
| params | score |
|---|---|
| {'dca_months': 6} | 0.577 |
| {'dca_months': 12} | 0.495 |

## VALIDATION (chosen params {'dca_months': 6}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_net_cagr | 0.0 | -0.084 | False |
| min_sharpe | 0.3 | 0.195 | False |
| max_drawdown | 0.85 | 0.661 | True |
| min_excess_cagr_vs_bh | -0.01 | 0.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.002 | 0.289 | 0.620 | 1 | 0.002 | 0.002 |
| ETH | -0.169 | 0.102 | 0.703 | 1 | -0.169 | -0.169 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Supplement (descriptive, pre-2024 rows only; script `alloc_A_core_hold_btceth_band_supplement.py`, JSON next to it)
All variants logged as 'explore' trials. Net of costs, 22% Norwegian tax (FIFO, loss carry-forward), latent tax at end.

| window | cost | BTC hold CAGR | ETH hold CAGR | 50/50 no-rebal CAGR | 50/50 sim, no band | 50/50 sim, 20% band (<=2x/yr) |
|---|---|---|---|---|---|---|
| 2017-11..2021 (TRAIN, one bull path) | firi | 53.1% | 77.4% | 66.0% | 66.3% (8.3x) | 68.8% (8.8x, 10 rebalances) |
| 2017-11..2021 (TRAIN) | kraken_base | 53.1% | 77.3% | 65.9% | 66.1% (8.3x) | 68.4% (8.8x) |
| 2022-2023 (VALIDATION) | firi | +0.2% (Sharpe 0.29) | -16.9% | -7.9% (0.86x, Sharpe 0.18) | -8.2% | -6.2% (0.88x, 3 rebalances) |
| 2022-2023 (VALIDATION) | kraken_base | +0.1% | -17.0% | -8.0% (0.86x) | -8.4% | -6.5% (0.87x) |

Max drawdown (2017-11..2021): BTC 83%, 50/50 88%; validation: BTC 62%, 50/50 64%.

## Verdict and honest reading
* Status: **not_profitable on the pre-declared validation window; TEST never touched** (tradable for Norwegian retail, but the
  declared gate failed, so no one-shot TEST was spent). Validation fails net CAGR >= 0 (-8.4% firi), Sharpe >= 0.30 (0.195); the
  drawdown (66% < 85%) and trivial excess-vs-B&H checks pass. Kraken costs give the same picture (50/50 -8.0%, Sharpe 0.18).
* EMPIRICAL: the band variant is ~+2 to +2.5 pp CAGR over no-band in both windows, with only 3 to 10 rebalances; that is a single path
  and 2 assets (effective N tiny), not statistically testable here, and still below zero in validation. ASSUMPTION: it is a variance
  harvest, not an edge. No DSR computed (test not run); with 474+ explore trials any single-path Sharpe would be heavily deflated.
* Vol-matched B&H: the hold's Sharpe is invariant to blending with cash (0.288 for any weight in the no-cost blend; PROOF-level
  identity for constant-weight blends), so there is no risk-adjusted advantage over a lower-vol mix; DCA is a start-date risk
  tool only (TRAIN: 6-month DCA 57.7% vs 12-month 49.5% mean CAGR, just entry timing in a bull run).
* TRAIN 2017-21 returns (50-77% CAGR) are EMPIRICAL on survivors (BTC/ETH) in the strongest adoption phase; they are not a forecast.
  There is no evidence of excess return over plain B&H; only a favourable tax-deferral/low-turnover profile (PROOF: deferral raises
  after-tax compounding for a given pre-tax path) and a survivable-sizing requirement (observed drawdowns 62-88%).
* Practical consequence: if held at all, size so a 90% loss is acceptable; the data do not support claiming it makes money.

## Skeptic review
* Re-run: 10 tests pass; independent price check of 2022-23 (USD close, NOK FX ~+16%) reproduces the sign and magnitude of BTC (~0%) and ETH (~-16%) NOK CAGR. Signal is index-only (no look-ahead possible); TEST rows: none logged for this id (EMPIRICAL, registry split counts), so TEST used 0 times.
* Negative verdict is robust; it is the pre-declared validation gate and the null result is credible. Sharpe/CAGR are NOK-denominated, so FX (USDNOK up) flatters BTC by roughly 6 pp CAGR versus USD; disclose.
* Issues: (1) Trial count stated as "474+" but Registry.n_trials('explore') returns 300 (520 explore rows); inconsistent, immaterial since no DSR computed. (2) Validation criteria were set knowing the window loses (disclosed), so the gate is not an independent test. (3) Band results (+2 pp) are single path, 2 assets, forking paths (band 20%, <=2x/yr) fixed after exploration; do not cite as evidence. (4) DCA only exercised on TRAIN; TRAIN numbers are survivor-biased bull path. (5) Hold has Sharpe equal to any cash blend, so "excess vs B&H = 0" is not evidence of anything.
* Adjusted conclusion: not profitable / no edge shown; hold is only a risk-premium exposure, not a money-making strategy.
