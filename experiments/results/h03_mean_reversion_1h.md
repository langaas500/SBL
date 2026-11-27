# Result: h03_mean_reversion_1h

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `mean_reversion` | interval 1h | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `1cb791ac9023cf70` (first seen: True) | FX assumed (not ECB): False

Long/flat RSI / z-score / Bollinger / OU-half-life dip buying on BTC/ETH hourly bars.

## Data
- BTC: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash 770914b2749d0d70)
- ETH: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash b2ade878c9b7d266)

## TRAIN grid (24 configs; selection metric `sharpe`, chosen {'k': 1, 'model': 'rsi', 'n': 168})
| params | score |
|---|---|
| {'k': 1, 'model': 'rsi', 'n': 24} | -0.689 |
| {'k': 1, 'model': 'rsi', 'n': 72} | -0.126 |
| {'k': 1, 'model': 'rsi', 'n': 168} | 0.096 |
| {'k': 1, 'model': 'zscore', 'n': 24} | -2.622 |
| {'k': 1, 'model': 'zscore', 'n': 72} | -2.045 |
| {'k': 1, 'model': 'zscore', 'n': 168} | -0.804 |
| {'k': 1, 'model': 'bollinger', 'n': 24} | -2.329 |
| {'k': 1, 'model': 'bollinger', 'n': 72} | -1.355 |
| {'k': 1, 'model': 'bollinger', 'n': 168} | -0.355 |
| {'k': 1, 'model': 'ou', 'n': 24} | -2.876 |
| {'k': 1, 'model': 'ou', 'n': 72} | -2.063 |
| {'k': 1, 'model': 'ou', 'n': 168} | -0.896 |
| {'k': 2, 'model': 'rsi', 'n': 24} | -0.318 |
| {'k': 2, 'model': 'rsi', 'n': 72} | -0.479 |
| {'k': 2, 'model': 'rsi', 'n': 168} | -0.479 |
| {'k': 2, 'model': 'zscore', 'n': 24} | -2.643 |
| {'k': 2, 'model': 'zscore', 'n': 72} | -1.464 |
| {'k': 2, 'model': 'zscore', 'n': 168} | -0.506 |
| {'k': 2, 'model': 'bollinger', 'n': 24} | -1.497 |
| {'k': 2, 'model': 'bollinger', 'n': 72} | -0.449 |
| {'k': 2, 'model': 'bollinger', 'n': 168} | -0.050 |
| {'k': 2, 'model': 'ou', 'n': 24} | -2.915 |
| {'k': 2, 'model': 'ou', 'n': 72} | -1.321 |
| {'k': 2, 'model': 'ou', 'n': 168} | -0.563 |

## VALIDATION (chosen params {'k': 1, 'model': 'rsi', 'n': 168}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -0.707 | False |
| min_net_cagr | 0.04 | -0.000 | False |
| min_excess_cagr_vs_bh | 0.0 | 0.075 | True |
| max_drawdown | 0.4 | 0.001 | True |
| min_round_trips | 30 | 0.000 | False |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.000 | -0.707 | 0.001 | 0 | 0.013 | -0.000 |
| ETH | -0.000 | -0.707 | 0.001 | 0 | -0.164 | -0.000 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.
