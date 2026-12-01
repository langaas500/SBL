# Pre-registration: alloc_B_trend200_drawdown_overlay

Written BEFORE any further looking at data for this candidate (STEP 1). Registered family: `explore` (same family as the
exploration trials of this candidate), so `Registry.n_trials('explore')` (honest total count of ALL distinct explore configs
ever evaluated, hundreds at the time of writing) is the trial count used for the Deflated Sharpe. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## Disclosure of prior knowledge (honesty)
Pre-2024 exploration (rows < 2024-01-01 only) of the n=200 SMA overlay already showed (EMPIRICAL, from the candidate brief): VALIDATION
2022-23 Sharpe ~0.76 vs 0.31 B&H, max drawdown ~-32% vs ~-62%, net CAGR ~+16% vs ~0%; but in TRAIN 2013-2021 it lost to vol-matched
B&H pre-tax (103% vs 120% CAGR) and net of costs/tax 2017-21 CAGR ~31% vs ~54%. So the VALIDATION window is known to favour the
overlay and the TRAIN window is known to disfavour it; the criteria below were set on economic grounds BEFORE running the runner and
BOTH are declared as hard gates so that the TRAIN weakness cannot be hidden by the favourable validation window. A failure is
expected to be likely. Only n=200 was ever looked at; no other lookback is tested here, so there is no lookback search.
TEST (2024-01-01+) has not been touched.

## Hypothesis
H1 (ASSUMPTION, behavioural/flow-driven time-series momentum with long deep bear phases): holding BTC and ETH spot with a
slow 200-day SMA long/flat overlay applied to a SLICE `s` of the position (core `1-s` always held) reduces drawdown and improves
the risk-adjusted net return versus buy-and-hold (B&H), vol-matched B&H and cash, AFTER Firi and Kraken costs and 22% Norwegian
tax. Intended claim is RISK REDUCTION, not return enhancement. H0: after costs/tax the overlay does not beat vol-matched B&H
(a B&H blended with cash at the same volatility), i.e. any drawdown reduction is no better than simply holding less.
Not claimed: any edge beyond one historical path with BTC/ETH survivor bias (EMPIRICAL limitation).

## Signal (exact, causal)
For bar t (daily UTC close, decided at the close, executed by the engine at the next open):
`on_t = 1 if close_t > SMA200_t else 0`, where SMA200_t is the mean of close over rows t-199..t (needs 200 rows; before that
`on_t = 0`, i.e. warm-up is flat for the overlay slice). Target weight `w_t = (1-s) + s*on_t`, s = `overlay_share`.
The core slice `(1-s)` is bought at the first bar and never intentionally sold. Uses prices only: no external series, so no
publication lags apply (documented; unit test includes a look-ahead/future-shock test). The runner also enforces causality.

## Assets, data, execution
BTC and ETH spot daily bars (Binance USDT proxy via `cre.data.load_ohlcv`), USD/NOK ECB previous fixing. Each asset is
backtested alone; selection and pass/fail use the equal-weight MEAN across the two assets. Market orders, next-bar open, 5% engine
rebalance band (full exits exempt), capital 100,000 NOK. Cash earns 0.

## Exact parameter grid (2 configs, nothing else tuned)
* `overlay_share` s in {0.5, 1.0}; lookback n = 200 days FIXED (not in grid). s = 1.0 is the plain full long/flat switch; s = 0.5 keeps
  half the position as a core.
* Tax method: primary FIFO (conservative: FIFO sells the OLDEST lots, so the overlay slice realises gains on the old core lots; the
  "core keeps its deferral" claim therefore does NOT hold under FIFO and is only a possible benefit under AVERAGE/HIFO). Descriptive
  sensitivity (TRAIN/VALIDATION only, cannot change any verdict, logged as explore trials with a `tax` param): AVERAGE.

## Selection rule on TRAIN (start..2021-12-31)
Highest mean-across-assets `calmar` (net CAGR / max drawdown, risk-reduction claim) under preset `firi`, tax on, FIFO. Ties ->
first in grid order. The chosen config is carried unchanged to VALIDATION and TEST.

## Declared TRAIN gate (hard; evaluated on the chosen config, preset `firi`, after tax, mean over BTC and ETH)
* T1: mean max drawdown of the overlay < mean max drawdown of B&H.
* T2: mean net Sharpe >= mean net Sharpe of B&H.
* T3: mean net CAGR >= mean net CAGR of vol-matched B&H (B&H blended with cash to the overlay's volatility,
  `stats.vol_matched_weight`, same costs/tax).
Known risk: T3 is expected to fail (exploration: overlay lost to vol-matched B&H in TRAIN).

## Declared VALIDATION success criteria (all hard)
Runner criteria (preset `firi` = 0.70%/side + spread/slippage, 22% tax per income year incl. latent tax at end, mean over BTC/ETH):
net CAGR >= 0.04 (NOK cash/deposit hurdle ASSUMPTION; cash earns 0 in the engine), Sharpe >= 0.30, net CAGR minus B&H net CAGR >= 0.0,
max drawdown <= 0.45 (B&H val was ~0.62), round trips >= 2 (mean per asset).
Additional gate (computed by `PRE_TEST_GATE` in the hypothesis module, same data, no extra trials): 
* V1: net CAGR >= vol-matched B&H net CAGR under `firi` AND under `kraken_base` (Kraken tier-1 incl. NOK/EUR FX cost);
* V2: under `kraken_base`: net CAGR >= 0.04 and Sharpe >= 0.30;
* V3: mean net CAGR > cash (0) under both presets (implied by V2 for kraken).
TEST is opened ONLY if the TRAIN gate AND all VALIDATION criteria and gate pass.

## Declared TEST criteria (one shot; tradable for Norwegian retail: spot long/flat on BTC/ETH, yes)
Runner: mean net CAGR > 0.04 under `firi` and mean Deflated Sharpe >= 0.95 with n_trials = `Registry.n_trials('explore')` at that
moment (honest count incl. all exploration) and the cross-trial Sharpe variance of that family. Headline label
"profitable after costs and tax" additionally requires (checked from the runner output, no re-run): net CAGR > 0.04 also under
`kraken_base`; net CAGR >= vol-matched B&H under both `firi` and `kraken_base`; stress presets reported, not pass/fail. If TEST net
CAGR passes but does not beat vol-matched B&H, the label is "risk-reduction only, not a return enhancer" and the status is not profitable.

## Falsification
H1 is rejected if: any TRAIN-gate item fails; any VALIDATION criterion/gate item fails; TEST net CAGR <= 0.04, DSR < 0.95, or the
overlay does not beat vol-matched B&H after costs and tax. In particular, a drawdown cut that is matched by a cash-blended B&H
at equal volatility is NOT evidence for the overlay.

## Caveats declared in advance
Single path with few regimes (2018, 2022 bears); the researcher knows the BTC history; only 2 configs but the whole `explore`
family count (hundreds) is used for DSR; iid-based DSR/bootstrap are optimistic under vol clustering; Binance USDT is a proxy for
NOK venues; Firi realistic spreads may be wider than the preset (observed snapshot 130-160 bps).

```json
{
  "selection_metric": "calmar",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.3, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.45, "min_round_trips": 2},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
