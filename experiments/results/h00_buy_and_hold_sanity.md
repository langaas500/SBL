# Result: h00_buy_and_hold_sanity

**Verdict: TEST_PASSED_PREDECLARED_CRITERIA: net of costs and tax under preset 'kraken_base'. This is ONE out-of-sample path; not proof of a durable edge.**

Family `sanity` | interval 1d | assets ['BTC'] | expected sign 1
Prereg sha256 `eba523ae09c91ecb` (first seen: True) | FX assumed (not ECB): False

Fully invested long position; used to test the pipeline (engine, costs, tax, splits, runner).

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)

## TRAIN grid (1 configs; selection metric `sharpe`, chosen {'w': 1.0})
| params | score |
|---|---|
| {'w': 1.0} | 1.037 |

## VALIDATION (chosen params {'w': 1.0}) passed=True
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | -10.0 | 0.288 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.001 | 0.288 | 0.620 | 1 | 0.001 | 0.001 |

## TEST (one shot) passed=True | n_trials(family)=1
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_net_cagr | -1.0 | 0.077 | True |
| min_dsr | 0.0 | 0.749 | True |

### cost preset `kraken_base` (tax on; latent tax included in net)
| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.077 | 0.394 | [-0.75, 1.53] | 0.560 | 1 | 7970 | 0.077 | 0.077 | [0.000, 0.000] | 0.749 |

### cost preset `firi` (tax on; latent tax included in net)
| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.078 | 0.395 | [-0.75, 1.53] | 0.560 | 1 | 8108 | 0.078 | 0.078 | [0.000, 0.000] | 0.750 |

### cost preset `kraken_10k` (tax on; latent tax included in net)
| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.078 | 0.396 | [-0.75, 1.53] | 0.559 | 1 | 8223 | 0.078 | 0.078 | [0.000, 0.000] | 0.751 |

### cost preset `firi_stress` (tax on; latent tax included in net)
| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.075 | 0.389 | [-0.76, 1.52] | 0.563 | 1 | 7452 | 0.075 | 0.075 | [0.000, 0.000] | 0.747 |

### cost preset `kraken_stress` (tax on; latent tax included in net)
| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 0.075 | 0.389 | [-0.76, 1.52] | 0.563 | 1 | 7394 | 0.075 | 0.075 | [0.000, 0.000] | 0.747 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.
