# Result: h05_orderbook_imbalance

**Verdict: NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met; TEST split was not touched.**

Family `orderflow` | interval 1h | assets ['BTC', 'ETH'] | expected sign 1
Prereg sha256 `035ae0440a8f96d6` (first seen: True) | FX assumed (not ECB): False

Long-only hourly signed taker-volume imbalance (order-book-imbalance proxy), flow vs contra, BTC/ETH.

## Data
- BTC: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash 999c4b97689a5f4a)
- ETH: 2017-08-17 04:00:00+00:00 .. 2026-11-26 23:00:00+00:00 (81205 bars, hash 3c83e0448273bffd)

## TRAIN grid (16 configs; selection metric `sharpe`, chosen {'hold': 24, 'k': 0.0, 'model': 'flow', 'n': 6})
| params | score |
|---|---|
| {'hold': 6, 'k': 0.0, 'model': 'flow', 'n': 6} | -2.569 |
| {'hold': 6, 'k': 0.0, 'model': 'flow', 'n': 24} | -2.000 |
| {'hold': 6, 'k': 0.0, 'model': 'contra', 'n': 6} | -2.460 |
| {'hold': 6, 'k': 0.0, 'model': 'contra', 'n': 24} | -2.134 |
| {'hold': 6, 'k': 1.0, 'model': 'flow', 'n': 6} | -3.432 |
| {'hold': 6, 'k': 1.0, 'model': 'flow', 'n': 24} | -3.094 |
| {'hold': 6, 'k': 1.0, 'model': 'contra', 'n': 6} | -3.308 |
| {'hold': 6, 'k': 1.0, 'model': 'contra', 'n': 24} | -2.787 |
| {'hold': 24, 'k': 0.0, 'model': 'flow', 'n': 6} | 0.703 |
| {'hold': 24, 'k': 0.0, 'model': 'flow', 'n': 24} | -0.430 |
| {'hold': 24, 'k': 0.0, 'model': 'contra', 'n': 6} | 0.545 |
| {'hold': 24, 'k': 0.0, 'model': 'contra', 'n': 24} | -0.596 |
| {'hold': 24, 'k': 1.0, 'model': 'flow', 'n': 6} | -1.507 |
| {'hold': 24, 'k': 1.0, 'model': 'flow', 'n': 24} | -1.582 |
| {'hold': 24, 'k': 1.0, 'model': 'contra', 'n': 6} | -1.460 |
| {'hold': 24, 'k': 1.0, 'model': 'contra', 'n': 24} | -1.861 |

## VALIDATION (chosen params {'hold': 24, 'k': 0.0, 'model': 'flow', 'n': 6}) passed=False
| criterion | threshold | measured | pass |
|---|---|---|---|
| min_sharpe | 0.5 | -0.110 | False |
| min_net_cagr | 0.04 | -0.237 | False |
| min_excess_cagr_vs_bh | 0.0 | -0.161 | False |
| max_drawdown | 0.4 | 0.714 | False |
| min_round_trips | 30 | 28.500 | False |

| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |
|---|---|---|---|---|---|---|
| BTC | -0.169 | -0.054 | 0.673 | 30 | 0.013 | 0.013 |
| ETH | -0.304 | -0.166 | 0.755 | 27 | -0.164 | -0.164 |

All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS.


---
## Addendum (written by the hypothesis author after the runner finished; descriptive, never changes the verdict)

### A. Order-book data feasibility (EMPIRICAL, probed 2026-11-27 through the session proxy, public keyless endpoints)
| source | result |
|---|---|
| Binance SPOT archive `spot/daily/bookTicker/BTCUSDT/...` | HTTP 404: no historical spot book data (spot archive has klines/trades/aggTrades only) |
| Binance USD-M FUTURES archive `bookDepth` (cumulative depth at +-1..5 % from mid, ~30 s snapshots) | 404 for 2020-06-01 and 2022-12-31; 200 from 2023-01-01 to 2026-11-26 (file ~0.5 MB/day, 28,800 rows for 2024-01-15) |
| Binance USD-M FUTURES `bookTicker` (top of book, every update) | 200 for 2024-01-15 (~188 MB zipped for ONE day) |
| live `data-api.binance.vision` REST/WS depth | 200, present only (no history) |
| Firi / Kraken historical L2 | not probed here (no public bulk archive known; ASSUMPTION) |

Consequence: a true spot-L2 imbalance backtest is DATA-BLOCKED. The only archived book data is for the futures perpetual (a
different instrument and venue than Firi/Kraken spot) and starts 2023-01-01, so under the fixed split rules (TRAIN ends 2021-12-31,
VALIDATION 2022-2023, TEST 2024+) it has no TRAIN period and one year of VALIDATION. I did not backtest it (that would have
required a new, differently designed pre-registration with a different split; it is listed as a follow-up).

