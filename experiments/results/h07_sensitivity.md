# h07 descriptive sensitivity + diagnostics (TRAIN+VALIDATION only; not used for selection)

## Cointegration / half-life diagnostics (descriptive; EG 5% critical value -3.34 ASSUMED, 2-variable MacKinnon-style)

| pair | window | beta | EG ADF t | resid half-life (d) | ln-ratio half-life (d) |
|---|---|---|---|---|---|
| ETH/BTC | train (1598 d) | 1.18 | -1.96 | 201 | 305 |
| ETH/BTC | validation (730 d) | 0.90 | -2.63 | 42 | 56 |
| SOL/BTC | train (508 d) | 2.28 | -0.74 | 246 | 9090 |
| SOL/BTC | validation (730 d) | 1.78 | -1.75 | 119 | 114 |
| XRP/BTC | train (1338 d) | 0.45 | -2.86 | 71 | 187 |
| XRP/BTC | validation (730 d) | 0.81 | -2.95 | 25 | 31 |

### Rolling 365-day windows, step 90 d (train+validation data only)

| pair | #windows | frac EG t < -3.34 | median EG t | median resid half-life [P10,P90] | frac no half-life (phi>=1 or <=0) | beta median [min,max] |
|---|---|---|---|---|---|---|
| ETH/BTC | 22 | 0.09 | -1.91 | 30 [15, 103] | 0.05 | 1.12 [0.49, 1.93] |
| SOL/BTC | 10 | 0.20 | -2.07 | 43 [18, 107] | 0.00 | 1.61 [0.37, 3.03] |
| XRP/BTC | 19 | 0.00 | -2.31 | 30 [18, 45] | 0.00 | 0.67 [-0.01, 1.26] |

## Full grid: gross (zero cost, no tax) vs net (firi, tax), mean over ETH/SOL/XRP, capital 100k

| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |
|---|---|---|---|---|---|---|---|
| train | gross | 0.85 | 1.20 | 12/12 | 0.481 | 0.656 | 4.567 |
| train | firi, tax | 0.63 | 0.95 | 12/12 | 0.293 | 0.431 | 4.567 |
| train | kraken_base, tax | 0.67 | 0.94 | 12/12 | 0.286 | 0.424 | 4.567 |
| train | kraken_10k, tax | 0.69 | 0.96 | 12/12 | 0.306 | 0.436 | 4.567 |
| validation | gross | 0.35 | 0.63 | 9/12 | 0.032 | 0.204 | -0.152 |
| validation | firi, tax | 0.20 | 0.47 | 8/12 | -0.044 | 0.086 | -0.152 |
| validation | kraken_base, tax | 0.17 | 0.46 | 8/12 | -0.060 | 0.075 | -0.152 |
| validation | kraken_10k, tax | 0.23 | 0.49 | 8/12 | -0.030 | 0.096 | -0.152 |

## Runner-chosen config {'k': 1, 'mode': 'coint', 'n': 60}: capital x drawdown-throttle (firi, market, tax)

Overlay X% = drawdown throttle with limits (X/3, 2X/3, X), scales 0.5/0.25/0 (kill at X), 30-bar cooldown re-arm.

| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |
|---|---|---|---|---|---|---|
| train | 10000 | none | 0.332 | 0.95 | 0.416 | 8.3 |
| train | 10000 | 10% | 0.167 | 0.68 | 0.329 | 12.0 |
| train | 10000 | 20% | 0.253 | 0.86 | 0.299 | 9.7 |
| train | 10000 | 30% | 0.205 | 0.72 | 0.371 | 8.7 |
| train | 50000 | none | 0.333 | 0.95 | 0.415 | 8.3 |
| train | 50000 | 10% | 0.169 | 0.68 | 0.328 | 12.0 |
| train | 50000 | 20% | 0.255 | 0.87 | 0.298 | 9.7 |
| train | 50000 | 30% | 0.207 | 0.72 | 0.370 | 8.7 |
| train | 100000 | none | 0.334 | 0.95 | 0.415 | 8.3 |
| train | 100000 | 10% | 0.169 | 0.68 | 0.328 | 12.0 |
| train | 100000 | 20% | 0.255 | 0.87 | 0.298 | 9.7 |
| train | 100000 | 30% | 0.207 | 0.73 | 0.370 | 8.7 |
| validation | 10000 | none | -0.053 | 0.18 | 0.670 | 10.7 |
| validation | 10000 | 10% | 0.124 | 0.33 | 0.357 | 12.0 |
| validation | 10000 | 20% | 0.036 | 0.26 | 0.391 | 11.3 |
| validation | 10000 | 30% | 0.022 | 0.05 | 0.439 | 10.7 |
| validation | 50000 | none | -0.050 | 0.18 | 0.670 | 10.7 |
| validation | 50000 | 10% | 0.126 | 0.34 | 0.357 | 12.0 |
| validation | 50000 | 20% | 0.039 | 0.26 | 0.391 | 11.3 |
| validation | 50000 | 30% | 0.025 | 0.06 | 0.439 | 10.7 |
| validation | 100000 | none | -0.049 | 0.19 | 0.670 | 10.7 |
| validation | 100000 | 10% | 0.126 | 0.34 | 0.357 | 12.0 |
| validation | 100000 | 20% | 0.039 | 0.27 | 0.391 | 11.3 |
| validation | 100000 | 30% | 0.025 | 0.06 | 0.439 | 10.7 |

## DESCRIPTIVE pre-tax 'alt-or-BTC' rotation (chosen config; hold alt when long, else BTC) vs BTC buy-and-hold

Daily close-to-close returns, signal lagged one bar, cost = 0.80% per leg (ASSUMED all-in Firi-like one-way), a full alt<->BTC switch pays two legs (1.60%); no tax, no volume cap. Optimistic.

| pair | split | rotation CAGR | BTC B&H CAGR | alt B&H CAGR | rotation Sharpe | BTC Sharpe | switches |
|---|---|---|---|---|---|---|---|
| ETH/BTC | train | 0.366 | 0.722 | 0.770 | 0.80 | 1.08 | 20 |
| SOL/BTC | train | 2.821 | 1.741 | 16.084 | 2.09 | 1.72 | 2 |
| XRP/BTC | train | 0.129 | 0.531 | -0.019 | 0.56 | 0.96 | 28 |
| ETH/BTC | validation | -0.231 | -0.043 | -0.212 | -0.15 | 0.19 | 38 |
| SOL/BTC | validation | -0.432 | -0.043 | -0.226 | -0.24 | 0.19 | 26 |
| XRP/BTC | validation | 0.012 | -0.043 | -0.139 | 0.37 | 0.19 | 49 |
