# Result: h06_volume_price_divergence

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `volume_divergence` | interval 1d | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `64e1848380e8f564` (first seen: True) | FX assumed (not ECB): False

Long after volume signals not yet reflected in price (surge w/o move, OBV divergence, CMF>0); OHLCV only.

## Data
- BTC: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash 4af1f095c2c96ca4)
- ETH: 2017-08-17 00:00:00+00:00 .. 2026-11-26 00:00:00+00:00 (3389 bars, hash c70192c5d8a18792)

## TRAIN grid (12 configs; selection metric `sharpe`, chosen {'h': 10, 'mode': 'cmf', 'n': 50})
| params | score |
|---|---|
| {'h': 1, 'mode': 'accum', 'n': 20} | 0.101 |
| {'h': 1, 'mode': 'accum', 'n': 50} | 0.081 |
| {'h': 1, 'mode': 'obvdiv', 'n': 20} | -1.354 |
| {'h': 1, 'mode': 'obvdiv', 'n': 50} | -0.265 |
| {'h': 1, 'mode': 'cmf', 'n': 20} | 0.653 |
| {'h': 1, 'mode': 'cmf', 'n': 50} | 1.005 |
| {'h': 10, 'mode': 'accum', 'n': 20} | 0.484 |
| {'h': 10, 'mode': 'accum', 'n': 50} | 0.544 |
| {'h': 10, 'mode': 'obvdiv', 'n': 20} | -0.538 |
| {'h': 10, 'mode': 'obvdiv', 'n': 50} | -0.152 |
| {'h': 10, 'mode': 'cmf', 'n': 20} | 1.022 |
| {'h': 10, 'mode': 'cmf', 'n': 50} | 1.071 |

## VALIDATION (chosen params {'h': 10, 'mode': 'cmf', 'n': 50}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.3 | 0.342 | True |
| min_net_cagr | 0.0 | 0.029 | True |
| min_excess_cagr_vs_bh | 0.0 | 0.113 | True |
| max_drawdown | 0.4 | 0.503 | False |
| min_round_trips | 6 | 7.000 | True |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | 0.127 | 0.488 | 0.471 | 7 | 0.002 | 0.018 |
| ETH | -0.068 | 0.196 | 0.534 | 7 | -0.169 | -0.133 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.

## Addendum (author notes)
- Trials: 12 grid configs (family `volume_divergence`); no amendment to the prereg, no extra trials.
- EMPIRICAL (VALIDATION 2022-2023, 2 assets): the TRAIN-selected CMF(50, hold 10d) failed the pre-declared max-drawdown criterion
  (mean 0.503 > 0.40) although Sharpe, net CAGR and excess vs buy-and-hold passed; ETH net CAGR was negative. Verdict is therefore
  failure; the TEST split was never touched. The capital (10k/50k/100k) and 10/20/30% drawdown-limit sensitivities were
  pre-declared as TEST-stage only, so they were not run. The drawdown criterion is not to be relaxed post hoc.
- OBV-divergence variants had negative TRAIN Sharpe (sign opposite to the hypothesis); the surge-without-move trigger had weak TRAIN Sharpe (0.08-0.54).
- The taker-buy ratio was unavailable (OHLCV only); CMF (CLV-weighted volume) is the proxy. The only decent TRAIN performer is
  essentially a bull-market proxy (CMF>0 tends to be true in uptrends), so even a pass would not isolate a volume-divergence edge.

## Skeptic review
Independent reviewer. Strategy and prereg were not edited.

- **Look-ahead (EMPIRICAL, BTC/ETH daily, 3389 bars each):** I re-implemented the CMF(50, h=10) signal from scratch. It matches the author's signal on 100% of bars. I also tested accum(20,10) and obvdiv(20,1). For all three, truncating the data at four cut points gave zero signal differences. Scaling all bars from index 2000 on by 1.7x gave zero differences in earlier signals. I found no look-ahead. The engine lags the position one bar, so execution is at the next bar.
- **Re-run (EMPIRICAL):** I re-ran VALIDATION for ETH with preset firi and tax on. Final net NOK 88,145.21 matches registry.jsonl exactly. The BTC and ETH validation rows in the registry are consistent with the report.
- **Prereg integrity:** The sha256 of the file is 64e18483..., which equals the registry prereg entry. The registry has one prereg entry and no amendment. The criteria in the report match the machine-readable declaration.
- **Test split:** The registry has no TEST-split run for h06, and the final verdict is `validation_failed`. This is consistent with TEST never being touched.
- **Trial count:** There are 12 grid configs, each run on 2 assets (24 TRAIN rows), plus 2 VALIDATION rows. n_trials=12 is correct. DSR was not computed, since the TEST stage was not reached.
- **Survivorship and data:** The data are two large assets (BTC, ETH) with one historical path. The VALIDATION window is a single bear-then-recovery episode. This is weak evidence in either direction.
- **Tax and costs:** The firi preset has a 0.7% fee plus spread and slippage. FIFO tax applies and losses are carried forward only. Tax was zero in VALIDATION because of realized losses, so tax did not drive the result.
- **Cherry-picking:** I found none. The grid was not extended, and the DD criterion was not relaxed after the fact.

**Concerns about how strongly the result is stated**
1. The author's "excess vs B&H +11.3pp" is not real alpha. CMF>0 held 82-84% of days over the full sample, so the strategy is mostly beta. Its smaller drawdown comes from missing part of a bear market. The comparison is with a bear-market B&H (BTC -11% and ETH -39% over VALIDATION; B&H max DD 0.67 and 0.74).
2. The Sharpe pass is marginal. Mean Sharpe is 0.342 against a 0.3 threshold, with 7 round trips per asset and 2 assets. It is not statistically distinguishable from zero or from B&H.
3. The drawdown fail (0.503 against 0.40) is a legitimate fail. The strategy's drawdown is lower than B&H, but the criterion was pre-declared in absolute terms. It should not be reinterpreted post hoc.
4. TRAIN Sharpe of about 1.07 is mainly the 2017-2021 bull market, so the TRAIN selection is not evidence of an edge.
5. CMF is only a proxy for the taker-buy ratio. The result cannot falsify the taker-ratio version of the hypothesis.

**Verdict:** The result is trustworthy (no leak, prereg intact, TEST untouched, numbers reproduced). NO_PROFITABLE_STRATEGY is the correct conclusion. It should be phrased as "failed validation, and not distinguishable from long-beta exposure". It should not be described as a near miss or a promising signal.
