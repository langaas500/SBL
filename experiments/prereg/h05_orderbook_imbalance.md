# Pre-registration: h05_orderbook_imbalance (order-book imbalance; executed as a taker-flow-imbalance PROXY)

Written BEFORE any h05 backtest or any look at taker-volume data. Family `orderflow` has no registry rows yet (16 grid points will
count toward its Deflated-Sharpe trial count, plus amendments). I have not looked at any h05 outcome.

## Part A - data feasibility (what was checked, fixed here; not a trading result)
The hypothesis is about the LIMIT ORDER BOOK. Whether historical L2/L1 book data is obtainable was probed with plain public,
keyless HTTP requests through the session proxy (probe date: 2026-11-27). Observations (EMPIRICAL, status codes only, before any
modelling):
* Binance SPOT archive (data.binance.vision, `spot/daily/bookTicker/...`): HTTP 404 -> no historical spot book data. Spot archive
  offers klines/trades/aggTrades only.
* Binance USD-M FUTURES archive (not spot): `futures/um/daily/bookDepth` returned HTTP 404 for 2022-12-31 and 2020-06-01 and
  HTTP 200 from 2023-01-01 onward (cumulative depth at +-1..5 % from mid, ~30 s snapshots); `bookTicker` HTTP 200 for 2024-01-15.
  So futures book data begins 2023-01-01, a different instrument/venue than the Firi/Kraken spot markets.
* Live REST/WS depth (`data-api.binance.vision`, public market-data host): reachable (HTTP 200) but gives only the present.
* Conclusion (ASSUMPTION to be restated in results): historical L2/L1 SPOT order-book data covering the pre-registered
  TRAIN period (start..2021-12-31) is NOT obtainable; futures `bookDepth` covers only 2023-01-01+, i.e. no TRAIN period and a
  single year of VALIDATION under the fixed split rules. A pre-registered TRAIN->VALIDATION->TEST test of true book imbalance is
  therefore DATA-BLOCKED. Deliverables: this feasibility statement + a forward collector design/script (read-only public
  websocket/REST, run only for a short smoke test) + the proxy test below. No book-based edge claim is made.

## Part B - hypothesis tested with the proxy
### Hypothesis
Net aggressive (taker) buying versus selling pressure, i.e. signed-volume imbalance, which is the realised footprint of order-book
imbalance (book imbalance predicts who will cross the spread), predicts the direction of the next hours' return of BTC/ETH spot.
A long/flat rule that is long after unusually strong net taker buying earns a positive NET edge (after Firi/Kraken costs and 22 %
Norwegian tax on realised gains) versus cash and versus a volatility-matched buy-and-hold.
Expected sign: +1 for model `flow` (continuation). I record the PRIOR openly: I expect failure, because (a) the documented
predictive power of order-flow/book imbalance (Cont-Kukanov-Stoikov 2014 on equities; crypto LOB papers; my recollection, NOT
re-verified, ASSUMPTION) is at sub-second to minute horizons and is mostly contemporaneous with price, (b) at 1-hour bars the
effect, if any, is a few bp while Firi costs 0.70 % per side, (c) bar-level taker ratio is a coarse, public, widely used proxy
and carries no information about resting (non-executed) liquidity, which is exactly what book imbalance measures, (d) tax on
high-turnover gains hurts versus buy-and-hold deferral. Model `contra` (long after unusually strong net SELLING) is included as the
two-sided alternative (exhaustion / liquidity-provision view); the selection rule simply picks the better TRAIN Sharpe of either sign.

### Signal definition (all causal; value at bar t uses rows <= t only)
Hourly Binance spot bars (BTCUSDT, ETHUSDT). `vol` = base volume, `tb` = taker-buy base volume (kline column 9).
* delta_t = 2*tb_t - vol_t (net signed volume, base units).
* OFI_n(t) = sum_{i=t-n+1..t} delta_i / sum_{i=t-n+1..t} vol_i  in [-1, 1].
* z(t) = (OFI_n(t) - mean720(OFI_n)) / std720(OFI_n) with rolling mean/std (ddof=1) over the last 720 bars including t.
* Trigger: model `flow`: z > k;  model `contra`: z < -k.
* Position = 1.0 for `hold` bars starting at the decision bar (executed from the next open by the engine), re-triggers extend
  the hold; otherwise 0. NaN (warm-up) -> 0. No stop-loss, no sizing beyond {0,1} (adding any after results = new trial).

### Parameter grid (fixed now; no additions after seeing results)
* model in {flow, contra}; n in {6, 24} hours; k in {0, 1}; hold in {6, 24} hours. 2*2*2*2 = 16 configs. Interval 1h.
* Assets: BTC, ETH (Binance spot USDT proxy). Equal-weight mean across assets for selection and criteria. SOL/XRP not tested.

### Selection rule on TRAIN (start..2021-12-31)
Single config (same for both assets) maximising mean-across-assets net Sharpe at cost preset `firi`, tax enabled (22 %, FIFO,
loss carry-forward), capital 100,000 NOK, market orders. Ties -> first in grid order. No manual override.

### Validation (2022-01-01..2023-12-31) success criteria - ALL must hold (mean over BTC/ETH, preset `firi`, after tax)
net Sharpe >= 0.5; net CAGR >= 0.04 (NOK deposit hurdle, ASSUMPTION); net CAGR minus buy-and-hold net CAGR >= 0; max drawdown
<= 0.40; round trips (mean per asset) >= 30.

### TEST (2024-01-01..end), once, only if validation passes
Runner criteria: net CAGR (mean over assets, preset `firi`) >= 0.04 and DSR >= 0.95 (n_trials from the registry).
Additional pre-declared conditions for the label "profitable after costs and tax" (from the single runner output, no re-run):
(a) net CAGR > 0.04 also under `kraken_base`; (b) net CAGR >= vol-matched buy-and-hold net CAGR under both `firi` and
`kraken_base`; (c) stress presets reported, not pass/fail; (d) "adds value vs buy-and-hold" only if the lower paired
block-bootstrap CI bound of the Sharpe difference vs buy-and-hold is > 0. Absent (a)-(b): NO_PROFITABLE_STRATEGY.

### Capital and risk sensitivity (DESCRIPTIVE ONLY, never selects or changes a verdict)
Chosen config on VALIDATION (and TEST only if the runner already ran it): capital 10,000 / 50,000 / 100,000 NOK; drawdown
overlay 10/20/30 % (`cre.risk`); presets firi / kraken_base / kraken_10k.

### What would falsify the hypothesis
Validation criteria fail (TEST untouched; verdict NO_PROFITABLE_STRATEGY); TEST net CAGR <= 0.04 under Firi or Kraken base;
DSR < 0.95; underperforming vol-matched buy-and-hold; edge vanishing under stress costs; profit at one grid point surrounded by
unprofitable neighbours. Mere statistical predictability of next-hour return (gross) would NOT be enough: only net, after-tax,
after-cost value counts.

### Caveats declared in advance
Taker-buy ratio is Binance-specific and an execution-side proxy, not book depth; Binance is not available to Norwegian retail;
single historical path; iid-based DSR/bootstrap are optimistic under volatility clustering; crypto survivorship (BTC/ETH).

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 30},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