Forward-collection design: `experiments/scripts/h05_l2_collector.py` (public WS `@depth20@100ms` or REST polling, 1 Hz size-weighted
imbalance at top-1/5/20 levels, hard cap 600 s). Smoke test (EMPIRICAL): REST mode 8 rows in 8 s, WS mode 7 rows in 8 s, both worked
through the proxy (data written to git-ignored `data/l2_forward/`; no statistical conclusion drawn from them). A usable
sample needs months of continuous collection (a service with reconnect/gap handling), then a fresh pre-registration with its own
TRAIN/VALIDATION/TEST split on the forward data; at 1 Hz and top-20 levels that is ~100 MB/day of CSV or ~10-20 MB/day of parquet.

### B. Proxy test: what was run
Bar-level signed-volume imbalance from Binance spot kline column 9 (taker buy base volume), BTCUSDT/ETHUSDT 1h, 2017-08-17..2026-11-26
(EMPIRICAL; 81,205 bars per asset; check: taker buy <= volume on every bar). Grid of 16 configs (family `orderflow`, 16 trials).
TRAIN selection (preset firi, after 22 % tax) picked {flow, n=6, k=0, hold=24}: with k=0 and hold=24 this rule is invested in most
bars (half the hourly z-scores exceed 0 and a trigger holds 24 h), i.e. it is close to a noisy buy-and-hold, which explains why the
configs with hold=24 and k=0 are the only ones with a positive TRAIN Sharpe (0.70 / 0.55 for n=6, flow/contra) while every
selective rule has a hugely negative Sharpe (-1.5 .. -3.4) after Firi costs (0.70 % per side) from over-trading. That is
EMPIRICAL on the TRAIN sample, not a signal edge.
VALIDATION FAILED all five pre-declared criteria (Sharpe -0.11 vs >=0.5; net CAGR -23.7 % vs >=4 %; excess vs B&H -16.1 pp; maxDD
71.4 % vs <=40 %; 28.5 round trips vs >=30). TEST was never touched (no test_lock). Verdict: NO_PROFITABLE_STRATEGY.

### C. Descriptive sensitivity and gross diagnostic (`experiments/scripts/h05_sensitivity.py`; TRAIN/VALIDATION data only)
## Sensitivity (VALIDATION, chosen config)
| capital NOK | preset | overlay | net CAGR | Sharpe | maxDD |
|---|---|---|---|---|---|
| 10000 | firi | none | -0.240 | -0.12 | 0.714 |
| 50000 | firi | none | -0.237 | -0.11 | 0.714 |
| 100000 | firi | none | -0.237 | -0.11 | 0.714 |
| 100000 | firi | throttle10/20/30 | -0.366 | -1.08 | 0.691 |
| 100000 | kraken_base | none | -0.284 | -0.21 | 0.728 |
| 100000 | kraken_10k | none | -0.194 | -0.02 | 0.703 |

## Gross diagnostic: corr(z_t, r_{t+1}) and mean next-1h/next-6h return (bp) when z>1 vs z<-1; TRAIN and VALIDATION only
train BTC n=6: corr(z,r1h)=0.0055  r1h|z>1=1.2bp |z<-1=0.3bp  r6h|z>1=8.1bp |z<-1=1.3bp  (N=37491, iid t-stat of corr=1.1)
train BTC n=24: corr(z,r1h)=0.0113  r1h|z>1=1.3bp |z<-1=-2.0bp  r6h|z>1=5.3bp |z<-1=-14.3bp  (N=37473, iid t-stat of corr=2.2)
train ETH n=6: corr(z,r1h)=0.0051  r1h|z>1=1.3bp |z<-1=-0.4bp  r6h|z>1=5.8bp |z<-1=-3.5bp  (N=37491, iid t-stat of corr=1.0)
train ETH n=24: corr(z,r1h)=0.0072  r1h|z>1=1.6bp |z<-1=-1.9bp  r6h|z>1=10.3bp |z<-1=-2.2bp  (N=37473, iid t-stat of corr=1.4)
validation BTC n=6: corr(z,r1h)=-0.0040  r1h|z>1=-1.3bp |z<-1=0.6bp  r6h|z>1=-0.0bp |z<-1=-1.2bp  (N=17512, iid t-stat of corr=-0.5)
validation BTC n=24: corr(z,r1h)=0.0070  r1h|z>1=-0.8bp |z<-1=-0.6bp  r6h|z>1=-8.4bp |z<-1=-6.4bp  (N=17512, iid t-stat of corr=0.9)
validation ETH n=6: corr(z,r1h)=-0.0015  r1h|z>1=-1.6bp |z<-1=-0.2bp  r6h|z>1=-3.3bp |z<-1=-0.5bp  (N=17512, iid t-stat of corr=-0.2)
validation ETH n=24: corr(z,r1h)=0.0036  r1h|z>1=1.3bp |z<-1=-0.9bp  r6h|z>1=2.4bp |z<-1=-2.3bp  (N=17512, iid t-stat of corr=0.5)


