# Pre-registration: h11_funding_basis_carry_always_on

Written BEFORE any further look at data beyond the exploration already logged (see "Declared prior exploration"). Status of the idea:
RESEARCH ONLY, not tradable for Norwegian retail (no regulated, retail-accessible short-perp venue is verified), therefore the TEST split
(2024-01-01+) is NOT used for this hypothesis. The own carry backtester `cre/hypotheses/h11_funding_basis_carry_always_on.py` is outside
the long/flat engine; `cre/runner.py` is not invoked for TEST (it cannot model a short leg and would be misleading).

## Declared prior exploration (honest trial accounting)
Before this prereg the task text reports an exploration on pre-2024 rows only: always-on carry on BTC and ETH (TRAIN 2020-21 and
VALIDATION 2022-23) and filtered variants with funding thresholds 0 / 5 / 10 % APR (all worse than always-on). Those candidates
(4 variants x 2 assets, 2 splits) are logged retroactively in `experiments/registry.jsonl` as family `explore`
(hypothesis id `h11_funding_basis_carry_always_on`, params `{"explore_threshold_apr": ...}`), with no metrics beyond what the task
text states, so that the Deflated Sharpe sees them. (EMPIRICAL, as reported: VAL BTC 3.4% / ETH 0.6% pre-tax net on capital, i.e. around
Norwegian cash after tax. I therefore expect this prereg to FAIL its validation criteria; a null result is a valid result.)

## Hypothesis
Holding long spot + short USDT-margined perpetual (1x, equal units, delta-neutral), continuously with no timing filter, earns a
structural yield (funding paid by leveraged longs to shorts, plus basis noise) that, per calendar year and after costs and Norwegian
tax, beats Norwegian cash and vol-matched buy-and-hold, with a very small drawdown.

## Economic rationale (ASSUMPTION)
Leveraged longs pay the 0.01%/8h baseline funding; arbitrage capital is limited and regime-dependent (large in 2021, near cash in
2022-23). The return is not a directional bet; it is a hedge relative to a B&H drawdown. Counter-forces: yield compression when
capital arrives, negative funding episodes, exchange/margin/counterparty tail risk (not modelled: FTX-type events), costs and 22% tax.

## Data (offline, already on disk; all rows used are < 2024-01-01)
* Spot: Binance spot BTCUSDT/ETHUSDT 1h -> daily OHLC (`cre.data.load_ohlcv`), open-time stamped.
* Perp: `data/derivatives/binance_um_klines_1d/{BTC,ETH}USDT.parquet` (daily OHLC, open-time stamped), perp funding
  `data/derivatives/binance_um_funding/{BTC,ETH}USDT.parquet` (8h events, ms jitter rounded to the second).
* Cash benchmark: FRED `IRSTCI01NOM156N` (Norway interbank immediate rate, monthly) as the NOK risk-free proxy (generous vs. retail
  deposit). Tax on cash interest 22 % is applied to the benchmark. The BIS raw Norges Bank file looks offset by ~+1pp vs known policy
  rates and is not used (flagged).
* Data-quality filters: drop duplicate timestamps; require spot and perp daily bars on the same date; flag (not fill) gaps.
* Publication lags: funding is realised P&L at its settlement timestamp (no lag needed; it is not a signal). Decisions (rebalance
  flags) use only information at the close of day t and are executed at the open of day t+1 (spot open, perp open); there is no
  forecasting signal at all (always-on). FX: results are in USD(T); NOK translation is only a descriptive sensitivity (merging-principle
  tax on FX is NOT modelled; flagged).

## Model (exact)
State per asset: q units of spot long and q units of perp short, margin account m (USDT), margin fraction mf (margin = mf x notional).
Daily: overnight and intraday variation margin on the short leg is credited/debited to m; funding events (per 8h) credit
q x perp_open x rate to m (negative rate = paid). Day-0: all capital C converted: q = C / (S_open + mf x P_open) with costs.
Rebalance flag at close t when m / (q x P_close) < 0.6 x mf or > 1.4 x mf; executed at open t+1 by resizing BOTH legs to
q* = E / (S_open + mf x P_open) (selling/buying spot and perp). Liquidation test at the daily high with maintenance margin 1 % of
notional; any liquidation event invalidates the config. Tax: spot lots in `cre.tax.TaxLedger` (FIFO, carry-forward losses, 22%),
perp P&L and funding added to the year's realised result as marked at each calendar year end (ASSUMPTION: variation margin treated as
realised each year; conservative on timing), tax for year Y debited on the first day of Y+1; latent tax on liquidation at the end of the
window (as in `cre`). Costs: spot leg = preset taker fee + half spread + slippage + fx_bps (+ one-off withdraw); perp leg = 0.05% taker fee
+ 2 bps slippage per traded notional (ASSUMPTION, Binance/Kraken Futures-like), no impact (position small relative to volume).
Limit-order savings are NOT assumed.

## Parameter grid (fixed, 2 configs)
`mf` in {1.0, 0.5} (1x and 2x on the short leg). Rebalance band 0.6/1.4 and everything else fixed. No other parameter is searched.

## Assets / splits
BTC, ETH. TRAIN = 2020-01-01..2021-12-31 (perp data starts 2020-01; only ~2 years), VALIDATION = 2022-01-01..2023-12-31.
TEST: NOT RUN (research only). Report PER CALENDAR YEAR, not pooled Sharpe.

## Selection rule on TRAIN
Maximise the mean over BTC/ETH of after-tax net CAGR under the Firi preset, among configs with zero liquidations and max drawdown
<= 10 %. Ties: first in grid order.

## Declared validation success criteria (VALIDATION, mean over BTC/ETH unless stated; ALL must hold under BOTH Firi and Kraken-base spot-leg costs, after Norwegian tax)
1. After-tax net CAGR >= after-tax NOK cash CAGR + 1.0 percentage point (cash taxed at 22 %).
2. After-tax net CAGR >= vol-matched buy-and-hold net CAGR (constant weight w = vol_strategy / vol_BH, rest in cash, same costs/tax),
   and > plain buy-and-hold only if that is not negative (B&H reported for context; the strategy is a hedge, not expected to beat B&H in bulls).
3. Sharpe of daily excess returns over cash >= 1.0.
4. Per-calendar-year after-tax net return > 0 for each year 2022 and 2023 and for each asset.
5. Max drawdown <= 5 % (daily marked). Zero liquidation events.
6. Deflated Sharpe (excess returns) >= 0.5 with n_trials = total number of distinct (hypothesis, params) runs in the whole registry
   at run time (all families, incl. all exploration trials) + this grid; cross-trial SR variance by the library fallback 1/(n-1).
Falsification: any criterion failing under either preset => NOT SUPPORTED; verdict `NO_PROFITABLE_STRATEGY` or, if criteria pass,
`research_only` (never `profitable`) because TEST is not run and the short perp is not tradable by Norwegian retail.

## Machine-readable declaration
```json
{
  "selection_metric": "net_cagr",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 1.0, "min_net_cagr": 0.0, "min_excess_cagr_vs_bh": -1.0, "max_drawdown": 0.05},
  "test_criteria": {"min_net_cagr": 0.0, "min_dsr": 0.5},
  "capital_nok": 100000,
  "tax": {"rate": 0.22, "method": "FIFO", "loss_mode": "carry_forward"}
}
```
(JSON thresholds are the generic ones the schema allows; the binding criteria are the numbered list above, relative to cash.
`min_excess_cagr_vs_bh` is set to -1 on purpose: the B&H comparison is handled by criterion 2.)
