# Pre-registration: xs1_gated_top20_mom30_rotation - BTC-trend-gated weekly momentum rotation in the point-in-time top-20

Written BEFORE the candidate was implemented or evaluated by this pipeline. Family `explore` (so the Deflated Sharpe counts ALL
exploration trials in the registry, not only this candidate). Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## Hypothesis (expected sign +1, low prior)
Long-only spot. Each week, if BTC close > its 100-day simple MA, hold equal-weight the 4 coins (top quintile of 20) with the highest
30-day return among the point-in-time top-20 by lag-1 market cap; otherwise hold cash. The strategy is claimed to beat the decisive
comparator **BTC gated by the same MA100 rule** (not only buy-and-hold) after Firi AND Kraken costs and 22% Norwegian tax.

## Rationale (ASSUMPTION)
Short-horizon large-cap momentum from retail attention / slow information diffusion; the BTC trend gate removes negative alt beta in
bear regimes. Honest caveat (stated in advance): the selection edge is small relative to turnover cost and may be a high-beta tilt;
the most likely outcome is NO_PROFITABLE_STRATEGY relative to gated BTC. Candidate only because exploration (pre-2024, 24+ screens
earlier, NOT all logged individually; see "Exploration disclosure") showed same-sign TRAIN and VALIDATION permutation evidence.

## Exploration disclosure (EMPIRICAL, as reported by the requester, not re-verified)
Gross permutation test vs random 20% picks: TRAIN real +293% vs random +128% (pct 98.7); VAL +40% vs +18% (pct 91.3). Net of 0.70%/side:
TRAIN +148% vs gated BTC +115%; VAL +7.7% (phase range -0.1%..+21%) vs gated BTC +5.9%; MA200 flips the VAL sign; top-50 VAL -3.4%.
Evidence is weak; phase dispersion exceeds the claimed edge. This implementation is a fresh re-implementation with the exact rules
below; it counts as new trials. The earlier screens are charged to the trial count by logging a conservative extra block of
`explore` trials (see "Trial accounting").

## Exact rule (everything fixed now; one parameter point; NO grid)
* Decision day t (UTC daily close, data <= t only). Phase = weekday of t (0..6). All 7 phases are evaluated (each phase is a separate
  simulated account; the headline is the mean over phases AND every phase individually).
* Universe: coins with `pit_top150_daily.rank_core <= 20` on day **t-1** (lag-1 market cap, CoinMetrics; `rank_core` already excludes
  stables, wrapped, testnets, duplicates). Tradability proxy (ASSUMPTION): the coin must have a Binance `<ASSET>USDT` daily series
  with a close on day t and on day t-30 (point-in-time exchange prints, includes delisted coins), 30-day median Binance `quote_volume`
  >= 1,000,000 USD (days t-29..t), and the Binance close must agree with CoinMetrics PriceUSD within |ln ratio| <= 0.15 on day t (guards
  against ticker re-use, e.g. relisted tickers). Historical Kraken/Firi listing dates are NOT in the data (Kraken API gives only 720
  days, Firi has no history), so "listed on Kraken/Firi at the time" cannot be enforced; Binance listing is the only available proxy and
  likely overstates Firi's much smaller list (limitation, stated; large caps are mostly on Kraken).
* If fewer than 8 coins are eligible -> cash for that week.
* Gate: BTC (Binance BTCUSDT) close_t > mean(close_{t-99..t}). MA100 only. If gate off -> cash.
* Selection: rank eligible coins by close_t / close_{t-30} - 1; take the top 4 (ties by lower rank_core). Equal weight 25% each.
* Execution: trade at the NEXT daily close (t+1) (one extra day of delay; conservative), hold exactly 7 days (to close t+8, where the
  next decision's trade happens). No intra-week rebalancing (weights drift). A coin whose price disappears during the hold is
  forward-filled for at most 7 days (EMPIRICAL count reported; optimistic for delistings, flagged).
* Implementation in the runner (engine is single-asset long/flat): per phase and per venue a synthetic account asset whose daily close is
  the rotation index with embedded rotation cost, and whose engine position is the weekly gate; this makes the engine charge gate
  entry/exit costs and compute NOK tax with `cre/tax.py` (22%, FIFO, loss carry-forward, tax paid next January, latent tax included at
  the end). Assets: `XSF_P0..P6` (rotation turnover cost embedded at Firi all-in 0.90% per side = 0.70% fee + 0.15% half spread +
  0.05% slippage) and `XSK_P0..P6` (Kraken all-in 1.13% per side = taker 0.80% + 0.05% + 0.03% + 0.25% NOK-EUR FX; conservative: the
  maker/limit and the 10k-tier fee would be lower). Cost is charged on turnover = sum |dw| of the weekly rebalance, only in weeks
  where the gate is on both before and after (entry/exit costs are charged by the engine). ASSUMPTION: these cost levels; real altcoin
  spreads on Firi/Kraken are probably wider than the BTC-calibrated presets.
* Tax caveat (declared): the engine realises gains on the synthetic asset only at gate exits, so weekly rotation gains are taxed later
  than in reality (timing/deferral benefit). A separate per-coin weekly-realisation tax cross-check is reported (`tax_xcheck`); if its
  after-tax net CAGR is more than 1.0pp below the engine's for the headline cell, the headline is the LOWER (conservative) number.

## Benchmarks (all via the same engine, costs and tax)
BTC buy-and-hold; vol-matched BTC buy-and-hold (weight chosen to match the strategy volatility, runner convention); cash (0%, ASSUMPTION
no interest; NOK deposit ~4% is a stricter hurdle used in criteria below); **gated BTC**: BTC held in the same 7 phases under the same
MA100 rule, same next-close entry, engine costs of the same venue preset, same tax. The synthetic asset's own "buy-and-hold" (always
invested ungated rotation) is reported by the runner but is NOT the pass/fail bar.

