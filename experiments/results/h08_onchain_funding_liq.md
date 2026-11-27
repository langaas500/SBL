# Result: h08_onchain_funding_liq

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `onchain_derivs` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `e7e51f1170d34f50` (first seen: False) | FX assumed (not ECB): False

Long unless funding/OI/F&G/MVRV/exchange-flow/active-address indicator is in the top of its own history.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (24 configs; selection metric `sharpe`, chosen {'mode': 'flow', 'n': 30, 'p': 0.9})
| params | score |
|---|---|
| {'mode': 'fund', 'n': 7, 'p': 0.8} | 1.003 |
| {'mode': 'fund', 'n': 7, 'p': 0.9} | 1.072 |
| {'mode': 'fund', 'n': 30, 'p': 0.8} | 0.963 |
| {'mode': 'fund', 'n': 30, 'p': 0.9} | 0.937 |
| {'mode': 'fng', 'n': 7, 'p': 0.8} | 0.438 |
| {'mode': 'fng', 'n': 7, 'p': 0.9} | 0.674 |
| {'mode': 'fng', 'n': 30, 'p': 0.8} | 0.416 |
| {'mode': 'fng', 'n': 30, 'p': 0.9} | 0.518 |
| {'mode': 'mvrv', 'n': 7, 'p': 0.8} | 0.816 |
| {'mode': 'mvrv', 'n': 7, 'p': 0.9} | 1.043 |
| {'mode': 'mvrv', 'n': 30, 'p': 0.8} | 0.270 |
| {'mode': 'mvrv', 'n': 30, 'p': 0.9} | 1.024 |
| {'mode': 'flow', 'n': 7, 'p': 0.8} | 0.820 |
| {'mode': 'flow', 'n': 7, 'p': 0.9} | 0.944 |
| {'mode': 'flow', 'n': 30, 'p': 0.8} | 1.037 |
| {'mode': 'flow', 'n': 30, 'p': 0.9} | 1.077 |
| {'mode': 'addr', 'n': 7, 'p': 0.8} | 0.979 |
| {'mode': 'addr', 'n': 7, 'p': 0.9} | 1.054 |
| {'mode': 'addr', 'n': 30, 'p': 0.8} | 1.042 |
| {'mode': 'addr', 'n': 30, 'p': 0.9} | 1.054 |
| {'mode': 'oi', 'n': 7, 'p': 0.8} | 1.007 |
| {'mode': 'oi', 'n': 7, 'p': 0.9} | 1.046 |
| {'mode': 'oi', 'n': 30, 'p': 0.8} | 1.028 |
| {'mode': 'oi', 'n': 30, 'p': 0.9} | 1.043 |

## VALIDATION (chosen params {'mode': 'flow', 'n': 30, 'p': 0.9}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.3 | 0.162 | False |
| min_net_cagr | 0.0 | -0.102 | False |
| min_excess_cagr_vs_bh | 0.0 | -0.019 | False |
| max_drawdown | 0.4 | 0.676 | False |
| min_round_trips | 6 | 2.000 | False |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.036 | 0.222 | 0.650 | 3 | 0.002 | 0.002 |
| ETH | -0.169 | 0.102 | 0.703 | 1 | -0.169 | -0.169 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Addendum (author notes)
- Trials: 24 grid configs (family `onchain_derivs`); no amendment to the prereg text (a data-fact amendment file
  `experiments/prereg/h08_onchain_funding_liq.amendment1.md` documents actual funding/OI coverage; no extra trial). The first
  runner invocation crashed on an empty-series bug in my signal (fixed before any result was produced); it logged only the prereg sha.
- Verdict: failure at VALIDATION. TRAIN picked `flow(n=30, p=0.9)` (Sharpe 1.077, but ALL 24 configs had TRAIN Sharpe 0.27-1.08,
  i.e. mostly the 2017-2021 bull run; many configs equal buy-and-hold for long stretches because of the 365-observation warm-up).
  On VALIDATION (2022-2023) all five criteria failed: Sharpe 0.16 (< 0.3), net CAGR -10.2%, excess vs B&H -1.9 pp, maxDD 67.6%
  (BTC 65%, ETH 70%), only 2 round trips (1 for ETH). EMPIRICAL (2 assets, 2 years, single path).
- The filter did not protect the 2022 drawdown (maxDD 0.68 vs 0.66 for buy-and-hold) and did not add timing value. The TEST split
  was never touched, so no TEST or DSR/bootstrap numbers exist. Drawdown-limit overlays on VALIDATION (descriptive only; see
  `experiments/results/h08_sensitivity_validation.md`, script `experiments/scripts/h08_sensitivity_validation.py`) cut maxDD to
  0.42-0.64 but net CAGR stayed negative (-6% to -11%) and Sharpe did not exceed buy-and-hold; capital 10k/50k/100k and the
  Firi/Kraken presets changed net CAGR by < 0.5 pp (costs are not the binding issue; the signal is).
- Liquidation spikes: DATA-BLOCKED (not tested). On-chain modes use the current revised CoinMetrics vintage (optimistic), so even
  the TRAIN numbers for flow/mvrv/addr are an upper bound on what was achievable in real time.
- Limitations: percentile filters with a 365-day warm-up are inactive early (funding before ~2021-01, BTC OI before ~2021-09, ETH OI
  before ~2022-12); two assets are highly correlated (effective sample ~1); validation window contains 2 years only.
