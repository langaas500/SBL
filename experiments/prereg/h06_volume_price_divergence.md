# Pre-registration: h06_volume_price_divergence

Written BEFORE any h06 backtest was run or looked at. (EMPIRICAL note: the author only knows generally that BTC/ETH trended
strongly 2017-2021, fell in 2022, recovered from 2023. No h06 numbers were seen. Results of other hypotheses were not used.)

## Hypothesis
Long/flat spot BTC and ETH, using **volume-vs-price divergence** (volume information that price has not yet reflected) as an entry
signal, earns better net-of-cost, net-of-tax risk-adjusted returns than **vol-matched buy-and-hold**.

## Economic rationale (ASSUMPTION, not established)
Informed or large buyers accumulate over several sessions; their footprint appears in volume and in where the close sits inside
the bar before price moves ("volume surge without price move", rising OBV with flat/falling price, positive close-location-weighted
volume flow). Counter-forces: crypto is liquid and heavily arbitraged, volume is noisy and partly wash-traded, every round trip
pays fees+spread and 22% Norwegian tax on gains (losses only carried forward), and such signals are flat in most trending bull
phases and so give up beta.

## Data limitation (honest note)
The loaded data are Binance spot OHLCV only. The **taker-buy ratio (taker buy base volume / volume) is NOT available** in the cache.
Proxy used instead: close-location value CLV = ((close-low)-(high-close))/(high-low), i.e. Chaikin Money Flow, an OHLCV-based
approximation of buy/sell pressure. It is not the true taker ratio; a failure here does not falsify the taker-ratio version.

## Expected sign
+1 (positive net edge vs vol-matched B&H on Sharpe). Not expected to beat unleveraged B&H raw CAGR in strong bull markets.

## Signal (daily bars, decided at the close of day t, executed by the engine at the next open + delay; only rows <= t used)
Trigger `s_t` (boolean) by `mode`, window `n`:
* `accum`: volume surge without price move: `volume_t >= 2.0 * SMA_n(volume)_t` AND `|close_t/close_{t-1}-1| <= 0.5 * std_n(daily return)_t`.
* `obvdiv`: bullish OBV divergence: with `OBV_t = cumsum(sign(close_t-close_{t-1})*volume_t)`: `OBV_t - OBV_{t-n} > 0` AND `close_t/close_{t-n}-1 <= 0`.
* `cmf`: `CMF_t = sum_n(CLV*volume)/sum_n(volume) > 0` (CLV = 0 when high==low).
Position (weight 1.0 or 0.0): long at t if the trigger fired on any of the last `h` rows (<= t), i.e. `rolling_max_h(s)`;
`h` is the holding/persistence window in days. NaN (warm-up) -> flat. No shorting, no leverage.

## Parameter grid (3 x 2 x 2 = 12 configs, fixed; nothing added after seeing results)
* `mode`: accum, obvdiv, cmf
* `n` (days): 20, 50
* `h` (days): 1, 10

## Assets / interval / data
BTC and ETH (Binance spot USDT, daily built from hourly), interval 1d. Splits: TRAIN to 2021-12-31, VALIDATION
2022-01-01..2023-12-31, TEST 2024-01-01..end (locked, one shot). Runner prereg capital 100,000 NOK. Capital 10k/50k/100k and
drawdown limits 10/20/30% (throttle) are DESCRIPTIVE sensitivity with parameters fixed by the TRAIN selection; they never feed
selection or the verdict, and are run on TEST only if the primary TEST is reached.

## Selection rule on TRAIN
Maximise mean over BTC/ETH of net Sharpe (preset `firi`, tax on, 100k NOK). Ties: first in grid order.

## Success criteria
VALIDATION (runner, preset `firi`, equal-weight mean over BTC/ETH): Sharpe >= 0.3, net CAGR >= 0, net CAGR excess vs
buy-and-hold >= 0, max drawdown <= 0.40, round trips >= 6.
TEST (runner, preset `firi`): net CAGR > 0 and DSR >= 0.5 (n_trials from registry, family `volume_divergence`).
Human-read conditions for "supports the hypothesis", on TEST, all required:
1. net CAGR > 0 under BOTH `firi` and `kraken_base` and under the stress presets, after tax;
2. Sharpe > vol-matched B&H Sharpe AND max drawdown < B&H max drawdown;
3. net CAGR >= cash (0) and >= vol-matched B&H net CAGR (point estimate);
4. paired block-bootstrap 95% CI of difference vs B&H reported; a CI including 0 means "not distinguishable from buy-and-hold".
If 1-3 are not all met: NOT SUPPORTED.

## What falsifies it
VALIDATION failure; TEST net CAGR <= 0 on either venue; Sharpe <= vol-matched B&H on TEST; DSR < 0.5; or benefit vanishing after
tax. A pass resting on one bull/bear episode is flagged weak evidence (single historical path).

## Machine-readable declaration
```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.3, "min_net_cagr": 0.0, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 6},
  "test_criteria": {"min_net_cagr": 0.0, "min_dsr": 0.5},
  "capital_nok": 100000
}
```
