# Pre-registration: alloc_A_core_hold_btceth_band

Written BEFORE any further looking at data for this candidate (STEP 1). Registered family: `explore` (the same family the 59
exploratory trials of this candidate were logged in), so `Registry.n_trials('explore')` (474+ distinct configs at the time of
writing) is the honest trial count used for the Deflated Sharpe. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## Disclosure of prior knowledge (honesty)
Exploration before this prereg (pre-2024 rows only) already showed: BTC B&H 2017-11..2023-12 net CAGR ~35%, 50/50 ~37%,
20%-band ~42% (one survivor path); VALIDATION 2022-23 B&H and band both ~0.85x (net CAGR about -8%/yr). So the validation
criteria below were declared KNOWING that validation 2022-23 was a losing window for plain BTC/ETH hold. They are set on economic grounds (a risk-premium claim should at least not lose money net of cost and tax over a 2-year window
that contains the 2022 bear and the 2023 recovery, and must be survivable), not tuned to pass or fail. TEST (2024+) has not been touched.

## Hypothesis
H1 (ASSUMPTION, risk premium + tax structure, not alpha): a passive spot core position in BTC and ETH, entered with monthly DCA
and then held without timing, earns a positive after-cost, after-Norwegian-tax return over multi-year windows, with the 22%
realisation-based tax deferral making B&H structurally efficient. H0: net return after costs/tax is not distinguishable from
cash (or from a vol-matched BTC/ETH-plus-cash mix) in the validation window, and no Deflated-Sharpe-significant edge exists.
Not claimed: any excess return over plain B&H (there is no timing; the hold IS the benchmark by construction, so
"excess vs B&H" is trivially 0 after the DCA window). Wide-band rebalancing (about 20%) is a SECONDARY variance-harvest claim:
EMPIRICAL exploration said it does not survive costs and tax with clarity; it is evaluated outside the runner (the engine is
single-asset) in `experiments/results/alloc_A_core_hold_btceth_band_supplement.py`, purely descriptive, cannot rescue a failed
primary.

## Assets, data, execution
BTC and ETH spot, daily bars (Binance USDT proxy, `cre.data.load_ohlcv`), USD/NOK ECB previous fixing. Multi-asset in the runner
= each asset backtested alone with the same params, selection and pass/fail use the equal-weight MEAN across assets (an
unrebalanced 50/50-style proxy); per-asset numbers (BTC alone) are reported. Execution next-bar open, market orders, 5% engine
band. Signal is calendar-based and uses only the index (no price data): at bar t target weight = min(1, k_t/N), where k_t = number
of calendar-month starts (day-of-month rollover) observed in df up to t since the first row of df, plus 1; N = `dca_months`.
Publication lags: no external series used (prices only); the signal uses no future price info (unit test included).
Note (EMPIRICAL limitation, declared): the DCA window is anchored at the first row of the data (2017-08), so for VALIDATION
and TEST the hold is already fully invested at the split start (lump sum from split start); DCA is therefore only exercised on
TRAIN. The start-date sensitivity of DCA vs lump sum is reported descriptively in the supplement (TRAIN/VALIDATION rows only).

## Exact parameter grid (2 configs)
`dca_months` in {6, 12}. Nothing else is tuned. Band (20%), rebalance frequency (at most 1-2x/yr), BTC/ETH split (50/50) are
fixed a priori in the supplement, not searched.

## Selection rule on TRAIN
Highest mean-across-assets `net_cagr` on TRAIN under cost preset `firi` (ties: first in grid order = 6). Declared
caveat: TRAIN is one bullish path, selection among 2 near-identical configs carries almost no information.

## Declared VALIDATION success criteria (all must hold; evaluated by the runner under `firi`, 0.70%/side + spread/slippage,
Norwegian 22% tax per income year, latent tax at end included)
* mean net CAGR >= 0.0 (must beat cash, which earns 0 in the engine) 
* mean Sharpe >= 0.30
* mean max drawdown <= 0.85 (survivability bound of the position-sizing rule: 80-90% drawdowns are the premise, anything worse falsifies the sizing claim)
* mean excess CAGR vs B&H >= -0.01 (trivial for a hold; included as a plumbing check)
Additionally, declared and checked in the supplement (a failure there also means FAIL): the same net CAGR >= 0.0 and Sharpe >= 0.30 under
cost preset `kraken_base` (Kraken tier-1 fees incl. NOK/EUR FX cost); and the vol-matched B&H comparison reported (weight w with the
same vol as the strategy; for a hold w = 1, so the informative comparison is hold vs cash-blended w<1: hold must have Sharpe at least
that of any blend, which is a PROOF-level identity for constant-weight blends w/o costs, hence reported, not a criterion).
Min round trips: not applicable (a hold has 1 round trip at final liquidation).

## Declared TEST criteria (one shot, only if validation passes AND the asset class is tradable for Norwegian retail: it is)
mean net CAGR > 0.0 under `firi`; mean Deflated Sharpe >= 0.95 using n_trials = `Registry.n_trials('explore')` at that moment (honest
count incl. all exploration) and the cross-trial Sharpe variance of that family. Also reported: `kraken_base`, `kraken_10k`, stress
presets, bootstrap CIs vs B&H and vol-matched B&H and cash.

## Falsification
H1 is rejected if any VALIDATION criterion fails, or if TEST net CAGR <= 0 or DSR < 0.95. Specifically, a validation net CAGR < 0
(the 2022-23 window) means the "survivable, positive premium" claim is not supported by the pre-2024 out-of-sample window. A pass
would still be ONE historical path with BTC/ETH survivor bias (EMPIRICAL limitation) and not proof of a premium.

```json
{
  "selection_metric": "net_cagr",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_net_cagr": 0.0, "min_sharpe": 0.3, "max_drawdown": 0.85, "min_excess_cagr_vs_bh": -0.01},
  "test_criteria": {"min_net_cagr": 0.0, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"rate": 0.22, "method": "FIFO", "loss_mode": "carry_forward", "cash_drag": true, "enabled": true}
}
```
