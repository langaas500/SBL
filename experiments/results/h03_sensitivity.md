# h03 descriptive sensitivity (TRAIN+VALIDATION only; not used for selection)

### h03_mean_reversion: full grid (24 configs), mean over BTC/ETH, capital 100k NOK

| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |
|---|---|---|---|---|---|---|---|
| train | gross (zero cost, no tax) | 0.20 | 0.52 | 20/24 | 0.000 | 0.130 | 0.690 |
| train | firi market, tax | -0.10 | 0.35 | 6/24 | -0.148 | 0.066 | 0.690 |
| train | kraken_base market, tax | -0.12 | 0.34 | 5/24 | -0.174 | 0.060 | 0.690 |
| train | kraken_10k market, tax | -0.01 | 0.37 | 9/24 | -0.125 | 0.070 | 0.690 |
| train | firi LIMIT off0, tax | -0.04 | 0.35 | 7/24 | -0.127 | 0.068 | 0.690 |
| train | firi LIMIT off10, tax | -0.07 | 0.36 | 9/24 | -0.136 | 0.070 | 0.690 |
| train | kraken_base LIMIT off10, tax | 0.00 | 0.36 | 10/24 | -0.126 | 0.072 | 0.690 |
| validation | gross (zero cost, no tax) | 0.17 | 0.60 | 18/24 | 0.000 | 0.182 | -0.084 |
| validation | firi market, tax | -0.33 | 0.36 | 4/24 | -0.131 | 0.059 | -0.084 |
| validation | kraken_base market, tax | -0.21 | 0.33 | 3/24 | -0.149 | 0.052 | -0.084 |
| validation | kraken_10k market, tax | -0.07 | 0.39 | 4/24 | -0.115 | 0.065 | -0.084 |
| validation | firi LIMIT off0, tax | -0.19 | 0.39 | 5/24 | -0.095 | 0.066 | -0.084 |
| validation | firi LIMIT off10, tax | -0.18 | 0.40 | 5/24 | -0.095 | 0.070 | -0.084 |
| validation | kraken_base LIMIT off10, tax | -0.05 | 0.41 | 5/24 | -0.090 | 0.076 | -0.084 |

### h03_mean_reversion: runner-chosen config {'k': 1, 'model': 'rsi', 'n': 20}: capital x drawdown-throttle (firi, market, tax)

| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |
|---|---|---|---|---|---|---|
| train | 10000 | none | 0.065 | 0.35 | 0.547 | 6.0 |
| train | 10000 | throttle 10/20/30 | -0.015 | 0.04 | 0.363 | 6.0 |
| train | 50000 | none | 0.066 | 0.35 | 0.547 | 6.0 |
| train | 50000 | throttle 10/20/30 | -0.013 | 0.04 | 0.364 | 6.0 |
| train | 100000 | none | 0.066 | 0.35 | 0.547 | 6.0 |
| train | 100000 | throttle 10/20/30 | -0.013 | 0.04 | 0.364 | 6.0 |
| validation | 10000 | none | -0.068 | -0.05 | 0.456 | 3.5 |
| validation | 10000 | throttle 10/20/30 | -0.043 | -0.22 | 0.260 | 3.5 |
| validation | 50000 | none | -0.065 | -0.04 | 0.456 | 3.5 |
| validation | 50000 | throttle 10/20/30 | -0.040 | -0.20 | 0.260 | 3.5 |
| validation | 100000 | none | -0.065 | -0.04 | 0.456 | 3.5 |
| validation | 100000 | throttle 10/20/30 | -0.040 | -0.20 | 0.260 | 3.5 |

### h03_mean_reversion_1h: full grid (24 configs), mean over BTC/ETH, capital 100k NOK

| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |
|---|---|---|---|---|---|---|---|
| train | gross (zero cost, no tax) | -0.01 | 0.50 | 10/24 | -0.136 | 0.080 | 0.689 |
| train | firi market, tax | -0.85 | 0.10 | 1/24 | -0.523 | 0.057 | 0.689 |
| train | kraken_base market, tax | -1.05 | 0.33 | 1/24 | -0.580 | 0.056 | 0.689 |
| train | kraken_10k market, tax | -0.67 | 0.34 | 2/24 | -0.464 | 0.057 | 0.689 |
| train | firi LIMIT off0, tax | -0.66 | 0.10 | 2/24 | -0.460 | 0.057 | 0.689 |
| train | firi LIMIT off10, tax | -0.65 | 0.10 | 2/24 | -0.447 | 0.057 | 0.689 |
| train | kraken_base LIMIT off10, tax | -0.60 | 0.34 | 2/24 | -0.430 | 0.057 | 0.689 |
| validation | gross (zero cost, no tax) | 0.15 | 0.49 | 16/24 | 0.000 | 0.115 | -0.076 |
| validation | firi market, tax | -1.39 | -0.15 | 0/24 | -0.495 | 0.005 | -0.076 |
| validation | kraken_base market, tax | -1.79 | 0.12 | 1/24 | -0.583 | 0.005 | -0.076 |
| validation | kraken_10k market, tax | -1.04 | 0.15 | 1/24 | -0.406 | 0.006 | -0.076 |
| validation | firi LIMIT off0, tax | -0.96 | -0.11 | 0/24 | -0.402 | 0.006 | -0.076 |
| validation | firi LIMIT off10, tax | -0.95 | -0.08 | 0/24 | -0.371 | 0.006 | -0.076 |
| validation | kraken_base LIMIT off10, tax | -0.85 | 0.16 | 1/24 | -0.345 | 0.007 | -0.076 |

