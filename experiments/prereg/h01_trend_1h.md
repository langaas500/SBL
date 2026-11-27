# Pre-registration: h01_trend_1h (hourly bars) - trend/momentum on BTC/ETH
Same hypothesis, rationale, families, selection, criteria text as `h01_trend.md` (that file's text applies in full; hourly grid below).

## Hypothesis
Long/flat trend-following (time-series momentum) on BTC and ETH spot earns a positive NET edge (after Firi/Kraken costs and
Norwegian 22% tax on realised gains) relative to cash, and adds value relative to a volatility-matched buy-and-hold.

## Economic rationale (ASSUMPTION, not established here)
Crypto returns are driven by slow-moving retail/institutional flows, attention and leverage cycles that may create positive
autocorrelation at weeks-to-months horizons; trend rules also cut exposure in prolonged drawdowns (convex payoff vs. B&H),
so they may improve risk-adjusted return even if they do not raise CAGR in a bull market. Expected sign: +1 (positive net
Sharpe, lower max drawdown than B&H; CAGR NOT expected to beat B&H in a strongly rising sample). Costs: Firi 0.70% per side plus
spread/slippage make fast variants (hourly) very likely net-negative; I record that prior openly but impose no frequency cap.

## Signal families (all long/flat, target weight in [0,1], decided at close of bar t, executed by the engine at next open)
Let n = "slow" window in BARS and f = n//4 the fast window.
* `sma`  : 1 if SMA(close,f) > SMA(close,n) else 0.
* `ema`  : 1 if EMA(close,span=f) > EMA(close,span=n) else 0.
* `donchian` : stateful breakout. Enter (1) when close > highest high of the previous n bars; exit (0) when close < lowest low
  of the previous n//2 bars; otherwise hold the previous state. Start flat.
* `ewmac` : f_t = (EMA_f - EMA_n)/(close * sigma_t) with sigma_t = EWM std of bar returns (span = 32 days worth of bars);
  weight = clip(f_t/2, 0, 1) * min(1, 0.5/(sigma_t*sqrt(bars_per_year))) (fixed 50% annualised vol target, not in the grid).
All use only rows <= t (unit-tested incl. a look-ahead test; the runner also enforces causality).

## Parameter grid (fixed now; small round numbers; no additions after seeing results)
* `model` in {sma, ema, donchian, ewmac}
* Daily prereg (`h01_trend`, interval 1d): `n` in {10, 20, 50, 100, 200} days  -> 20 configs (n=10 fast ... n=200 slow)
* Hourly prereg (`h01_trend_1h`, interval 1h): `n` in {24, 72, 240, 720, 2160} hours (1d,3d,10d,30d,90d) -> 20 configs
* 4h bars are NOT tested (the engine/loader supports only 1d and 1h); this is a declared limitation, not a finding.
Assets: BTC and ETH (Binance spot USDT proxy, from cached Binance data). The runner aggregates as the equal-weight mean across
the two assets. Both preregs share family `trend`, so every grid point of both counts toward the Deflated-Sharpe trial count
(40 trials, plus any amendments). Run order: daily first, then hourly.

## Selection rule on TRAIN (start..2021-12-31)
Pick the single config (same params for both assets) maximising the mean-across-assets net Sharpe, at cost preset `firi`
(the more expensive venue), with Norwegian tax enabled (22%, FIFO, loss carry-forward), capital 100,000 NOK. Ties -> first in grid
order. No other selection or manual override. The chosen config is carried unchanged to VALIDATION and TEST.

## Validation (2022-01-01..2023-12-31) success criteria, all must hold (mean across BTC/ETH, preset `firi`, after tax)
Net Sharpe >= 0.5; net CAGR >= 0.04 (a NOK cash/deposit hurdle, ASSUMPTION ~4%); net CAGR minus buy-and-hold net CAGR >= 0
(i.e. beat B&H in a window containing the 2022 bear market); max drawdown <= 0.40; round trips >= MIN_RT (avg per asset).

## TEST (2024-01-01..end), run ONCE only if validation passes
Runner criteria: net CAGR (mean over assets, preset `firi`) > 0.04 and DSR >= 0.95 (n_trials from the registry).
Additional pre-declared conditions for the headline "profitable after costs and tax" label (checked from the runner output, no
re-run): (a) net CAGR > 0.04 also under preset `kraken_base` (so profitable on BOTH Firi and Kraken costs); (b) net CAGR >= the
vol-matched buy-and-hold net CAGR (mean over assets) under both presets; (c) the stress presets (`firi_stress`,
`kraken_stress`) are reported but are not pass/fail; (d) paired block-bootstrap CI vs buy-and-hold is reported; it is NOT
required that the CI excludes zero (trend is not expected to beat B&H CAGR in a bull sample) but the claim "adds value vs
buy-and-hold" is made only if the lower CI bound of the Sharpe difference is > 0. Otherwise the verdict is NO_PROFITABLE_STRATEGY
(or "profitable in absolute terms but not shown to add value", stated verbatim).

## Capital and risk sensitivity (descriptive only; no selection, no TEST re-run)
Primary capital 100,000 NOK. For the chosen config and for the full grid, on TRAIN and VALIDATION only, I also report
10,000 / 50,000 NOK and the drawdown-throttle overlay (10/20/30% limits via `cre.risk`). If the test stage runs, the same
chosen config is replayed on TEST at 10k/50k and with the overlay purely descriptively (same fixed prereg, no new selection);
these replays cannot change the verdict.

## What would falsify the hypothesis
Any of: validation criteria fail (TEST untouched, verdict NO_PROFITABLE_STRATEGY); net CAGR <= 0.04 on TEST under Firi or Kraken
base costs; DSR < 0.95; underperforming the vol-matched B&H; the profit existing only for one grid point surrounded by
unprofitable neighbours (reported as fragile); the edge vanishing under stress costs. Negative results are accepted.

## Caveats declared in advance
Single historical path; the researcher knows the broad BTC price history (2022 bear, 2024-25 bull), so no sample is a pristine
OOS (ASSUMPTION); grid has 20 correlated variants per interval (trial count over-counts independent bets, DSR is conservative-ish
but iid-based DSR/bootstrap is optimistic under volatility clustering); Binance USDT prices are a proxy for NOK venues.

## Machine-readable declaration (hourly; MIN_RT = 10)

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 10},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
