# Pre-registration: h03_mean_reversion (daily bars) - short-horizon mean reversion on BTC/ETH

Written BEFORE any h03 backtest was run (no h03 result has been looked at; family `mean_reversion` has no registry rows yet).
Companion files that share this text in full and only change the grid/interval: `h03_mean_reversion_1h.md` (hourly bars) and
`h03_intraday_momrev.md` (hourly momentum-vs-reversal, fixed-hold). All three share family `mean_reversion`, so all 64 grid
points count toward the Deflated-Sharpe trial count (24 + 24 + 16, plus any amendments).

## Hypothesis
After a short-horizon oversold excursion (price far below its recent mean, low RSI), BTC and ETH spot tend to revert toward
the mean over the next days/hours, so a long/flat rule that buys the dip and sells at the mean earns a positive NET edge (after
Firi / Kraken costs and 22% Norwegian tax on realised gains) versus cash and versus a volatility-matched buy-and-hold.
Expected sign: +1 (positive net Sharpe). I record the PRIOR openly: I expect failure, because (a) crypto trends strongly
at weeks-months horizons (an oversold dip often continues), (b) Firi 0.70%/side and spreads consume most small reversion moves,
(c) the long/flat constraint removes the short leg that classic reversion exploits, (d) tax is paid on realised gains each year
which hurts high-turnover strategies relative to buy-and-hold deferral.

## Economic rationale (ASSUMPTION, not established here)
Liquidity-provision / inventory-risk compensation: forced sellers, liquidation cascades and retail panic push price temporarily
below fair value; patient capital that buys is paid for providing liquidity (short-term reversal premium documented in equities
and, with mixed evidence, in crypto). Published crypto intraday research (e.g. Wen et al. 2022 on intraday momentum/reversal in
crypto; Zarattini/Aziz-style intraday momentum work; my recollection, NOT re-verified here, ASSUMPTION) reports both
continuation and reversal depending on volatility/volume regime; hence the companion `h03_intraday_momrev` tests both signs.

## Signal families (long/flat, target weight in {0,1}, decided at close of bar t, executed by the engine at next open)
All stateful rules start flat. All use only rows <= t (rolling/ewm windows only). n = lookback in BARS, k = threshold.
* `rsi`      : Wilder RSI(n) of close (EWM alpha=1/n, adjust=False). Enter when RSI < 40 - 10k (k=1 -> 30, k=2 -> 20); exit when RSI > 50.
* `zscore`   : z = (ln c - mean_n(ln c)) / std_n(ln c) (rolling, ddof=1). Enter when z < -k; exit when z >= 0.
* `bollinger`: bands mean_n(c) -/+ k * std_n(c) (ddof=1) on the price level. Enter when close < lower band; exit when close > UPPER band.
* `ou`       : Ornstein-Uhlenbeck filter. On x = ln c over a rolling window of L = 8n bars, phi = OLS slope of x_t on x_{t-1} (with
  intercept). If 0 < phi < 1 the half-life is HL = -ln 2 / ln phi (bars). Enter when z(n) < -k AND HL <= 2n; exit when z(n) >= 0
  (no HL condition on exit). Otherwise flat.
No stop-loss, no time stop, no position sizing beyond 0/1 (declared; adding any after seeing results would be a new trial).

## Parameter grid (fixed now; small round numbers; no additions after seeing results)
* `model` in {rsi, zscore, bollinger, ou}; `k` in {1, 2}.
* Daily (`h03_mean_reversion`, 1d): `n` in {5, 10, 20} days -> 4 x 3 x 2 = 24 configs.
* Hourly (`h03_mean_reversion_1h`, 1h): `n` in {24, 72, 168} hours (1d, 3d, 7d) -> 24 configs.
* Intraday momentum/reversal (`h03_intraday_momrev`, 1h): `model` in {mom, rev}, lookback `n` in {4, 24} h, `k` in {1, 2},
  hold `hold` in {4, 24} h -> 16 configs. Trigger: r_n = c_t/c_{t-n} - 1 and sigma_n = sqrt(n) * rolling std of 1h log returns over
  the previous 720 h (including t); `mom` triggers when r_n > k*sigma_n, `rev` when r_n < -k*sigma_n. Position = 1 for `hold`
  bars after (and including the decision at) a trigger bar (re-triggers extend). Long-only: the short side of intraday
  momentum/reversal is NOT tested (declared limitation).
