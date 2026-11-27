# Pre-registration: h08_onchain_funding_liq

Written BEFORE any h08 backtest was run or looked at. (EMPIRICAL note on what the author did before writing: only checked that
public endpoints answer and from which date the series start; no signal, return or P&L number was computed. The author knows
generally that BTC/ETH trended strongly 2017-2021, fell in 2022 and recovered from 2023. Other hypotheses' results were not used.)

## Hypothesis
Long/flat spot BTC and ETH where the default position is LONG and the strategy goes FLAT when a slow, publicly available
"crowding / overvaluation / weak-fundamentals" indicator is in the extreme of its own history. Such a filter earns a better
net-of-cost, net-of-tax risk-adjusted return than vol-matched buy-and-hold (a risk-reduction hypothesis, not a CAGR-beating one).

## Economic rationale (ASSUMPTION, not established)
* Funding rate: persistently high perp funding = crowded leveraged longs; forced deleveraging follows (contrarian, de-risk).
* Open interest: fast build-up of open interest (coin units) = leverage accumulation; liquidation cascades hit such regimes.
* Fear & Greed: sentiment extremes mean-revert; high greed is a (weak) contrarian de-risk signal.
* MVRV: market value / realized value; high = holders in large unrealised profit = distribution risk (long-cycle valuation).
* Exchange net flow (inflow - outflow): net inflow to exchanges = coins moved to be sold.
* Active addresses: falling usage relative to the 1-year average = weakening fundamentals.
Counter-forces: all are noisy, crowded and (for on-chain) revised/labelled with hindsight; each flat period gives up beta; every
round trip pays costs and 22% tax on gains (losses carried forward only). Prior is that the filters mostly reduce exposure
without adding timing skill.

## Expected sign
+1 on Sharpe vs vol-matched B&H and on drawdown vs B&H; NOT expected to beat unleveraged B&H raw CAGR in strong bull phases.

## Data (only endpoints proven reachable; all public, keyless, read-only; EMPIRICAL start dates seen at the endpoint)
| series | source | history | status |
|---|---|---|---|
| exchange flows in/out USD (FlowInExUSD, FlowOutExUSD), active addresses (AdrActCnt), MVRV (CapMVRVCur), BTC and ETH | CoinMetrics community API, daily | BTC 2011-.. (MVRV 2010-..), ETH 2015-.. | used |
| Fear & Greed index (market-wide, applied to both assets) | alternative.me /fng | 2018-02-01.. | used |
| perp funding rate BTC/ETH | Binance USD-M archive (data.binance.vision) | 2019-09.. | used |
| open interest (coin units), BTC/ETH | Binance USD-M archive `metrics` daily files (5-minute snapshots, last snapshot of the UTC day) | first file found 2020-09-01 | used (short TRAIN history) |
| liquidations | Binance archive `liquidationSnapshot` returns 404, `fapi` returns HTTP 451, Bybit returns 403 | - | DATA-BLOCKED: liquidation spikes are NOT tested; this hypothesis can say nothing about them |
Publication lags / look-ahead control (ASSUMPTION; every feature for bar t uses source dates <= t-lag only):
* CoinMetrics on-chain: lag 2 days (observed: the value dated D appears as "flash" about 26h after D starts, so lag 1 would be
  just feasible; 2 days is the safety margin). KNOWN UNCONTROLLED BIAS: the history we download is the CURRENT revised vintage
  (exchange labels, "flash" -> "reviewed"); point-in-time vintages are not reachable. On-chain results are therefore optimistic by
  an unknown amount and a pass would be weaker evidence than a pass for funding/F&G/OI.
* Fear & Greed: lag 1 day. Funding: daily mean of the events dated D, lag 1 day. Open interest: last snapshot of day D, lag 1 day.

## Signal (daily bars, decided at the close of day t, executed by the engine at the next open + delay; only rows <= t used)
For `mode` in {fund, fng, mvrv, flow, addr, oi} and smoothing window `n` (days) define the feature `f_t`:
* `fund`: mean over the last n known days of the daily mean funding rate.
* `fng`: mean over the last n known days of the Fear & Greed value (0-100).
* `mvrv`: mean over the last n known days of CapMVRVCur.
* `flow`: sum_n(FlowInExUSD - FlowOutExUSD) / sum_n(FlowInExUSD + FlowOutExUSD).
* `addr`: -(mean_n(AdrActCnt) / mean_365(AdrActCnt)) (sign flipped so that "high f" = weak usage).
* `oi`: log( OI_coins_t / OI_coins_{t-n} ) after the lag.
`pct_t` = expanding percentile rank of `f_t` among ALL known `f` values up to and including t (min 365 observations).
Position (weight 1.0 or 0.0): FLAT if `pct_t >= p`, otherwise LONG. While `pct_t` is undefined (no data yet, or < 365 observations,
e.g. funding before ~2020-09, OI before ~2021-09) the filter is inactive and the position is LONG (= buy-and-hold exposure).
No shorting, no leverage, no hysteresis, no other states.

## Parameter grid (6 x 2 x 2 = 24 configs, fixed; nothing added after seeing results)
* `mode`: fund, fng, mvrv, flow, addr, oi
* `p`: 0.8, 0.9
* `n`: 7, 30

## Assets / interval / splits
BTC and ETH (Binance spot USDT, daily built from hourly), interval 1d. TRAIN to 2021-12-31, VALIDATION 2022-01-01..2023-12-31,
TEST 2024-01-01..end (locked, one shot). Runner capital 100,000 NOK. Capital 10k/50k/100k NOK and the 10/20/30% drawdown
throttle are DESCRIPTIVE sensitivity (script experiments/scripts/h08_sensitivity.py) with the TRAIN-selected params; they never
feed selection or the verdict; run on VALIDATION and, only if the primary TEST is reached, on TEST.

## Selection rule on TRAIN
Maximise the mean over BTC/ETH of net Sharpe (preset `firi`, tax on, 100k NOK). Ties: first in grid order.
Remark (honest): in TRAIN some modes are inactive for a long time (funding/OI have short history) and then equal buy-and-hold, so
the selection is partly "which filter ever was active during a bull run" - this is accepted as part of the pre-declared rule.

## Success criteria
VALIDATION (runner, preset `firi`, equal-weight mean over BTC/ETH): Sharpe >= 0.3, net CAGR >= 0, net CAGR excess vs
buy-and-hold >= 0, max drawdown <= 0.40, round trips >= 6.
TEST (runner, preset `firi`): net CAGR > 0 and DSR >= 0.5 (n_trials from registry, family `onchain_derivs`).
Human-read conditions for "supports the hypothesis", on TEST, all required:
1. net CAGR > 0 under BOTH `firi` and `kraken_base` and under the stress presets, after tax;
2. Sharpe > vol-matched B&H Sharpe AND max drawdown < B&H max drawdown;
3. net CAGR >= cash (0) and >= vol-matched B&H net CAGR (point estimate);
4. paired block-bootstrap 95% CI of the difference vs B&H reported; a CI including 0 means "not distinguishable from buy-and-hold".
If 1-3 are not all met: NOT SUPPORTED.

## What falsifies it
VALIDATION failure; TEST net CAGR <= 0 on either venue; Sharpe <= vol-matched B&H on TEST; DSR < 0.5; the benefit vanishing after
tax; or the chosen mode being an on-chain mode whose edge cannot be distinguished from revision/labelling hindsight (flagged,
not decidable with the available vintage). A pass resting on one bull/bear episode is flagged weak evidence.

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
