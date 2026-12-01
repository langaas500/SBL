# Pre-registration: search family `mean_reversion` (part of MASTER_search)

Written BEFORE any code of this family was written or run, and before any return of any configuration was computed.
(EMPIRICAL note on author knowledge: general knowledge only: BTC trended strongly in 2017, 2020-21 and fell in 2018 and 2022; the older
`h03_mean_reversion*` pre-registrations exist and their 64-point grids are a different, smaller experiment; no h03 or mean_reversion
numbers, Sharpe ratios or rankings were seen by the author of this file. The grid below is "round numbers, broad, systematic" and is fixed.)
Governed by `experiments/prereg/MASTER_search.md` (decision rule, data discipline, cost model, DSR/PBO/SPA, TEST phase). Nothing here
changes that rule. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## 1. Hypothesis and economic rationale (all ASSUMPTION, none established)
* H-rev: after a sharp short-horizon fall (price far below its recent mean, low RSI, large negative n-bar return, close at the bottom
  of the bar range, a streak of down bars) spot prices partially revert (liquidity-provision / inventory-risk premium: forced sellers,
  liquidation cascades and retail panic push price below fair value; patient capital that buys is compensated). A long/flat
  buy-the-dip rule with a mean-reversion exit therefore earns better risk-adjusted returns than the vol-matched buy-and-hold.
* H-ou: the reversion is faster and more reliable when the estimated Ornstein-Uhlenbeck half-life is short (OU-filtered z-score).
* H-limit: a resting limit buy below the last close (price improvement) is filled mostly when price keeps falling, so the realistic
  fill rate and adverse selection matter; modelled below with a real "price traded through" test plus a fill probability.
* Counter-forces (stated up front, the prior is a NULL): crypto trends at weeks-to-months horizons, so oversold often means "more
  down"; Firi 0.90% per side (0.70% fee + 15 bps half spread + 5 bps slippage) consumes most 1-5 day reversion moves; long/flat removes
  the short leg classic reversion also uses; one historical path, ex-post survivor assets. Tax is applied only to finalists.

## 2. Expected sign
Net Sharpe vs vol-matched buy-and-hold: expected NEGATIVE or about zero for almost every configuration; expected slightly
positive only for the filtered (price above 200-bar SMA) slow-bar variants with few trades. Family-wide expectation: NULL after
deflation; a null result is valid and likely.

## 3. Assets and intervals
Intervals: `1d` (UTC daily close-to-close) and `1h` (Binance spot 1h bars, UTC, labelled by OPEN time).
Asset labels (3): `BTC`, `ETH`, `EW8` = equal-weight (1/8 each) of eight single-asset books with identical parameters
(BTC, ETH, BNB, XRP, ADA, LTC, DOGE, LINK; each book has its own signal, state and entry price; an asset not yet tradable is cash).
SURVIVORSHIP (ASSUMPTION): assets are ex post survivors; biases upward (EW8 only). Prices: Binance USDT daily/1h (USDT treated as USD);
daily close before the Binance listing from CoinMetrics PriceUSD (close only; open/high/low NaN -> high/low-based signals are False and
limit orders cannot fill there). Hourly files with gaps are reindexed to the complete hourly grid, close forward-filled (zero return inside a
gap), high/low fall back to the forward-filled close. Search rows <= 2023-12-31 23:00 UTC; analysis window 2018-01-01..2023-12-31;
rows before (loop start 2017-01-01) are warm-up and state-building only. A not-yet-available asset or signal is flat and keeps the full window.

## 4. Timing, state machine, costs (exact)
* `ret_t = close_t / close_{t-1} - 1` for a bar t. A decision is taken at the CLOSE of bar t-1 using rows <= t-1 only; the weight held
  over bar t is that decision (lag1). All rolling windows are trailing (min_periods = window), no centred or full-sample statistics.
* State per config: position p in {0,1}, entry price `ep`, bars held `hb` (completed bars since entry, incl. the entry bar).
* At the decision for bar t (p = position held over bar t-1, after the bar-t-1 update):
  1. If p = 1: EXIT (go flat over bar t, executed at close t-1) if ANY of: (a) exit type `mean` and the signal's mean-exit condition X_{t-1} is true;
     (b) exit type `mean` with max-hold M > 0 and hb >= M; (c) exit type `time` with horizon H and hb >= H; (d) stop s > 0 and close_{t-1} <= ep*(1-s).
     No re-entry at the same decision (one bar flat after any exit).
  2. If p = 0 and no exit just happened: ENTER if E_{t-1} (entry condition) AND (no trend filter OR close_{t-1} > SMA_F(close)_{t-1}).
* Market entry (`lim = 0`): filled at close_{t-1}; entry bar gross = ret_t; ep = close_{t-1}.
* Limit entry (`lim = d > 0`): limit price L = close_{t-1}*(1-d), valid for bar t only. Filled iff low_t < L (strict trade-through) AND u_t < 0.5, where
  u_t is a deterministic uniform number from a splitmix hash of (asset, interval, bar timestamp) (seeded, data-end independent; 0.5 = queue/partial-fill
  haircut, ASSUMPTION). If filled: p = 1 over bar t, ep = L, entry-bar gross = close_t/L - 1 (price improvement kept). If not filled: flat over bar t, no carry-over
  of the order; the decision is re-evaluated at the next close. Exits always execute at the decision close (market). Limit fills receive NO fee
  discount: every unit of turnover pays 0.0090 (maker/taker split unverified, ASSUMPTION; conservative).
