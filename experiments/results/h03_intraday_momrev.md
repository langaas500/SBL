# Result: h03_intraday_momrev

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `mean_reversion` | interval 1h | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `d2ecfd64037afb85` (first seen: True) | FX assumed (not ECB): False

Long-only hourly momentum vs reversal after k-sigma n-hour moves with fixed hold, BTC/ETH.

## Data
- BTC: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash 770914b2749d0d70)
- ETH: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash b2ade878c9b7d266)

## TRAIN grid (16 configs; selection metric `sharpe`, chosen {'hold': 24, 'k': 2, 'model': 'rev', 'n': 24})
| params | score |
|---|---|
| {'hold': 4, 'k': 1, 'model': 'mom', 'n': 4} | -3.495 |
| {'hold': 4, 'k': 1, 'model': 'mom', 'n': 24} | -2.892 |
| {'hold': 4, 'k': 1, 'model': 'rev', 'n': 4} | -3.025 |
| {'hold': 4, 'k': 1, 'model': 'rev', 'n': 24} | -2.352 |
| {'hold': 4, 'k': 2, 'model': 'mom', 'n': 4} | -3.561 |
| {'hold': 4, 'k': 2, 'model': 'mom', 'n': 24} | -2.036 |
| {'hold': 4, 'k': 2, 'model': 'rev', 'n': 4} | -3.019 |
| {'hold': 4, 'k': 2, 'model': 'rev', 'n': 24} | -0.516 |
| {'hold': 24, 'k': 1, 'model': 'mom', 'n': 4} | -1.050 |
| {'hold': 24, 'k': 1, 'model': 'mom', 'n': 24} | -1.220 |
| {'hold': 24, 'k': 1, 'model': 'rev', 'n': 4} | -1.266 |
| {'hold': 24, 'k': 1, 'model': 'rev', 'n': 24} | -0.766 |
| {'hold': 24, 'k': 2, 'model': 'mom', 'n': 4} | -0.716 |
| {'hold': 24, 'k': 2, 'model': 'mom', 'n': 24} | -0.769 |
| {'hold': 24, 'k': 2, 'model': 'rev', 'n': 4} | -0.801 |
| {'hold': 24, 'k': 2, 'model': 'rev', 'n': 24} | 0.051 |

## VALIDATION (chosen params {'hold': 24, 'k': 2, 'model': 'rev', 'n': 24}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -1.147 | False |
| min_net_cagr | 0.04 | -0.335 | False |
| min_excess_cagr_vs_bh | 0.0 | -0.260 | False |
| max_drawdown | 0.4 | 0.573 | False |
| min_round_trips | 30 | 41.500 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.302 | -1.198 | 0.539 | 40 | 0.013 | 0.034 |
| ETH | -0.368 | -1.096 | 0.606 | 43 | -0.164 | -0.041 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.
