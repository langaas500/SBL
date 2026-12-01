# h11_funding_basis_carry_always_on: result (RESEARCH ONLY, TRAIN + VALIDATION, TEST NOT RUN)

**Verdict: NO_PROFITABLE_STRATEGY (status `research_only`).** All six pre-declared validation criteria fail under both Firi and
Kraken-base spot-leg costs. TEST (2024+) was never loaded (the script hard-caps data at 2023-12-31); the short perp is not tradable for
Norwegian retail anyway. Machine-readable detail: `h11_funding_basis_carry_always_on.json`. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## What was run
* Prereg `experiments/prereg/h11_funding_basis_carry_always_on.md` (sha256 `048ada9c...`, unmodified) + `...amendment1.md` (bug fix of the
  liquidation test, written after TRAIN and before any VALIDATION number: adverse excursion measured from the open, and on MARK-price highs
  because the 1d last-trade high contains a glitch print, ETH 2020-03-13 high 323 vs 107 open). No threshold, grid or criterion was changed.
* Own carry backtester (`cre/hypotheses/h11_funding_basis_carry_always_on.py`), look-ahead tests `tests/test_h11_carry.py` (10 pass:
  prefix invariance of the equity path, perturbation of future prices/funding leaves the past unchanged, funding credited only on its day,
  delta-neutral zero-cost equity is exactly flat = PROOF, liquidation test). Runner script `experiments/scripts/h11_run.py`.
* Grid: margin fraction `mf` in {1.0 (1x), 0.5 (2x)}, BTC + ETH. TRAIN 2020-01..2021-12, VALIDATION 2022-01..2023-12, fresh start 2022-01-01.
* Trials: 497 distinct (hypothesis, params) runs in the whole registry (all families, incl. 378+ exploration runs and the 8 retroactively logged
  h11 exploration variants) were used for the DSR. Re-running the script after the amendment re-logged identical (hypothesis, params) rows
  (does not change the trial count).

## TRAIN (2020-21, firi preset, after 22% tax, USD(T) capital 100k)
| mf | BTC net CAGR | ETH net CAGR | mean | max DD | liquidations |
|---|---|---|---|---|---|
| 1.0 | 9.2% | 12.3% | 10.7% | 1.2% / 0.7% | 0 |
| 0.5 | 11.3% | 15.1% | **13.2% (selected)** | 1.5% / 1.0% | 0 |

Per year (mf 0.5, after tax): BTC 2020 7.6%, 2021 15.1%; ETH 2020 12.0%, 2021 18.3%. Pre-tax mean CAGR 16.7%. EMPIRICAL: in the bull
leverage regime the always-on carry earned about 11-15% on capital with ~1% drawdown (2x short leg; at 1x about half the notional yield).
Not comparable with the exploration figure 13.6/25.5% (defined on notional, not on capital incl. margin, and gross of tax).

## VALIDATION 2022-23 (mf 0.5; mean over BTC/ETH; capital 100k USDT)
| | Firi | Kraken base |
|---|---|---|
| Net CAGR after costs and tax | **-1.4%** (BTC -3.0%, ETH +0.3%) | **-1.8%** (BTC -3.4%, ETH -0.3%) |
| Pre-tax CAGR (costs included) | 1.4% (BTC 2.4%, ETH 0.4%) | 0.9% (BTC 2.0%, ETH -0.3%) |
| Descriptive tax-neutral CAGR (spot losses assumed harvestable) | 1.1% (BTC 1.9%, ETH 0.3%) | 0.7% |
| NOK interbank cash, after 22% tax | 1.95% | 1.95% |
| Vol-matched buy-and-hold (weight 1.3-13%, rest cash) | 2.3% | 2.3% |
| Buy-and-hold spot (after costs/tax) | BTC -5.2%, ETH -21.9% | BTC -5.4%, ETH -22.1% |
| Sharpe of daily excess over cash | -1.06 | -1.22 |
| Max drawdown (daily marked, after tax) | 6.7% (BTC 10.3%, ETH 3.0%) | 7.0% |
| DSR (excess returns, n_trials 497) | ~0 | ~0 |
| Liquidations | 0 | 0 |

Per calendar year after costs and tax (Firi): BTC 2022 +1.0%, 2023 -6.9%; ETH 2022 -3.1%, 2023 +3.8%. Pre-tax: BTC +1.1% / +3.8%, ETH -3.1% / +4.0%.
Cash after tax: 2022 +1.0%, 2023 +2.9%. B&H: BTC -64.8% / +155.6%, ETH -68.0% / +90.8%.

### Criteria (all must hold under both presets)
| # | criterion | firi | kraken_base |
|---|---|---|---|
| 1 | net CAGR >= after-tax cash + 1pp (2.95%) | -1.4% FAIL | -1.8% FAIL |
| 2 | net CAGR >= vol-matched B&H | -1.4% vs 2.3% FAIL | FAIL |
| 3 | excess Sharpe >= 1 | -1.06 FAIL | -1.22 FAIL |
| 4 | each year > 0 after tax (BTC and ETH) | BTC 2023 -6.9%, ETH 2022 -3.1% FAIL | FAIL |
| 5 | max DD <= 5% and no liquidation | 6.7% FAIL | 7.0% FAIL |
| 6 | DSR >= 0.5 | ~0 FAIL | ~0 FAIL |

