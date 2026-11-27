# Pre-registration: h04_vol_breakout_regime

Written BEFORE any h04 backtest was run or looked at. (EMPIRICAL note: the author knows generally that BTC/ETH trended strongly
2017-2021, fell in 2022 and recovered from 2023; no h04 numbers were seen. Other hypotheses h01-h03 were run by earlier
workers; their conclusions were not used to design this one.)

## Hypothesis
Long/flat spot BTC and ETH, entered on an **ATR-channel volatility breakout** (close above SMA(N) + k*ATR(N)), optionally
(a) only after a recent **volatility compression** ("squeeze": realised vol in the bottom quartile of its trailing year at some
point in the last N days) and (b) only while a **slow regime filter** holds (close above its 200-day SMA), earns better
net-of-cost, net-of-tax risk-adjusted returns than **vol-matched buy-and-hold**, mainly through avoiding drawdowns.

## Economic rationale (ASSUMPTION, not established)
Volatility clusters and alternates between low-vol compression and high-vol expansion; a close that exits its recent ATR band
after compression signals the start of a directional move that retail flow and slow information diffusion extend (momentum,
positive serial correlation of sign). A long window (200d) regime filter avoids noisy short-window regime estimates and keeps
the strategy out of prolonged bear markets. Counter-forces: breakouts are often false (whipsaw), every round trip pays fees,
spread and 22% Norwegian tax on realised gains (losses only carried forward), and the lagged entry gives up the early part of
every move.

## Expected sign
+1 for Sharpe/Calmar vs vol-matched B&H. NOT expected to beat unleveraged B&H raw CAGR in a strong bull market.

## Signal (exact, daily bars, decided at the close of day t, executed by the engine at the next open + delay)
* `mid_t` = SMA of close over last N rows (<= t); `ATR_t` = SMA over last N rows of true range
  (`max(high-low, |high-prev_close|, |low-prev_close|)`).
* Entry (when flat): `close_t > mid_t + k*ATR_t` AND regime ok AND squeeze ok.
* Exit (when long): `close_t < mid_t` (channel mid line) OR regime not ok. Weight is 1.0 when long, 0 when flat.
* Regime ok: if `R = 0` always true, else `close_t > SMA_R(close)_t`.
* Squeeze ok: if `squeeze = 0` always true; else within the last N rows (<= t) there was a day with
  `vol20 <= trailing 250-day 25% quantile of vol20`, where `vol20` = std of last 20 daily simple returns.
* NaN inputs (warm-up) -> flat. No shorting, no leverage.

## Parameter grid (2 x 2 x 2 x 2 = 16 configs, fixed; nothing added after seeing results)
* `N` (channel/ATR window, days): 20, 50
* `k` (ATR multiples): 1.0, 2.0
* `R` (regime SMA days; 0 = off): 0, 200
* `squeeze` (compression precondition): 0, 1

## Assets / interval / data
BTC and ETH (Binance spot USDT, daily built from hourly), interval 1d. SOL/XRP not used (short history, survivorship).
Splits: TRAIN to 2021-12-31, VALIDATION 2022-01-01..2023-12-31, TEST 2024-01-01..end (locked, one shot).
Runner prereg capital: 100,000 NOK. Capital 10k/50k/100k and drawdown-throttle variants (none; 10/20/30% throttle; single-limit
kill at 10%, 20%, 30% with 30-day re-arm) are reported as DESCRIPTIVE sensitivity only, with parameters fixed by the 100k TRAIN
selection. They never feed selection or the pass/fail verdict; TEST sensitivity runs are done only if the primary TEST is reached.

## Selection rule on TRAIN
Maximise the mean over BTC/ETH of net Sharpe (cost preset `firi`, tax on, 100k NOK). Ties: first in grid order.

## Success criteria
VALIDATION (runner, preset `firi`, equal-weight mean over BTC/ETH): Sharpe >= 0.3, net CAGR >= 0, net CAGR excess vs
buy-and-hold >= 0, max drawdown <= 0.40, round trips >= 4.
TEST (runner, preset `firi`): net CAGR > 0 and DSR >= 0.5, n_trials counted from the registry for family `volbreak`.
Additional human-read conditions for the final claim "supports the hypothesis", all on TEST, all required:
1. net CAGR > 0 under BOTH `firi` and `kraken_base`, and still > 0 under `firi_stress` and `kraken_stress`, after tax;
2. strategy Sharpe > vol-matched B&H Sharpe AND max drawdown < buy-and-hold max drawdown (mean over assets);
3. strategy net CAGR >= cash (0) and >= vol-matched B&H net CAGR (point estimate, mean over assets);
4. paired block-bootstrap 95% CI of the CAGR/Sharpe difference vs B&H is reported; the claim is risk-adjusted and a CI that
   includes 0 is stated as "not distinguishable from buy-and-hold".
If criteria 1-3 are not all met the verdict is NOT SUPPORTED.

## What falsifies it
* VALIDATION failure; or TEST net CAGR <= 0 after costs/tax on either venue preset; or Sharpe <= vol-matched B&H Sharpe on TEST;
  or DSR < 0.5; or the benefit disappears relative to vol-matched B&H after tax.
* A pass resting on a single bull/bear episode is flagged as weak evidence regardless of criteria (single historical path).

## Machine-readable declaration
```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.3, "min_net_cagr": 0.0, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 4},
  "test_criteria": {"min_net_cagr": 0.0, "min_dsr": 0.5},
  "capital_nok": 100000
}
```
