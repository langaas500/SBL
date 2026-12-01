# Pre-registration: h_intraday_turn_of_month_btc_eth - turn-of-month calendar window, BTC/ETH spot, long/flat

Written BEFORE any further look at this rule (the only prior look is the exploration summary below, pre-2024 data only). No backtest
of this hypothesis through the runner has been run at the time of writing. The name says "intraday" but the rule is DAILY
frequency (declared); the family label `explore` is used so the Deflated-Sharpe trial count includes every exploration trial.

## Hypothesis
Holding BTC/ETH spot only during the last 3 calendar days of each month (enter at the open of day D-2, exit at the open of the
first day of the next month, i.e. at month end), flat (NOK cash) otherwise, earns a positive NET Sharpe after Firi/Kraken costs and
22% Norwegian tax, and beats buy-and-hold, cash and vol-matched buy-and-hold. Expected sign: +1.

PRIOR (declared honestly): I expect FAILURE. Gross effect seen in exploration is ~77 bps/month (BTC) and ~94-211 bps (ETH) versus a
round trip of ~140 bps on Firi (0.70%/side, before spread/slippage) and ~100-180 bps on Kraken-type presets, plus 22% tax on gains.
The test is run mainly to close the question with one honest, single-parameter test.

## Rationale (ASSUMPTION)
Pension/salary inflows, fund rebalancing and window dressing give turn-of-month effects in equities; some crypto flow patterns
may mirror it. Not established for crypto.

## Exploration evidence already seen (EMPIRICAL, pre-2024 only; counted as trials in the registry)
BTC month-block mean TRAIN +78 bps t=1.09 (n=48), VAL +77 bps t=1.07 (n=24); ETH TRAIN +211 bps t=2.40, VAL +94 bps t=1.04. About 170
looks were taken in exploration, so none is significant after multiple-testing adjustment. Window sensitivity (last-2d negative in
VAL) is a red flag. The window of 3 was fixed from this exploration, which is itself a selection effect (declared).

## Exact parameter grid (single point, no tuning)
`window` in {3} (last 3 calendar days of the month, bars D-2, D-1, D held; position target 1 on signal days D-3, D-2, D-1, 0 on D).
Not tested, and any addition after seeing results is a new trial: window 2/4, first-days-of-month windows, ETH-only, SOL/XRP, short.
Signal depends only on the calendar (date of the bar and days-in-month), never on prices; it uses no price data, so no publication lag.
Execution: signal at close of bar t -> market order at open of t+1 (engine convention).

## Assets
BTC and ETH, Binance spot USDT daily proxy, equal-weight mean across assets for criteria (runner convention); per-asset reported.

## Selection rule on TRAIN
Grid has one point, so the selection is trivial (window=3). TRAIN is reported but cannot select anything.

## Validation (2022-01-01..2023-12-31) success criteria - ALL must hold
Runner gate (preset `firi`, tax on, capital 100,000 NOK, mean over BTC/ETH): net Sharpe >= 0.5; net CAGR >= 0.04; net CAGR minus
B&H net CAGR >= 0; max drawdown <= 0.40; mean round trips >= 15.
Supplementary conditions, computed by a validation-only script (no TEST access) and REQUIRED before TEST is released:
(a) the same net CAGR >= 0.04 and Sharpe >= 0.5 under `kraken_base`; (b) net CAGR >= vol-matched B&H net CAGR AND > cash (0) under
both presets; (c) paired block-bootstrap lower CI bound for the CAGR/Sharpe difference vs B&H need not pass in validation but is reported.
If the supplementary conditions fail while the runner gate passes, TEST is NOT run (the runner is then not invoked) and status is not_profitable.

## TEST (2024-01-01..end): once, only if all validation conditions pass
Runner criteria: net CAGR > 0.04 under `firi`, DSR >= 0.95 using n_trials of family `explore` from the registry (honest total including
exploration trials). Label "profitable after costs and tax" additionally requires (a) net CAGR > 0.04 under `kraken_base`; (b) net CAGR >=
vol-matched B&H and > cash under both; (c) lower 95% block-bootstrap bound of the CAGR difference vs B&H > 0 for any claim of "adds value".

## Falsification
Any criterion above fails -> NO_PROFITABLE_STRATEGY. Expected mechanical reasons: ~12 round trips/year x >=1.4% cost exceeds ~1% gross;
tax drag on realised gains each year; vol-matched B&H (exposure ~10% of time) is a tough benchmark only on risk-adjusted terms.
Null result is accepted.

## Caveats
Single historical path; window chosen after seeing pre-2024 data; calendar effects are the classic data-mining category; PSR/DSR iid-based
and optimistic; Binance USDT is a proxy for NOK venues; cash earns 0.

## Machine-readable declaration

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 15},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
