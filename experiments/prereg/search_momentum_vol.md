# Pre-registration: search family `momentum_vol` (part of MASTER_search)

Written BEFORE any code of this family was written or run, and before any return of any configuration was computed.
(EMPIRICAL note on author knowledge: it is general knowledge that BTC trended strongly 2017, 2020-21 and fell in 2018 and 2022.
No momentum_vol numbers, Sharpe ratios or rankings were seen. The grid below is "round numbers, broad, systematic" and is fixed.)
Governed by `experiments/prereg/MASTER_search.md` (decision rule, data discipline, cost model, DSR/PBO/SPA, TEST phase). Nothing here
changes that rule. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## 1. Hypothesis and economic rationale (all ASSUMPTION, none established)
* H-mom: crypto daily returns have positive serial correlation in sign over horizons of weeks to months (slow information
  diffusion, retail flow chasing, herding); a long/flat time-series-momentum (TSMOM) rule therefore earns better risk-adjusted
  returns than vol-matched buy-and-hold by cutting exposure in sustained bear phases. Short lookbacks (5-20d) may instead reverse
  (liquidity provision), which the grid lets show up as a bad sign: we do not trade the short side, flat is the only alternative.
* H-vol: volatility clusters (EMPIRICAL, well known in many assets); scaling exposure by the inverse of recent volatility
  (Moreira and Muir style "volatility-managed" exposure) lowers variance more than mean, raising Sharpe. For long-only
  unlevered spot (weights capped at 1) average exposure is well below 1 whenever the vol target is below the asset's realised
  vol, so raw return trails buy-and-hold; the claim is risk-adjusted only.
* H-dd: a drawdown throttle on the strategy's own frictionless shadow equity cuts exposure after losses (risk control; no return
  edge is expected from it by itself, it can add whipsaw cost).
* Counter-forces (stated up front): Firi cost 0.90% per side makes frequent resizing very expensive; one historical path;
  ex-post survivor assets; tax is applied only to finalists.

## 2. Expected sign
Net Sharpe above vol-matched buy-and-hold: expected slightly positive for medium lookbacks (30-180d) on BTC/ETH/basket with
infrequent rebalancing, expected NEGATIVE for daily-rebalanced vol targeting and for lookbacks <= 10d after costs. The family-wide
expectation is NULL after deflation; a null result is valid.

## 3. Assets and interval
Interval 1d (UTC close-to-close). Assets (single-asset books, long/flat, weights in [0, cap<=1], no leverage, no shorts):
`BTC, ETH, BNB, XRP, ADA, LTC, DOGE, LINK` and the equal-weight basket `EW8` = mean of the eight single-asset books with the same
parameters (each book has its own signal, throttle and vol sizing; weight 1/8 each; an asset that does not trade yet is cash).
9 asset labels. SURVIVORSHIP (ASSUMPTION): assets chosen ex post (all exist today); this biases upward. Prices: Binance USDT daily,
CoinMetrics PriceUSD before the Binance listing (close only). Search rows <= 2023-12-31; analysis window 2018-01-01..2023-12-31;
earlier rows are warm-up only. An asset or signal not yet available is flat (cash) and keeps the full window.

## 4. Definitions (exact; decisions at close of day t use rows <= t; the held weight over day t+1 is the day-t decision)
* `ret_t = close_t / close_{t-1} - 1`.
* Momentum sign: `m(L, s)_t = 1 if close_{t-s} / close_{t-s-L} - 1 > 0 else 0` (NaN history -> 0). `s` is the skip period.
* Vol estimators (annualised by sqrt(365), returns not demeaned): `std{k}` = rolling sample std of the last k returns (min k obs);
  `ewma{lam}` = sqrt of the exponentially weighted mean of ret^2 with alpha = 1 - lam (min 20 obs).
* Sizing: `binary`: w = signal. `vt` (vol target): `w = signal * min(1, tv / sigma_t)`. `vm` (vol-managed, no momentum signal):
  `w = min(cap, (tv / sigma_t)^p)`, p = 1 (inverse-vol) or p = 2 (inverse-variance). If sigma_t is NaN or 0: w = 0.
* Rebalance every `rebal` days: the decision is recomputed only on days with `(days since 1970-01-01) mod rebal == 0` and held in
  between (fixed calendar phase, independent of the data end, so it is causal and truncation-stable).
* Drawdown throttle with kill level `th` in {10%, 20%, 30%}: shadow equity of the strategy's own applied weights (frictionless,
  causal, same mechanics as `cre/risk.py`): drawdown from running peak d < th/3 -> scale 1; th/3 <= d < 2th/3 -> 0.5;
  2th/3 <= d < th -> 0.25; d >= th -> kill (scale 0) with a 30-day cooldown and a peak reset on re-arm. `th = 0` means no throttle.
  th = 30% is exactly the 10/20/30 ladder of `cre/risk.py`. The shadow equity starts 2017-01-01 (fixed, in the warm-up).
* Costs: Firi 0.0090 per side on every unit of turnover (TrialSet default), entry from cash on 2018-01-01. No carry (spot long/flat).

## 5. Exact parameter grids (Cartesian within blocks; blocks are unioned; asset is the innermost axis)
Block A `tsmom_binary` (240 core combos x 9 assets = 2160):
 L in {5, 10, 20, 30, 60, 90, 120, 180, 270, 365}; skip in {0, 7, 30}; rebal in {1, 7}; th in {0, 0.10, 0.20, 0.30}; sizing binary.
Block B `tsmom_vt` (480 core combos x 9 = 4320):
 L in {10, 30, 90, 180, 365}; skip in {0, 30}; est in {std20, std60, ewma0.94}; tv in {0.3, 0.6}; rebal in {7, 30};
 th in {0, 0.10, 0.20, 0.30}; cap 1.
Block C `vol_managed` (288 core combos x 9 = 2592; no momentum signal, always invested subject to the vol rule):
 est in {std20, std60, ewma0.94, ewma0.97}; tv in {0.3, 0.5, 0.8}; p in {1, 2}; rebal in {1, 7, 30}; cap in {0.5, 1.0};
 th in {0, 0.20}.
TOTAL planned: 9072 configurations (every one is a trial; none dropped; duplicates, flat or never-trading configs stay as columns).
Config ids `momentum_vol:00000..` in the order block A, B, C, core-combo order = grid insertion order, asset innermost.
The grid is not changed after the first run; any change is an AMENDMENT and old param hashes keep counting.

## 6. Checks and what falsifies the hypotheses
Unit tests: look-ahead test (perturbing data after day t leaves weights up to t unchanged; `assert_causal` at several cuts),
throttle equals `cre.risk` mechanics, rebalance phase, EW8 = mean of books, weights_for reproduces stored returns (1e-8), no rows
after 2023-12-31. Sanity outputs allowed before the global analysis: NaN rate, exposure range, config count. NO ranking, NO
winner inspection by this step. The hypotheses are rejected, as a family, if the MASTER rule yields zero finalists from this
family (DSR with N_eff and N_raw, PBO, SPA/RC, Sharpe vs vol-matched buy-and-hold).
