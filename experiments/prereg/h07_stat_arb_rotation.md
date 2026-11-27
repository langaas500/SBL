# Pre-registration: h07_stat_arb_rotation - long-only ratio mean reversion of ETH/SOL/XRP versus BTC

Written BEFORE any h07 backtest or diagnostic was run (no h07 result has been seen; family `stat_arb` has no registry rows
yet). The only things looked at beforehand are code and data availability (first/last bar dates).

## Hypothesis
The log price ratio of an altcoin to BTC (ETH/BTC, SOL/BTC, XRP/BTC) is mean-reverting over horizons of weeks to a few months
(a cointegration-like relation, because alts and BTC share a common crypto-market factor). When the ratio is far BELOW its
rolling mean (the alt is "cheap" versus BTC), holding the alt until the ratio normalises earns a positive NET return, after
Firi / Kraken costs and 22% Norwegian tax on realised gains, versus (i) cash, (ii) buy-and-hold of the same alt and
(iii) a volatility-matched buy-and-hold of that alt. Expected sign: +1 (positive net Sharpe).

PRIOR, recorded openly: I expect FAILURE. Reasons: (a) the alt/BTC ratio has trended strongly down for long periods (ETH/BTC
2017-2018, 2022-2025; XRP, SOL idiosyncratic regimes), which is NOT mean reversion, and a "cheap" ratio often keeps getting
cheaper; (b) a long-only implementation cannot short the "rich" leg, so the market-neutral spread is NOT harvested: the
position carries full directional alt beta whenever it is on, and the pair edge (if any) is only a timing filter on beta;
(c) 0.70%/side Firi costs (0.40/0.80 Kraken) eat a sparse-trading rule's edge; (d) tax on realised gains hurts rotation relative
to buy-and-hold deferral; (e) SOL (from 2020-08) and XRP are survivors (survivorship bias flatters long histories of the
current top coins; ASSUMPTION about direction); (f) cointegration of crypto pairs is notoriously unstable across regimes.

## Economic rationale (ASSUMPTION, not established here)
Relative-value / liquidity rotation: capital flows between BTC (the reserve asset) and alts overshoot; arbitrageurs and
rebalancers pull the ratio back. In classic stat-arb the profit comes from the SPREAD (long cheap, short rich). Spot-only
accounts for a Norwegian retail investor cannot short, so this test is the honest long-only residue of the idea. The alt-leg
hold is flat (NOK cash) otherwise; the complement "hold BTC when the alt is rich" is NOT backtested by the runner (the engine is
single asset, long/flat) - it is reported only as a DESCRIPTIVE, pre-tax approximation in the sensitivity section.

## Assets / interval
Assets: ETH, SOL, XRP (the alt leg; Binance spot USDT daily bars resampled from hourly, proxy for NOK venues). Partner leg: BTC,
always loaded inside the signal and aligned to the alt's own index (only partner rows with timestamp <= t are used at t).
Interval: 1d. Equal-weight mean across the three assets for selection and criteria (the runner skips an asset whose backtest
cannot run in a split; SOL has no data before 2020-08-11, so TRAIN for SOL is ~17 months: declared limitation).
BTC itself is not an alt leg. 4h/1h bars are not tested.

## Signal (long/flat weight in {0,1}, decided at close of bar t, executed at next open; rows <= t only)
x_t = ln(P_alt,t) - beta_t * ln(P_btc,t). All rules start flat.
* `ratio`: beta = 1 (pure log ratio). z_t = (x_t - mean_n(x)) / std_n(x) (rolling window n bars, ddof=1).
* `coint`: beta_t = rolling OLS slope of ln(alt) on ln(BTC) over the trailing L = 4n bars (with intercept, window includes t);
  x_t as above; z_t over window n; entry additionally requires the spread's AR(1) half-life, estimated on the trailing L bars
  of x (slope phi of x_t on x_{t-1}, with intercept; HL = -ln 2 / ln phi if 0 < phi < 1 else NaN = no entry), to satisfy HL <= 2n.
  (This is the "half-life / cointegration-stability gate".) Note: x_t uses the current beta_t, so the in-window history of x is
  recomputed each bar with the current beta; the z-score window is the rolling statistic of that same series.