## Selection on TRAIN
Single configuration; nothing to select (selection_metric net_cagr, grid of one point). TRAIN is reported only for context.

## Declared VALIDATION success criteria (2022-01-01..2023-12-31, preset firi, after tax); ALL must hold
Pre-check (executed by `experiments/scripts/xs1_run.py` BEFORE the runner is allowed to touch TEST; same engine, identical numbers):
1. For every one of the 7 phases and for each venue (Firi: `XSF` vs gated BTC under preset `firi`; Kraken: `XSK` vs gated BTC under
   preset `kraken_base`): net-of-cost, after-tax CAGR(xs1) - CAGR(gated BTC, same phase) >= +0.03 (3 percentage points). The mean over
   phases must also satisfy >= +0.03.
2. Mean net CAGR over phases >= 0.04 (NOK deposit hurdle) and > vol-matched BTC buy-and-hold and > BTC buy-and-hold (both venues).
3. Runner criteria (JSON below): mean Sharpe >= 0.5, mean net CAGR >= 0.04, mean round trips >= 2, mean max drawdown <= 0.60.
4. DSR on VALIDATION returns (iid formula, trial count below) is reported; it is informative here and enforced at TEST.
Failure of any item -> verdict NO_PROFITABLE_STRATEGY and the TEST split is not touched (the runner is not invoked).

## TEST (2024-01-01..end), one shot, only via `cre/runner.py`, only if all VALIDATION criteria pass
Runner JSON criteria: mean net CAGR > 0.04 and mean DSR >= 0.95 (n_trials = registry `explore` family distinct (hypothesis, params) count at
that time). The claim "profitable after costs and tax" additionally requires, from the runner output with no re-run: for every one of
the 7 phases, net CAGR >= gated-BTC CAGR + 0.03 under BOTH the Firi (XSF, preset firi) and the Kraken (XSK, preset kraken_base) cells;
beating vol-matched and plain BTC buy-and-hold and cash (both venues). The gated-BTC TEST benchmark is computed after the lock with the
same engine and is not a trial of the candidate. Stress presets are reported, not pass/fail. Paired block-bootstrap vs the always-on
index is reported by the runner (comparator, not the bar).

## Trial accounting (honest DSR)
Family `explore` currently holds 242 distinct (hypothesis, params) trials. In addition: (a) 24 trials for the earlier xs1 screens
(requester's count of prior screens, logged as a block of placeholder records before running), (b) this candidate (1), (c) each
benchmark/sensitivity configuration I evaluate on pre-2024 data is logged as its own `explore` run. The DSR is also reported against
the all-families distinct trial count as a sensitivity.

## What would falsify the hypothesis
Any VALIDATION criterion failing; excess over gated BTC < 3pp in any phase or venue; mean phase dispersion exceeding the edge; DSR < 0.95;
dominated by vol-matched BTC; edge vanishing with Kraken costs or under the stress presets; edge present only for the Binance proxy
universe. Null result is a valid result; no parameter, N, MA, window or phase will be changed after seeing results.

## Caveats declared in advance
One historical path; Binance USDT prices as proxy; survivor/tradability proxy for Kraken/Firi; CoinMetrics rank/mcap is a revised
vintage (lag-1 only); 7 phases are strongly dependent (not 7 independent tests); iid DSR/bootstrap optimistic under vol clustering;
the researcher knows the 2024-25 BTC history (no pristine OOS).

## Machine-readable declaration

```json
{
 "selection_metric": "net_cagr",
 "criteria_cost_preset": "firi",
 "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_round_trips": 2, "max_drawdown": 0.6},
 "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
 "capital_nok": 100000,
 "tax": {"method": "FIFO", "loss_mode": "carry_forward"}
}
```
