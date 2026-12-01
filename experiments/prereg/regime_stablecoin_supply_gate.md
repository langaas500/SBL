# Pre-registration: regime_stablecoin_supply_gate (daily BTC/ETH spot long/flat gated by stablecoin supply growth)

Written BEFORE any further looking. Status of prior knowledge (declared, ASSUMPTION about what it means): an earlier exploration
on pre-2024 rows only (about 110 related trials, all logged under registry family `explore`) found the sign of 30d/60d USDT+USDC
supply growth beat B&H Sharpe in TRAIN and VALIDATION. That means TRAIN and VALIDATION are NOT clean out-of-sample for this
idea; only TEST (>= 2024-01-01, never touched) is. The same exploration reported (not re-derived here): after-tax approximate
BTC VALIDATION CAGR -5%, ETH negative, and SMA200 trend clearly better on VALIDATION (SR 1.24, MDD -19%). I therefore expect
this prereg to FAIL its validation gate. A null result is a valid result.

## Hypothesis
Long/flat spot BTC and ETH, holding the asset only when the lagged 30-day (or 60-day) growth of aggregate USDT+USDC circulating
supply is positive, else cash, earns a positive NET edge (after Firi/Kraken costs and Norwegian 22% tax) versus buy-and-hold,
cash, vol-matched buy-and-hold and a plain SMA200 trend filter. Expected sign +1.

## Rationale (ASSUMPTION, not established)
Stablecoin minting is a plausible proxy for fiat liquidity entering crypto ahead of purchases; its slow sign does not depend on
BTC/ETH price. Correlation with the SMA200 flag is about 0.18 (EMPIRICAL, exploration). Caveats declared in advance: weak after
multiple testing; may simply detect the 2018 and 2022 bear markets (2-3 cycles, few independent regimes); 14d window flipped sign
in VALIDATION (not in grid); annual switching creates a large tax drag; DefiLlama supply is a revised vintage (MEDIUM look-ahead
risk per catalog; not point-in-time).

## Signal (exact)
S_t = DefiLlama `totalCirculatingUSD` of USDT (coin_1) + USDC (coin_2) on calendar day t (USDC treated as 0 before its first
record, 2018-09). Known-at-t series K_t = S_{t-LAG} where LAG = 2 days (fixed, NOT in grid; publication/revision lag per catalog,
>= 1d required, 2d conservative), after forward-fill of at most 3 calendar days. Growth_t = K_t / K_{t-W} - 1.
Target weight_t = 1 if Growth_t > 0 else 0 (NaN/undefined -> 0). Decided at close of bar t, executed at next open by the engine.
Only rows <= t - LAG of the supply series enter; the signal truncates the supply series at df.index[-1].

## Grid (fixed; no additions after seeing results)
W in {30, 60} days. Assets BTC and ETH (Binance spot USDT proxy, daily bars from cache), same params for both, equal-weight mean.
Family for registry/DSR: `explore`, so the honest total trial count includes all exploration trials (about 474 plus this run).

## Selection rule on TRAIN (start..2021-12-31)
Max mean-across-assets net Sharpe at cost preset `firi`, 22% tax (FIFO, loss carry-forward), capital 100,000 NOK. Ties -> first
in grid order. The chosen W is carried unchanged to VALIDATION and TEST.

## Validation (2022-01-01..2023-12-31) success criteria, ALL must hold (mean over BTC/ETH, preset `firi`, after tax)
Runner-enforced: net Sharpe >= 0.8; net CAGR >= 0.04 (cash hurdle ASSUMPTION); CAGR minus B&H net CAGR >= 0.02; max drawdown <=
0.30; round trips >= 3.
Auxiliary gate, run BEFORE the runner is invoked (script `experiments/scripts/stablecoin_gate_validation.py`; TRAIN selection
re-computed identically; every evaluation logged to the registry; the runner, which auto-runs TEST after a validation pass, is
called ONLY if this gate also passes): (a) net Sharpe of the strategy > net Sharpe of buy-and-hold AND > net Sharpe of a long/flat
SMA200 filter (close > SMA200, same costs and tax); (b) net CAGR > vol-matched B&H net CAGR; (c) net CAGR >= 0.04 also under
preset `kraken_base`; (d) per-calendar-year results reported (2022 and 2023 separately) and strategy not worse than cash in
both years on average. If the auxiliary gate fails, TEST is not touched and status is not_profitable.

## TEST (2024-01-01..end): once, only if validation (runner and auxiliary) passed
net CAGR (mean over assets, `firi`, after tax) > 0.04 and DSR >= 0.95 using n_trials = registry count of family `explore`
(includes exploration). Additional conditions for the label "profitable after costs and tax": net CAGR > 0.04 under
`kraken_base` too; net CAGR >= vol-matched B&H net CAGR under both presets; bootstrap CI vs B&H reported; "adds value vs B&H"
claimed only if the lower CI bound of the CAGR/Sharpe difference > 0. Stress presets reported, not pass/fail.

## Falsification
Any validation criterion fails; strategy loses to SMA200 or B&H Sharpe on VALIDATION; net-of-tax CAGR below cash; edge present
only in 2018 and 2022 bears (per-year report); TEST CAGR <= 4% or DSR < 0.95; 30d vs 60d giving opposite verdicts (fragile).

## Tradability
Spot long/flat on Firi/Kraken: tradable for Norwegian retail. No derivatives. TEST allowed per the rules above.

## Machine-readable declaration

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.8, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.02, "max_drawdown": 0.30, "min_round_trips": 3},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
