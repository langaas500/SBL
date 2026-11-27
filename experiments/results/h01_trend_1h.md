# Result: h01_trend_1h

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `trend` | interval 1h | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `d70e884309b12b37` (first seen: True) | FX assumed (not ECB): False

Long/flat SMA/EMA crossover, Donchian breakout and vol-scaled EWMAC on BTC/ETH hourly bars.

## Data
- BTC: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash 770914b2749d0d70)
- ETH: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash b2ade878c9b7d266)

## TRAIN grid (20 configs; selection metric `sharpe`, chosen {'model': 'ewmac', 'n': 720})
| params | score |
|---|---|
| {'model': 'sma', 'n': 24} | -2.675 |
| {'model': 'sma', 'n': 72} | -0.439 |
| {'model': 'sma', 'n': 240} | 0.480 |
| {'model': 'sma', 'n': 720} | 1.209 |
| {'model': 'sma', 'n': 2160} | 0.978 |
| {'model': 'ema', 'n': 24} | -2.715 |
| {'model': 'ema', 'n': 72} | -0.288 |
| {'model': 'ema', 'n': 240} | 0.590 |
| {'model': 'ema', 'n': 720} | 1.217 |
| {'model': 'ema', 'n': 2160} | 0.955 |
| {'model': 'donchian', 'n': 24} | -2.194 |
| {'model': 'donchian', 'n': 72} | -0.069 |
| {'model': 'donchian', 'n': 240} | 0.782 |
| {'model': 'donchian', 'n': 720} | 1.074 |
| {'model': 'donchian', 'n': 2160} | 0.866 |
| {'model': 'ewmac', 'n': 24} | -4.009 |
| {'model': 'ewmac', 'n': 72} | -0.317 |
| {'model': 'ewmac', 'n': 240} | 0.817 |
| {'model': 'ewmac', 'n': 720} | 1.363 |
| {'model': 'ewmac', 'n': 2160} | 1.124 |

## VALIDATION (chosen params {'model': 'ewmac', 'n': 720}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -0.302 | False |
| min_net_cagr | 0.04 | -0.126 | False |
| min_excess_cagr_vs_bh | 0.0 | -0.051 | False |
| max_drawdown | 0.4 | 0.456 | False |
| min_round_trips | 10 | 13.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.079 | -0.146 | 0.473 | 12 | 0.013 | 0.034 |
| ETH | -0.173 | -0.458 | 0.439 | 14 | -0.164 | -0.030 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.