Assets: BTC and ETH (Binance spot USDT proxy, cached). Equal-weight mean across the two assets for selection and criteria.
Not tested: 4h/15m bars (engine supports 1d/1h only), SOL/XRP (not pre-registered; survivorship note), limit-order entries inside
the runner (the runner executes market orders only) - see sensitivity section.

## Selection rule on TRAIN (start..2021-12-31)
Pick the single config (same params for both assets) maximising the mean-across-assets net Sharpe at cost preset `firi`
(the more expensive venue), Norwegian tax enabled (22%, FIFO, loss carry-forward), capital 100,000 NOK, market orders.
Ties -> first in grid order. No manual override. The chosen config is carried unchanged to VALIDATION and TEST.

## Validation (2022-01-01..2023-12-31) success criteria - ALL must hold (mean over BTC/ETH, preset `firi`, after tax)
* net Sharpe >= 0.5
* net CAGR >= 0.04 (NOK deposit hurdle, ASSUMPTION ~4%)
* net CAGR minus buy-and-hold net CAGR >= 0
* max drawdown <= 0.40
* round trips (mean per asset) >= 15 (daily) / 30 (hourly and intraday companions); fewer trades cannot support a conclusion.

## TEST (2024-01-01..end), run ONCE per hypothesis, only if validation passes
Runner criteria: net CAGR (mean over assets, preset `firi`) > 0.04 and DSR >= 0.95 (n_trials from the registry = grid sizes
across the family so far).
Additional pre-declared conditions for the label "profitable after costs and tax" (read from the single runner output, no re-run):
(a) net CAGR > 0.04 also under `kraken_base`; (b) net CAGR >= vol-matched buy-and-hold net CAGR (mean over assets) under both
`firi` and `kraken_base`; (c) stress presets reported, not pass/fail; (d) the claim "adds value vs buy-and-hold" is made only
if the lower paired block-bootstrap CI bound of the Sharpe difference vs buy-and-hold is > 0. Absent (a)-(b) the verdict is
NO_PROFITABLE_STRATEGY (or "profitable in absolute terms but not shown to add value", stated verbatim).

## Capital and risk sensitivity (DESCRIPTIVE ONLY: no selection, never changes the verdict)
For the chosen config and for the full grid on TRAIN and VALIDATION (and on TEST only if the runner already ran TEST, replaying
the same chosen config): capital 10,000 / 50,000 / 100,000 NOK; drawdown-throttle overlay 10/20/30% (`cre.risk`); cost presets
firi / kraken_base / kraken_10k; and LIMIT-order entries/exits (maker fee, `limit_offset_bps` in {0, 10}, preset fill
probability 0.7 and partial fills) because mean-reversion is the natural use case for passive orders. Limit-order results are
reported as a descriptive upper bound of what passive execution could do (the fill model ignores adverse selection beyond the
fill probability - ASSUMPTION - so they are optimistic: filled limit buys in a falling market are systematically the bad ones).
Nothing from this section may be used to choose or re-choose a config.

## What would falsify the hypothesis
Any of: validation criteria fail (TEST untouched, verdict NO_PROFITABLE_STRATEGY); net CAGR <= 0.04 on TEST under Firi or
Kraken base; DSR < 0.95; underperforming vol-matched buy-and-hold; profit at one grid point surrounded by unprofitable
neighbours (fragile); edge vanishing under stress costs; for the intraday companion, no config of either sign beating costs.
Negative results are accepted and will be reported as such.

## Caveats declared in advance
Single historical path; the researcher knows the broad BTC history, so no sample is a pristine OOS (ASSUMPTION); correlated
grid variants (trial count over-counts independent bets); iid-based DSR/bootstrap are optimistic under volatility clustering;
Binance USDT prices are a proxy for NOK venues; no intrabar paths so limit fill is approximated by bar range; hourly bars
mean up to ~100s of trades, where cost assumptions dominate.

## Machine-readable declaration (daily; MIN_RT = 15)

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