* Entry (when flat): z_t < -k. Exit (when long): z_t >= 0. No stop, no time stop, no sizing beyond 0/1, no short leg.
Any addition after seeing results is a new trial (amendment file + counted).

## Parameter grid (fixed now; no additions after seeing results)
mode in {ratio, coint}; n in {20, 60, 120} bars (days); k in {1, 2}. -> 12 configs per asset, 36 asset-runs on TRAIN
(each distinct hyp+params counts as a trial for family `stat_arb`: 12 trials, plus any amendments).

## Selection rule on TRAIN (start..2021-12-31)
Single config (same params for every asset) maximising the mean-across-assets net Sharpe at cost preset `firi`, tax enabled
(22%, FIFO, loss carry-forward), capital 100,000 NOK, market orders. Ties -> first in grid order. No manual override.

## Validation (2022-01-01..2023-12-31) success criteria - ALL must hold (mean over ETH/SOL/XRP, preset `firi`, after tax)
* net Sharpe >= 0.5
* net CAGR >= 0.04 (deposit hurdle, ASSUMPTION)
* net CAGR minus buy-and-hold (of the same alt) net CAGR >= 0
* max drawdown <= 0.40
* round trips (mean per asset) >= 8 (sparse daily rotation; fewer cannot support a conclusion)

## TEST (2024-01-01..end), run ONCE, only if validation passes
Runner criteria: mean net CAGR > 0.04 (preset `firi`) and DSR >= 0.95 (n_trials from the registry, family `stat_arb`).
Additional pre-declared conditions for the label "profitable after costs and tax" (from the single runner output): (a) net CAGR
> 0.04 also under `kraken_base`; (b) net CAGR >= vol-matched buy-and-hold net CAGR under both `firi` and `kraken_base`; (c)
stress presets reported, not pass/fail; (d) "adds value vs buy-and-hold" only if the lower paired block-bootstrap CI bound of
the Sharpe difference vs buy-and-hold is > 0. Absent (a)-(b): NO_PROFITABLE_STRATEGY.

## Capital and risk sensitivity (DESCRIPTIVE ONLY: no selection, never changes the verdict)
Chosen config, TRAIN and VALIDATION (TEST only if the runner already ran it): capital 10k / 50k / 100k NOK; drawdown-throttle
overlay 10/20/30% (`cre.risk`); presets firi / kraken_base / kraken_10k; full-grid gross (zero cost, no tax) versus net
medians; cost-free ceiling.

## Cointegration / half-life diagnostics (DESCRIPTIVE ONLY, TRAIN and VALIDATION data only; never used for selection)
Per pair: Engle-Granger two-step (OLS ln alt on ln BTC, ADF(1 lag, constant) t-stat of residual, critical value -3.34 at 5%,
MacKinnon-style approximation for 2 variables, ASSUMPTION), AR(1) half-life of the residual and of ln-ratio, computed (i) on the
full TRAIN, (ii) on the full VALIDATION, (iii) on rolling 365-day windows stepped 90 days: the fraction of windows with EG
t < -3.34 and the dispersion of half-life and beta. TEST-period diagnostics only if the runner reached TEST.
Also: the DESCRIPTIVE pre-tax "alt-or-BTC" rotation (hold the alt when long signal, else hold BTC, switching costs of firi
applied to turnover) versus BTC buy-and-hold.

## What would falsify the hypothesis
Any of: validation criteria fail (TEST untouched; verdict NO_PROFITABLE_STRATEGY); TEST net CAGR <= 0.04 under Firi or Kraken
base; DSR < 0.95; lagging vol-matched buy-and-hold; EG tests rejecting no-cointegration in few rolling windows (unstable relation);
half-life dispersing wildly across windows; profit at one grid point surrounded by losing neighbours; edge vanishing under
stress costs. Negative results are accepted and reported as such.

## Caveats declared in advance
Single historical path; researcher knows broad BTC/ETH history so no sample is pristine OOS (ASSUMPTION); correlated grid variants;
iid-based DSR/bootstrap are optimistic under volatility clustering; Binance USDT proxy; SOL/XRP survivorship; per-asset backtests
(tax and capital are per asset, equal-weight mean not a joint portfolio); long-only means directional beta dominates the result.

## Machine-readable declaration

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 8},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