Even the favourable readings (pre-tax, or tax-neutral) stay below cash plus 1pp, so the null does not hinge on the tax assumption.

## Interpretation (honest)
* EMPIRICAL: the structural yield is regime dependent: 2020-21 strongly positive (strong funding), 2022 near zero or
  negative for ETH (summed 2022 funding BTC 4.2%, ETH 0.8% of notional), 2023 about 8% of notional. On capital with 50% margin and a 2x short
  leg that gives roughly 2-4% pre-cost, and rebalancing the legs costs 1-3% of capital over two years (ETH: 39 rebalances; its volatility
  pushes the margin ratio out of the 0.6-1.4 band often). Costs plus tax erase the edge. Hedged equity vol about 1%, drawdown a few percent:
  the drawdown benefit versus B&H (-67% / -74%) is real, the excess return over cash is not.
* ASSUMPTION driving the BTC result: variation margin is taxed as realised each year while the spot leg's unrealised loss is not (2022:
  taxed short-leg gain, spot loss unrealised; 2023 reverses). This produced USD 10.4k tax on BTC and the -6.9% year. It is the pre-declared
  conservative timing; the actual Norwegian treatment of perpetual swaps and of funding is not settled here (flagged ASSUMPTION; the
  tax-neutral sensitivity above bounds it).
* Not modelled (all would make the result worse or add risk): exchange/counterparty failure (FTX-type), transfer costs between a Norwegian spot
  venue and a perp venue, USDT depeg, withdrawal limits, funding-rate publication intervals other than 8h, intra-day liquidation on gaps
  beyond mark highs, borrowing costs, margin interest. FX: results are USD(T); descriptive translation at ECB USD/NOK gives BTC 4.4%, ETH 8.0%
  CAGR in NOK over 2022-23, which is the USD/NOK move, not carry (no FX tax modelled).
* Power: two assets, two independent regimes per split, daily returns with near-zero variance (so Sharpe and DSR are not meaningful measures
  here; use the per-year returns). 2022-23 funding data are Binance only; Hyperliquid funding is not comparable.
* Not tradable for Norwegian retail (ASSUMPTION): no regulated retail venue verified for the short perp; therefore no TEST run, and the
  best possible verdict of this prereg was `research_only` anyway.

## Bottom line
Always-on cash-and-carry earned a decent 11-15% after tax on capital in the 2020-21 leverage boom (TRAIN), but in 2022-23 it returned
-1.4% (Firi) / -1.8% (Kraken) after costs and tax versus 1.95% for taxed NOK cash and 2.3% for vol-matched buy-and-hold. NOT SUPPORTED.

## Skeptic review
Reviewer scope: prereg + amendment, simulator, tests, runner, registry, results. Re-ran tests (10 passed), prereg sha256 (matches registry, 048ada9c...), registry scan, and an independent check of funding sums from raw parquet.
* Look-ahead/leakage: none found. No forecasting signal; rebalance flag from close t is executed at open t+1; funding is realised P&L by settlement day. Independent funding sums from the raw files (BTC 2022 4.2%, 2023 7.9%; ETH 2022 0.8%, 2023 8.3% of notional) match the report. (EMPIRICAL)
* TEST: no h11 run with split=test in the registry (only h00 sanity rows exist); loader hard-capped at 2023-12-31. Used 0 times. OK.
* Prereg integrity: hash unchanged. Amendment 1/1b changed the liquidation test after TRAIN but before VALIDATION and does not touch criteria; acceptable, but note the mark-price source was chosen after seeing a glitch, a (small) forking path that can only affect liquidation counts (0 anyway).
* Trial count: 497 at run time (510 distinct now, i.e. other hypotheses were added later) includes the 8 retroactive explore variants; DSR is irrelevant here since the Sharpe is negative. Retroactive explore rows carry no metrics, so the count rests on the task text (ASSUMPTION).
* Cost/tax realism: spot leg realistic; perp fee 5 bps + 2 bps are assumptions; annual realisation of variation margin is the dominant driver of the BTC -6.9% year (taxed short gain, unrealised spot loss) and is an unsettled legal assumption. Tax-neutral and pre-tax sensitivities are provided and both stay below cash+1pp, so the null does not depend on it.
* Weakness (design, not leakage): mf=0.5 was selected on the 2020-21 boom; its frequent margin rebalancing (ETH 39) costs 1-3% of capital in a low-funding regime, so the VALIDATION failure partly reflects a TRAIN-selected cost-heavy config. mf=1.0 was not reported on VALIDATION (pre-registered selection, so correct procedure, but the null is about this config). 2023 alone (funding ~8% of notional) shows pre-tax ~4%, around taxed cash, so "no edge" is regime/cost specific, not a proof the carry is dead.
* Survivorship: Binance BTC/ETH only, the two survivors; excludes venue failure risk. Tradability for Norwegian retail unverified, so any positive result would be moot.
* Verdict check: the failure verdict is trustworthy; the wording "NO_PROFITABLE_STRATEGY" is fine for this config, but should not be extended to "funding carry never pays".
