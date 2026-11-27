# Crypto Research Engine (CRE)

Core of a pre-registered, cost- and tax-aware research pipeline for long/flat spot strategies in NOK. Research only: no live
trading, no credentials, only an abstract `Exchange` stub (`exchange.py`).

Claim tags: **PROOF** (mathematical), **EMPIRICAL** (observed, sample stated), **ASSUMPTION**.

## Architecture

| module | role |
|---|---|
| `data.py` | cached loaders (`data/`, git-ignored): Binance spot 1h (data.binance.vision) -> daily OHLCV, CoinMetrics close-only daily, Binance funding, ECB USD/NOK; `fx_series` (previous fixing, no look-ahead; flagged constant fallback) |
| `splits.py` | fixed splits, locked TEST (`TestToken`), purged/embargoed walk-forward |
| `costs.py` | `CostModel` (maker/taker, spread, slippage, sqrt impact, FX, fixed costs, fill prob, partial fills, delay, shock widening) + presets |
| `tax.py` | Norwegian tax ledger (22%, FIFO/AVERAGE/HIFO, loss modes, latent tax) |
| `backtest.py` | bar engine, next-bar execution, NOK/USD equity, trade log, round trips |
| `stats.py` | metrics, PSR, Deflated Sharpe, circular block bootstrap, vol-matched B&H weight |
| `registry.py` | append-only JSONL `experiments/registry.jsonl`; `n_trials(family)`; one-shot TEST lock |
| `prereg.py` | prereg gate (`experiments/prereg/<id>.md`, sha256 at first sight, declared criteria) |
| `runner.py` | TRAIN grid -> pre-declared selection -> VALIDATION -> (only if criteria pass) one-shot TEST -> `experiments/results/<id>.{json,md}` |
| `risk.py` | exposure caps, 10/20/30% drawdown throttle, kill switch (+cooldown re-arm), capitals 10k/50k/100k |
| `hypotheses/` | one module per hypothesis; `h00_buy_and_hold_sanity` is plumbing only |

## Split rules
TRAIN: start..2021-12-31, VALIDATION: 2022-01-01..2023-12-31, TEST: 2024-01-01..end (all UTC).
Signals evaluated for a split see data only up to that split's end (earlier data serve as warm-up), so the TEST rows are never
visible during TRAIN/VALIDATION (tested). TEST needs a `TestToken`, minted only by `Registry.acquire_test_lock(id)`, which
appends a `test_lock` record; a second call for the same id raises `TestAlreadyRunError`. ASSUMPTION: this is process
discipline, not a security boundary.
Even so, the single historical path (2017..2026: a handful of regimes) limits what any OOS result can prove; the test period
also overlaps what researchers already know about BTC.

## Engine conventions
* Signal at close of bar t -> order at open of bar `t + 1 + cost.delay_bars`; equity marked at close.
* Cash/equity in NOK; prices USD; USD/NOK from ECB (previous fixing). Tax in NOK (merging principle), basis includes fees.
* Market order: taker fee + half spread + slippage + `impact_coef*sqrt(participation)`; shock bars widen spread/slippage.
  Limit order: maker fee, must trade through the limit, Bernoulli fill (`limit_fill_prob`), `partial_fill_frac`, remainder retried
  next bar. Seeded RNG -> deterministic.
* Per-bar volume cap (`max_participation`, default 10%), rebalance band (5%, full exits exempt), lot size and min notional.
* Cash earns `cash_apr` (default 0, no tax on it). Tax for year Y is settled on the first bar of Y+1. `cash_drag=True` forces a sale
  if cash is short; `False` lets cash go negative (free financing). Latent tax = tax if everything were sold at the end
  (`final_net_nok`, used for all headline returns, also for benchmarks).
* Tax flags: `method` FIFO/AVERAGE/HIFO (Skatteetaten has no FIFO requirement; which methods are *accepted* is an open ASSUMPTION),
  `loss_mode` carry_forward (default, conservative) / credit (refund at 22%, needs other income) / ignore.
  Not modelled: business classification, wealth tax, anti-avoidance rules, interest tax.

## Pre-registration
`experiments/prereg/<id>.md` must contain exactly one ```json block (see `prereg.py` docstring):
`selection_metric` (sharpe|net_cagr|calmar), `criteria_cost_preset`, `validation_criteria` (min_sharpe, min_net_cagr,
min_excess_cagr_vs_bh, min_round_trips, max_drawdown), `test_criteria` (min_net_cagr, min_dsr), `capital_nok`, `tax`.
The sha256 is logged at first sight; later edits are flagged in the result (and mark it exploratory). Multi-asset hypotheses are
backtested per asset; selection and criteria use the equal-weight mean across assets.

## How to add a hypothesis
1. Write `experiments/prereg/hNN_name.md` BEFORE running (rationale, expected sign, grid, criteria JSON).
2. Create `cre/hypotheses/hNN_name.py`:
```python
import pandas as pd
from . import Hypothesis
HYPOTHESIS = Hypothesis(id="hNN_name", family="trend", description="...", expected_sign=+1,
                        param_grid={"n": [20, 50, 100]}, assets=["BTC", "ETH"], interval="1d")
def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    """Target weight in [0,1], index == df.index; value at t uses rows <= t only."""
    return (df.close > df.close.rolling(params["n"]).mean()).astype(float)
```
3. `python -m cre.runner hNN_name` (or `Runner().run("hNN_name")`). The runner rejects non-causal signals (`assert_causal`),
refuses without prereg, and writes `experiments/results/hNN_name.{json,md}`. It concludes `NO_PROFITABLE_STRATEGY` whenever
validation or test criteria fail. Every grid point counts toward `n_trials(family)` and therefore the Deflated Sharpe.

## Known limitations
Single asset per backtest; long/flat only; daily/hourly bars (no intrabar paths, stop orders, or intrabar spreads); cost presets
are scenarios (Firi spread/slippage, Kraken NOK->EUR FX cost unmeasured); Binance USDT prices are a proxy for what a Norwegian
venue would offer; survivorship (BTC/ETH/SOL/XRP are 2026 survivors); iid-based PSR/DSR/bootstrap are optimistic under
volatility clustering; on-chain/funding loaders are partial (funding only; look-ahead lag is the caller's duty).