* Stops are checked on closes only (no intrabar stop path; ASSUMPTION).
* Net = gross - turnover*0.0090 via `TrialSet`; hourly: daily gross = arithmetic sum over the 24 bars of w_h*r_h (limit entry bar uses close/L-1), daily
  turnover = sum over the bars of |w_h - w_{h-1}|, exposure = mean over bars. Rows < 2018-01-01 are cropped BEFORE turnover (entry from cash on
  2018-01-01 pays the cost; the state machine itself runs from 2017-01-01 and is independent of the data end).
* No leverage, no shorts, weights in {0,1} per book; carry = 0 (spot).

## 5. Signal definitions (E = entry condition, X = mean-exit condition, both at bar close; n in BARS of the interval)
Let c, h, l = close, high, low; `x = ln c`; `RSI(n)` Wilder (EWM alpha=1/n, adjust=False, min_periods n); `z(n) = (x - mean_n(x))/std_n(x)` (ddof=1);
`sig_V = std of 1-bar simple returns over V bars (V = 60 daily, 720 hourly)`.
| model | E | X (mean exit) |
|---|---|---|
| `rsi` | RSI(n) < theta | RSI(n) > 50 |
| `zscore` | z(n) < -k | z(n) >= 0 |
| `bollinger` | c < SMA_n(c) - k*std_n(c) (level, ddof=1) | c >= SMA_n(c) |
| `ou` | z(n) < -k AND 0<phi<1 AND HL <= m*n, where phi = OLS slope of x_t on x_{t-1} over the trailing 8n bars (cov/var, window 8n incl. t) and HL = -ln2/ln(phi) | z(n) >= 0 |
| `rev` (short-term reversal after large moves) | r_n = c_t/c_{t-n} - 1 < -k*sig_V*sqrt(n) | c_t >= c_{t-n} (price back at the level before the n-bar fall) |
| `ibs` | (c-l)/(h-l) < theta (h>l) | c > h_{t-1} |
| `streak` | m consecutive bars with c_t < c_{t-1} | c_t > c_{t-1} |

Exit specs (7): `(mean, 0)` mean exit only; `(mean, M1)`, `(mean, M2)` mean exit or max-hold M bars (time stop); `(time, H1..H4)` pure time stop (exit after H bars, no signal exit).
Trend filter `filt`: `none` or `sma` = enter only if c > SMA_F(c), F = 200 bars daily / 4800 bars hourly (dip-buying only in an up-trend).
Stop `stop` in {0, 0.10} (daily market only; hourly always 0).

## 6. Grids (fixed now; no additions after seeing results)
Signal grid, DAILY (n in days), S = 71 entry signals:
* rsi: n in {2,3,5,7,14} x theta in {10,20,30}  = 15
* zscore: n in {5,10,20,50} x k in {1,1.5,2,3}  = 16
* bollinger: n in {10,20,50} x k in {1.5,2,3}  = 9
* ou: n in {10,20,50} x k in {1,2} x m in {2,4}  = 12
* rev: n in {1,3,5,7} x k in {1,2,3}  = 12
* ibs: theta in {0.1,0.2,0.3}  = 3
* streak: m in {2,3,4,5}  = 4
Signal grid, HOURLY (n in hours), S = 71:
* rsi: n in {6,14,24,48,72} x theta {10,20,30} = 15; zscore: n in {12,24,72,168} x k {1,1.5,2,3} = 16; bollinger: n in {24,72,168} x k {1.5,2,3} = 9;
  ou: n in {24,72,168} x k {1,2} x m {2,4} = 12; rev: n in {1,6,12,24} x k {1,2,3} = 12; ibs: theta {0.1,0.2,0.3} = 3; streak: m in {3,4,6,8} = 4.
Exit specs: DAILY `(mean,0),(mean,10),(mean,30),(time,1),(time,3),(time,5),(time,10)`; HOURLY `(mean,0),(mean,24),(mean,72),(time,4),(time,12),(time,24),(time,72)`.
Variants per signal and exit spec:
* DAILY market: filt {none,sma} x stop {0,0.10} = 4;  DAILY limit: d in {0.01,0.03}, filt none, stop 0 = 2.  -> 71 x 7 x 6 = **2982 per asset label**.
* HOURLY market: filt {none,sma}, stop 0 = 2;  HOURLY limit: d = 0.005, filt none, stop 0 = 1.  -> 71 x 7 x 3 = **1491 per asset label**.
Planned N = (2982 + 1491) x 3 asset labels = **13419** configurations (daily 8946, hourly 4473), config ids in params order
(interval, signal, exit spec, variant outer; asset label inner). All counted as trials; none dropped; configs that never trade stay as flat columns.

## 7. Look-ahead and integrity tests (declared)
* Perturbing all prices after a cut date must leave all weights/returns up to the cut (+1 bar for the held weight) unchanged.
* `assert_causal` at several cuts: regenerating on truncated data reproduces earlier returns.
* Unit tests of each signal against a naive loop implementation, the limit-fill rule, and the state machine.
* Sanity outputs only (NaN rate, exposure range, trade counts); NO ranking, no Sharpe table, no best-config inspection.

## 8. Weights for the TEST/tax phase
`weights_for` is implemented for DAILY MARKET configurations (single and EW8) and reproduces the stored returns exactly. HOURLY configs (intraday
switching cannot be expressed as daily held weights) and LIMIT configs (price improvement in the entry bar is not w*r) raise NotImplementedError: a finalist
from those blocks fails the MASTER integrity check and cannot be tax-tested. Declared limitation (same as family `trend`).

## 9. Limitations (stated up front)
Single historical path; ex post asset list; Binance USDT as proxy for Firi; no maker discount; fill probability and trade-through rule are assumptions;
close-only stops; hourly gaps forward-filled; the many near-duplicate configs (shared signals, exits) are highly correlated, so N_eff << N_raw;
a null result does not prove absence of an edge.
