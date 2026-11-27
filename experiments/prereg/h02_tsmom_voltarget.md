# Pre-registration: h02_tsmom_voltarget

Written BEFORE any h02 backtest was run or looked at. (EMPIRICAL note: the author knows generally that BTC trended strongly
2017-2021 and fell in 2022; no h02 numbers were seen.)

## Hypothesis
Time-series momentum (TSMOM) on BTC and ETH spot, long/flat, with (a) volatility targeting of position size and (b) a
drawdown-throttle risk overlay (10/20/30% limits, scales 0.5/0.25/0, kill switch), delivers **better risk-adjusted net returns
than vol-matched buy-and-hold** (same average risk, NOK, after costs and 22% Norwegian tax), mainly through lower drawdown.

## Economic rationale (ASSUMPTION, not established)
Crypto returns show positive serial correlation in sign over weeks-months (herding, slow information diffusion, retail flow
chasing); long/flat trend rules cut exposure in sustained bear markets. Volatility clustering makes vol-scaling reduce exposure
before the worst losses. Counter-forces: whipsaw costs, taxes realised on every round trip (22% on gains, loss only carried
forward), Firi/Kraken fees+spreads, and that vol-targeting a long-only spot position (no leverage, weight capped at 1) means
average exposure is well below 1, so raw CAGR in bull markets will trail buy-and-hold. Hence the comparison is risk-adjusted.

## Expected sign
+1 for Sharpe/Calmar vs vol-matched B&H; **not** expected to beat unleveraged B&H in raw CAGR in a strong bull market.

## Signal (exact)
All inputs daily closes known at the close of day t (executed by the engine at the next bar open + delay):
* trend: `close_t / close_{t-L} - 1 > 0` (else weight 0)
* vol: `sigma_t` = std of last 30 daily simple returns (rows <= t) * sqrt(365)
* raw weight = `min(1, target_vol / sigma_t)` if trend else 0 (no leverage, no shorting)
* overlay: `cre.risk.apply_risk` with `RiskLimits` dd limits 10/20/30% -> scales 0.5/0.25/0 (0 = kill switch),
  `kill_cooldown_bars=30` (re-arm after 30 bars with the peak reset, so it cannot stay dead forever)
  using a frictionless causal shadow equity inside the signal.

## Parameter grid (3 x 3 = 9 configs, fixed; nothing added after seeing results)
* `L` (lookback days): 30, 90, 180
* `target_vol` (annualised): 0.4, 0.6, 0.8
Throttle limits fixed at 10/20/30% (not tuned). Rebalance band/other engine defaults unchanged.

## Assets / interval / data
BTC and ETH (Binance spot USDT, daily from hourly), interval 1d. SOL/XRP not used (shorter history, survivorship). Splits:
TRAIN to 2021-12-31, VALIDATION 2022-2023, TEST 2024-01-01..end (locked, one shot).
Simulated capital in the runner prereg: 100,000 NOK. Capitals 10k/50k/100k and drawdown-limit sensitivity (10/20/30% as
single-limit kill levels) are reported as DESCRIPTIVE sensitivity only, with the parameters fixed by the 100k TRAIN selection.
They never feed selection or the pass/fail verdict, and TEST sensitivity runs are done only if the primary TEST is reached.

## Selection rule on TRAIN
Maximise mean over BTC/ETH of net Sharpe (cost preset `firi`, tax on). Ties: first in grid order.

## Success criteria
VALIDATION (runner, preset `firi`, equal-weight mean over BTC/ETH): Sharpe >= 0.3, net CAGR >= 0, max drawdown <= 0.45,
round trips >= 4.
TEST (runner, preset `firi`): net CAGR > 0 and DSR >= 0.5 with n_trials counted from the registry for family `trend_vt`.
Additional human-read conditions for the final claim "supports the hypothesis", all on TEST, all required:
1. net CAGR > 0 under BOTH `firi` and `kraken_base` and still > 0 under `firi_stress` and `kraken_stress`, after tax;
2. strategy Sharpe > vol-matched B&H Sharpe AND max drawdown < buy-and-hold max drawdown (mean over assets);
3. strategy net CAGR >= cash (0) and strategy net CAGR >= vol-matched B&H net CAGR (mean over assets), point estimate;
4. paired block-bootstrap 95% CI of CAGR difference vs B&H is reported (it is expected to include/below 0 for raw CAGR; the claim
   is NOT about beating B&H raw return). The claim is risk-adjusted only.
If criteria 1-3 are not all met the verdict is NOT SUPPORTED.

## What falsifies it
* VALIDATION failure; or TEST net CAGR <= 0 after costs/tax on either venue preset; or Sharpe <= vol-matched B&H Sharpe on
  TEST; or DSR < 0.5; or the benefit disappears (net of tax) relative to vol-matched B&H on TEST.
* A "pass" resting on a single bull/bear episode is flagged as weak evidence regardless of criteria (single historical path).

## Machine-readable declaration
```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.3, "min_net_cagr": 0.0, "max_drawdown": 0.45, "min_round_trips": 4},
  "test_criteria": {"min_net_cagr": 0.0, "min_dsr": 0.5},
  "capital_nok": 100000
}
```