Reading (EMPIRICAL, one path): even the GROSS relationship is tiny. Correlation between the z-scored taker imbalance and the next
executable 1h return is 0.0 to 0.011 in TRAIN (iid t about 1-2, likely overstated by vol clustering) and -0.004 to 0.007 in
VALIDATION (t within +-1). The conditional next-hour return difference between strong net buying (z>1) and strong net selling
(z<-1) is about 0.9 to 3.5 bp in TRAIN and has no consistent sign in VALIDATION, against round-trip costs of ~140 bp on Firi (0.70 %
per side) and 160 bp (taker, 0.80 %/side) on Kraken base before spread. Drawdown
throttling and different capital (10k/50k/100k NOK) do not rescue the rule (the throttle made it worse: -36.6 % CAGR). The
hourly taker ratio is therefore not a tradeable edge for a retail NOK spot investor, even before considering that it is only a proxy.

### D. Honest limits
* This does NOT test book imbalance: resting-liquidity information is absent from taker flow. The negative result applies to the
  proxy only; the hypothesis proper (order-book imbalance at second/minute horizons) stays UNTESTED and data-blocked. Even if
  real, such effects live at horizons where retail costs (0.4-0.7 % per side) are prohibitive; only a maker/rebate setup could
  plausibly exploit them (ASSUMPTION, untested).
* Taker flow is measured on Binance (not available to Norwegians); Firi/Kraken flow may differ.
* Single historical path; n_trials=16 for the DSR family `orderflow`; no multiple-testing escape is needed since nothing passed.
* No claims of profitability are made. Registry shows prereg sha, 16 TRAIN runs x 2 assets, validation runs and a `validation_failed` verdict.


---
## Skeptic review (independent; did not edit strategy or prereg)

**Verdict: NO_PROFITABLE_STRATEGY stands. Result trustworthy for the taker-flow PROXY only; the real order-book hypothesis is untested.**

Checks performed (EMPIRICAL, BTC/ETH 1h, 81,205 bars each):
* Prereg integrity: file sha256 equals the registry prereg row (035ae044...). No amendment exists. Timestamps: prereg file mtime 22:09:29, taker parquet files written 22:09:51/22:09:59, registry prereg row 22:10:20, so the prereg predates any taker data. OK.
* Test split: no h05 `test_lock` in registry (the only test_lock is h00). Registry holds 16 TRAIN x 2 assets, 1 VALIDATION per asset, 1 verdict `validation_failed`. TEST untouched. OK.
* Look-ahead: I re-implemented the signal with a numpy loop (OFI, 720-bar z, 24-bar hold); max abs difference vs `signal()` = 0.0. Truncation test on real data (cut at 20k/50k/70k bars) gives identical prefixes. Signal at t uses rows <= t only; engine executes next bar. No leakage found.
* Independent validation backtest (close-to-close, 0.7 %/side, no tax): BTC CAGR -15.2 %, ETH -31.1 %, Sharpe -0.04/-0.20, trips 29/26. Consistent with the author (-16.9 %/-30.4 %, Sharpe -0.05/-0.17, trips 30/27). Failure replicated.
* DSR trial count 16 is correct for the declared grid. Moot, nothing passed. Note the selection also compares both signs (flow/contra) inside the 16, so no hidden extra trials.
* Cost/tax: Firi 0.70 %/side is a conservative-to-realistic retail assumption (ASSUMPTION); tax is ~0 on losing runs so does not drive the result.

Issues / caveats:
1. TRAIN winner is ~95 % invested (TRAIN exposure 0.953), i.e. a noisy buy-and-hold; all selective configs lost ~-80 % CAGR from costs (the TRAIN grid is dominated by a cost-turnover effect, not signal quality). The selection rule rewarded beta in the 2017-2021 bull market. Gross split on my check: mean next-bar return 1.2 bp when long vs -1.3 bp when flat in TRAIN, which is just exposure/trend.
2. Buy-and-hold benchmark figures look inconsistent with raw prices: BTC 2022-01-01..2023-12-31 closes 46.3k to 42.5k imply about -4 % CAGR (I get -4.4 %), ETH 3.68k to 2.28k imply about -21 % (I get -21.2 %), but the table reports +1.3 % and -16.4 %. Likely a benchmark tax/accounting quirk in the engine; the "excess -16.1 pp" is therefore overstated (about -10.5 pp by my numbers). Does not change the verdict since the absolute criteria (Sharpe, CAGR, drawdown) fail independently. Recommend someone audit the engine's B&H benchmark.
3. Round trips 28.5 vs 30 is a marginal fail on an arguably irrelevant criterion; the rest fail by wide margins.
4. Conclusion strength: the author's "not a tradeable edge" is fair for this proxy at 1h with retail costs. It must not be read as evidence about order-book imbalance, which is data-blocked. The futures `bookDepth` follow-up (2023+) would have no TRAIN under fixed splits.
5. Taker flow from Binance is not available to the target retail venues; iid-based t-stats in the gross diagnostic are optimistic.
6. Whether `data.binance.vision` probes (404/200) are accurate was not re-verified by me; treated as author EMPIRICAL claims.