### h03_mean_reversion_1h: runner-chosen config {'k': 1, 'model': 'rsi', 'n': 168}: capital x drawdown-throttle (firi, market, tax)

| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |
|---|---|---|---|---|---|---|
| train | 10000 | none | 0.055 | 0.09 | 0.131 | 0.5 |
| train | 10000 | throttle 10/20/30 | 0.011 | -0.12 | 0.140 | 0.5 |
| train | 50000 | none | 0.056 | 0.10 | 0.128 | 0.5 |
| train | 50000 | throttle 10/20/30 | 0.012 | -0.12 | 0.138 | 0.5 |
| train | 100000 | none | 0.057 | 0.10 | 0.128 | 0.5 |
| train | 100000 | throttle 10/20/30 | 0.012 | -0.12 | 0.137 | 0.5 |
| validation | 10000 | none | -0.003 | -0.71 | 0.007 | 0.0 |
| validation | 10000 | throttle 10/20/30 | -0.003 | -0.71 | 0.007 | 0.0 |
| validation | 50000 | none | -0.001 | -0.71 | 0.001 | 0.0 |
| validation | 50000 | throttle 10/20/30 | -0.001 | -0.71 | 0.001 | 0.0 |
| validation | 100000 | none | -0.000 | -0.71 | 0.001 | 0.0 |
| validation | 100000 | throttle 10/20/30 | -0.000 | -0.71 | 0.001 | 0.0 |

### h03_intraday_momrev: full grid (16 configs), mean over BTC/ETH, capital 100k NOK

| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |
|---|---|---|---|---|---|---|---|
| train | gross (zero cost, no tax) | 0.89 | 1.31 | 16/16 | 0.401 | 0.992 | 0.689 |
| train | firi market, tax | -1.24 | 0.05 | 1/16 | -0.657 | -0.090 | 0.689 |
| train | kraken_base market, tax | -1.63 | -0.15 | 0/16 | -0.751 | -0.170 | 0.689 |
| train | kraken_10k market, tax | -0.78 | 0.21 | 1/16 | -0.514 | -0.020 | 0.689 |
| train | firi LIMIT off0, tax | -0.74 | 0.20 | 1/16 | -0.480 | -0.023 | 0.689 |
| train | firi LIMIT off10, tax | -0.69 | 0.18 | 1/16 | -0.503 | -0.031 | 0.689 |
| train | kraken_base LIMIT off10, tax | -0.57 | 0.23 | 1/16 | -0.457 | -0.011 | 0.689 |
| validation | gross (zero cost, no tax) | 0.09 | 0.58 | 13/16 | -0.028 | 0.170 | -0.076 |
| validation | firi market, tax | -3.14 | -1.15 | 0/16 | -0.778 | -0.335 | -0.076 |
| validation | kraken_base market, tax | -3.87 | -1.44 | 0/16 | -0.845 | -0.395 | -0.076 |
| validation | kraken_10k market, tax | -2.46 | -0.90 | 0/16 | -0.697 | -0.280 | -0.076 |
| validation | firi LIMIT off0, tax | -2.35 | -0.86 | 0/16 | -0.682 | -0.258 | -0.076 |
| validation | firi LIMIT off10, tax | -2.35 | -0.83 | 0/16 | -0.673 | -0.262 | -0.076 |
| validation | kraken_base LIMIT off10, tax | -2.17 | -0.76 | 0/16 | -0.645 | -0.246 | -0.076 |

### h03_intraday_momrev: runner-chosen config {'hold': 24, 'k': 2, 'model': 'rev', 'n': 24}: capital x drawdown-throttle (firi, market, tax)

| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |
|---|---|---|---|---|---|---|
| train | 10000 | none | -0.089 | 0.05 | 0.764 | 90.5 |
| train | 10000 | throttle 10/20/30 | -0.219 | -0.84 | 0.723 | 90.0 |
| train | 50000 | none | -0.089 | 0.05 | 0.765 | 90.5 |
| train | 50000 | throttle 10/20/30 | -0.217 | -0.83 | 0.722 | 90.0 |
| train | 100000 | none | -0.090 | 0.05 | 0.765 | 90.5 |
| train | 100000 | throttle 10/20/30 | -0.217 | -0.83 | 0.722 | 90.0 |
| validation | 10000 | none | -0.340 | -1.17 | 0.574 | 41.5 |
| validation | 10000 | throttle 10/20/30 | -0.142 | -1.46 | 0.275 | 41.5 |
| validation | 50000 | none | -0.336 | -1.15 | 0.573 | 41.5 |
| validation | 50000 | throttle 10/20/30 | -0.139 | -1.42 | 0.271 | 41.5 |
| validation | 100000 | none | -0.335 | -1.15 | 0.573 | 41.5 |
| validation | 100000 | throttle 10/20/30 | -0.139 | -1.42 | 0.271 | 41.5 |
