# Pre-registration: search family `calendar_flow` (part of MASTER_search)

Written BEFORE any code of this family was written or run, and before any return of any configuration was computed.
(EMPIRICAL note on author knowledge: general knowledge only. The author has NOT seen any return, Sharpe ratio or ranking of this family.
Prior, separate explorations exist in this repo (`h_intraday_turn_of_month_btc_eth`, `h03_intraday_momrev`, `h06_volume_price_divergence`):
the first states a gross turn-of-month effect of about +77 bps/month for BTC in pre-2024 data, so the turn-of-month block below is NOT
independent of that earlier look; this is declared. No numbers of the other two were read. The grid is "round numbers, broad,
systematic" and is fixed now.)
Governed by `experiments/prereg/MASTER_search.md` (decision rule, data discipline, cost model, DSR/PBO/SPA, TEST phase). Nothing here
changes that rule. Claim tags: PROOF / EMPIRICAL / ASSUMPTION.

## 1. Hypotheses and economic rationale (all ASSUMPTION, none established)
* H-hod (hour-of-day): returns and liquidity are not uniform across UTC hours (Asian/European/US sessions, US equity open 13:30-14:30 UTC,
  funding and index rebalances); holding only in a favourable session, or avoiding an unfavourable one, earns more per unit of exposure.
* H-dow / weekend: retail-dominated weekends (thin liquidity, no institutional flow) and Monday/Friday institutional flows produce
  day-of-week return differences. All 127 non-empty weekday subsets are tested (this includes `weekend only`, `weekdays only`, `all 7 days`).
* H-tom / moy / halving / holiday: month-end/start salary and rebalancing flows, seasonal (month-of-year, quarter) patterns, the
  4-year halving cycle (2 cycles in sample, extremely low power, included only because it is a popular claim), and the year-end holiday period.
* H-fund (funding time): perp funding settles at 00:00/08:00/16:00 UTC; positioning around settlement (longs closing before payment,
  basis trades) may create returns in a window around settlement.
* H-flow (taker/order-flow): the taker-buy share of volume (Binance `taker_buy_base / volume`), the net taker imbalance and the average trade
  size proxy aggressive buying and large-player activity. Momentum reading: persistent aggressive buying predicts further gains; contrarian reading:
  extreme aggressive buying marks exhaustion. Both signs are tested.
* H-vol (volume-price): OBV confirmation / divergence (volume leading price), and volume surges followed by continuation (surge on up day) or capitulation
  reversal (surge on down day).
* H-intra (intraday momentum vs reversal): the return of the first part of the UTC day (or of the previous m hours / the previous 1-3 days)
  predicts the following hours (momentum) or the opposite (reversal).
* Counter-forces (stated up front, the prior is a NULL): Firi costs 0.90% per side (0.70% fee + 15 bps half spread + 5 bps slippage);
  a 1-hour in/out round trip costs 1.8% and a calendar window that trades every day or every week pays that every time, so a gross effect
  of a few bps cannot survive; all hour-window and funding-window configs trade daily. Calendar effects are well known and typically
  arbitraged or unstable; 127 weekday subsets and 1137 configs per asset label are a massive multiple-testing set; one historical path;
  ex post survivor assets.

## 2. Expected sign
Net Sharpe vs vol-matched buy-and-hold: expected NEGATIVE for the hourly/funding blocks (cost-dominated: turnover up to 2 x 24 or 2 x 72
side-trades per day is possible), about zero or negative for DOW/TOM/MOY blocks, and about zero for flow/volume blocks. Family-wide expectation: NULL after
deflation; a null result is valid and likely. Where a sign is required for a config: "in" windows expect +, "out" windows expect + only if
the avoided window is a drag; `sign=+1` is momentum, `sign=-1` reversal / contrarian.

## 3. Assets, intervals, data
Asset labels (3): `BTC`, `ETH`, `EW6` = mean (1/6 each) of six single-asset books with identical parameters (BTC, ETH, BNB, XRP, ADA, LTC;
each book has its own signal, own state and own entry cost; an asset not yet tradable is cash). SURVIVORSHIP (ASSUMPTION): assets are ex post
survivors; biases upward (EW6 only). Prices: Binance USDT (USDT = USD).
Two engines, one config set:
* DAILY engine (blocks B, C, E, F, G-dmom, H): UTC daily bars from `data.close` / `data.ohlcv` (Binance daily; close before the Binance listing from
  CoinMetrics PriceUSD, volume NaN there). `weights[t]` is held over day t, `ret[t] = close[t]/close[t-1] - 1` (`data.returns`).
* HOURLY engine (blocks A, D, G-sess, G-hmom): Binance spot 1h bars (`data/spot_intraday`, bars labelled by OPEN time, hence the bar at hour h
  covers [h, h+1)), gap hours reindexed to the full hourly grid with close forward-filled (zero return inside a gap), no bar before the first
  or after the last raw bar (flat). Hourly files start 2017-08-17 (BTC, ETH), BNB 2017-11, LTC 2017-12, ADA 2018-04, XRP 2018-05: books are flat before that.
  Daily gross of an hourly book = compounded return of the hourly path with w in {0,1} (exact): expm1(sum_h w_h * log1p(r_h)); daily
  turnover = sum_h |w_h - w_{h-1}| over the 24 bars (hour 0 compares with hour 23 of the previous day); exposure = mean_h w_h.
* The taker-flow block (E) uses hourly files aggregated to UTC days (sum of `taker_buy_base`, `volume`, `quote_volume`, `trades` over the hours present);
  the value of day t is known at the end of day t and is used with lag1. Publication lag: Binance spot klines are exchange data available at bar close; 1 bar lag.
Search rows <= 2023-12-31 23:00 UTC; analysis window 2018-01-01..2023-12-31; rows before (loop start 2017-01-01) are warm-up only. Hard truncation via `data.truncate`.
The config set is data independent (never depends on data length).

## 4. Timing, positions, costs (exact)
* Decision for bar t uses ONLY the calendar (date/hour known in advance; no price) or rows <= t-1 (`lag1`; hourly: bars closed before hour t; daily: day t-1).
* Long/flat spot, weight in {0,1} per book, no leverage, no shorts, carry 0. `Net = gross - turnover*0.0090` via `TrialSet.from_gross`.
* Rows before 2018-01-01 are cropped BEFORE turnover (entry from cash on 2018-01-01 pays the cost).
* A book is flat on any bar whose previous close is NaN (asset not yet available).
* Trend filter `sma200` (blocks A, B, C, D, H): the config may hold only on days where `close[t-1] > SMA200(close)[t-1]` of the DAILY close
  (min_periods 200), applied to all hours of day t. `none` = no filter.
* `EW6` = arithmetic mean of the six books' daily gross, turnover and exposure.

## 5. Signal definitions
Weekday numbering Monday=0..Sunday=6 (UTC date of the held day); `dom` day of month; `dim` days in month.
* A `hod_in` / `hod_out`: hours h with (h - s) mod 24 < L are the window; `in` holds in the window, `out` holds outside it.
* B `dow`: mask in 1..127, bit i set = hold on weekday i.
* C `tom_in` / `tom_out`: window day = (dom > dim - pre) OR (dom <= post); `in` holds in the window, `out` outside it.
* D `fund_all` (settlements f in {0,8,16}) / `fund_00` (f in {0}): window hours = (f + a + j) mod 24 for j in 0..L-1, hold in the window.
  (a in {-4,-2,-1,0,1,2}: a=0 starts with the bar opening at the settlement time, after the settlement).
* E taker-flow (daily): `tbr = taker_buy_base / volume` per day.
  * `tbr_z` : z = (tbr - mean_n(tbr)) / std_n(tbr) (ddof 1, trailing n days incl. the day); long on day t+1 if sign*z_t > thr.
  * `imb` : imb_n = (2*sum_n(taker_buy_base) - sum_n(volume)) / sum_n(volume); long on t+1 if sign*imb_t > thr.
  * `tsz` : average trade size = quote_volume/trades; z of its log over n days; long on t+1 if sign*z_t > thr.
  sign +1 = momentum (aggressive buying -> long), sign -1 = contrarian.
* F volume-price (daily): obv_t = cumulative sum of sign(close_t - close_{t-1}) * volume_t (NaN volume counts 0; invariant to the start level for all uses here).
  pu_n = close_t > close_{t-n}; ou_n = obv_t > obv_{t-n}. Models: `obv_up` (ou_n), `obv_confirm` (ou_n and pu_n), `obv_bulldiv` (ou_n and not pu_n),
  `obv_nobear` (not (not ou_n and pu_n), i.e. exit only on a bearish divergence), `obv_sma` (obv_t > SMA_n(obv)_t). Decision at close t, hold day t+1.
  `vsurge`: trigger_t = volume_t / mean(volume_{t-n..t-1}) > thr AND sign*ret_t > 0 (sign +1 up-day surge, -1 down-day surge); hold the h days after the trigger
  (w_t = max(trigger_{t-h..t-1})). Requires volume known (Binance era); otherwise False.
* G intraday momentum / reversal:
  * `sess` (hourly): at hour s of day t, r_first = close[s-1 hour of t]/close[last hour of t-1] - 1 (return of hours 0..s-1 of the same UTC day); trigger
    if sign*r_first > thr; hold hours s..s+h-1 (h = 0 means until the end of the UTC day, 24-s hours; h=4 truncated at the day end).
  * `hmom` (hourly): trailing return over the m closed hours ending at the previous bar, r_m = close[h-1]/close[h-1-m] - 1; trigger_h = sign*r_m > thr;
    hold h hours after the trigger (w_h = max(trigger_{h-H+1..h})), H = hold.
  * `dmom` (daily): r_n = close[t-1]/close[t-1-n] - 1; hold day t if sign*r_n > thr.
* H calendar-seasonal (daily): `moy_in` / `moy_out` (n = month 1..12; hold in / outside that month), `qtr_in` / `qtr_out` (n = quarter 1..4),
  `halv` (days since the last halving, halvings 2012-11-28, 2016-07-09, 2020-05-11 only: window [30a, 30(a+L)) days since, hold inside),
  `hol_in` / `hol_out` (windows id 1: Dec 24-Dec 31, id 2: Dec 24-Jan 2, id 3: Dec 15-Jan 5; hold in / outside).

## 6. Grids (fixed now; no additions after seeing results)
Per asset label (cores 1137); 3 labels => **N = 3411 planned**. Param keys: block, model, n, m, h, s, mask, thr, sign, filt, asset.
* A hod: model {hod_in, hod_out} x s in {0,2,...,22} (12) x L in {1,2,3,4,6,8,12} (7) x filt {none,sma200}      = 336   (hourly)
* D funding: model {fund_all, fund_00} x a in {-4,-2,-1,0,1,2} x L in {1,2,4} x filt {none,sma200}              = 72    (hourly)
* B dow: mask in 1..127 x filt {none,sma200}                                                                  = 254   (daily)
* C tom: model {tom_in, tom_out} x (pre,post) in {0,1,2,3,5}^2 minus (0,0) (24) x filt                         = 96    (daily)
* E flow: tbr_z n {5,10,20,50,100} x thr {0,0.5,1} x sign {+1,-1} = 30; imb n {1,3,5,10,20,50} x thr {0,0.01,0.03} x sign = 36;
  tsz n {10,20,50} x thr {0,1} x sign = 12                                                                    = 78    (daily, filt none)
* F volume: obv_up/confirm/bulldiv/nobear x n {5,10,20,50,100} = 20; obv_sma n {10,20,50,100,200} = 5;
  vsurge n {10,20,50} x thr {1.5,2,3} x sign {+1,-1} x h {1,3,5} = 54                                         = 79    (daily, filt none)
* G intraday: sess s {6,8,12,16} x h {0,4} x thr {0,0.01,0.02} x sign = 48; hmom m {1,3,6,12,24,48} x H {1,6} x thr {0,0.01} x sign = 48 (hourly);
  dmom n {1,2,3} x thr {0,0.02,0.05} x sign = 18 (daily)                                                      = 114
* H seasonal: moy_in/moy_out n 1..12 (24), qtr_in/qtr_out n 1..4 (8), halv a {0,3,6,12} x L {3,6,12,18} (16), hol_in/hol_out id 1..3 (6),
  each x filt {none,sma200} for the (24+8+16+6)=54 -> 108                                                      = 108   (daily)
Core total 336+72+254+96+78+79+114+108 = 1137. N = 1137 x 3 = **3411** (hourly cores 504, daily cores 633), config ids in params order
(block order A, D, B, C, E, F, G(sess, hmom, dmom), H; config inner; asset label innermost). All counted as trials; none dropped; configs that never trade stay
as flat columns (meta.failed). Many configs are near duplicates (e.g. hod_in L=12 vs hod_out L=12 complement, windows sharing hours), so N_eff << N_raw.

## 7. Look-ahead and integrity tests (declared)
* Perturbing all prices/volumes after a cut date must leave all returns up to the cut unchanged (test with random multipliers on the future).
* `assert_causal` at several cuts: regenerating on truncated data reproduces earlier returns.
* Unit tests of each signal family against naive loop implementations; grid counts and unique param hashes; weights_for reproduces stored returns for daily configs.
* Sanity outputs only (NaN rate, exposure range, turnover); NO ranking, no Sharpe table, no best-config inspection.

## 8. Weights for the TEST/tax phase
`weights_for` is implemented for DAILY-engine configs (single and EW6) and reproduces the stored returns exactly. HOURLY-engine configs (intraday switching
cannot be expressed as daily held weights) raise NotImplementedError: a finalist from those blocks fails the MASTER integrity check and cannot be
tax-tested (declared limitation, same as families `trend` and `mean_reversion`).

## 9. Limitations (stated up front)
Single historical path; ex post asset list; Binance USDT as proxy for Firi; market orders only (no maker discount, no limit fills); no intrabar paths;
hourly gaps forward-filled; the halving block has 2 cycles; turn-of-month block is informed by an earlier look (declared in the header);
a null result does not prove absence of an edge.
