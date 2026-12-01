# search_cross_section: pre-registration of family `cross_section` for MASTER_search

Written BEFORE any code of `cre/search/families/cross_section.py` was written or run and before `experiments/search/cross_section.parquet`
exists. Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline and trial accounting apply
unchanged). Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. Nothing here is tuned on results; no
strategy return of any configuration has been computed or seen. (EMPIRICAL note on author knowledge: before writing this file the author
inspected only DATA QUALITY of the CoinMetrics/universe tables: coverage, ticker names, and the existence of a handful of
single-day price discontinuities listed in section 5. No return of any rotation rule was computed.)

## 1. Hypotheses and economic rationale (all ASSUMPTION, none established here)

Cross-sectional rotation: each decision day rank the tradable coins by a score and hold the top-k, equal weighted, long only, in cash
otherwise. No shorting, no leverage (weights sum to <= 1).

* H-xmom (sign +): relative strength persists over weeks to months (slow diffusion, attention chasing, herding into winners).
* H-xrev (sign +): very short-horizon (1-14 day) losers rebound because of liquidity provision / overreaction; expected to be eaten by costs.
* H-lowvol (sign +) and H-highvol (sign -): the low-volatility / lottery effect (investors overpay for lottery-like payoffs), if it
  exists in crypto, favours low-vol coins. Both signs are in the grid, the high-vol sort is the opposite bet.
* H-size (sign: small > large in the literature, uncertain in crypto): size premium. Both directions are trials.
* H-liq: liquidity / illiquidity premium; both directions trials. H-vshock: unusual volume (attention) predicts reversal (high shock,
  sign -) or continuation; both directions trials.
* H-high (sign +): proximity to the rolling high (52-week-high style anchoring); the far-from-high sort is the opposite bet.
* Placebo: two random-score sorts (`rand1`, `rand2`) with the identical pipeline, as an internal negative control. They are trials and
  count toward N like everything else.
* Gates: BTC trend gates (BTC close above its 100d or 200d simple moving average, else cash) and an absolute-momentum filter (a pick
  is held only if its own 30d return is > 0). Rationale: altcoin rotations lose most of their money in market-wide bear phases.
* Counter-forces (stated up front): Firi cost 0.90% per side; thin books for non-top-10 coins (price impact is NOT modelled,
  ASSUMPTION); equal-weight alt baskets have 0.58-0.66 pairwise correlation and -75..-81% drawdowns (prior project result); an earlier
  single-point rotation (`xs1_gated_top20_mom30_rotation`) failed validation. Family-level expectation: NULL after deflation.
  Expected Sharpe sign vs vol-matched BTC buy-and-hold: ~0 or negative for most configurations.

## 2. Data (EMPIRICAL facts from docs/data/datakatalog.md, applied by the loader)

* Prices: CoinMetrics community daily `PriceUSD` (fallback `ReferenceRateUSD`) from `data/spot_daily_wide/coinmetrics/<asset>.parquet`
  via `data.panel("coinmetrics", assets)` (hard-truncated at 2023-12-31). Close-only reference rates, revised vintage (catalog:
  not point in time; lag >= 1 day is respected because every decision at the close of day d only affects the weight held over d+1).
  Binance/Kraken execution prices differ (ASSUMPTION: proxy). Day label = end-of-day value.
* Universe, market cap and volume: `data/spot_daily_wide/universe/pit_top150_daily.parquet` (point-in-time top-150 by market cap, cleaned
  of stables/wrapped/dups, INCLUDES dead coins). Columns used: `rank_core`, `mcap`, `volume_usd`. A decision on the close of day d uses
  the row of day d (known at the close of d) for the position held over d+1, i.e. `universe_at(d+1, lag_days=1)`; a unit test checks the
  wide universe equals `data.universe_at`.
* Search window: rows <= 2023-12-31; stored 2018-01-01..2023-12-31 (T = 2191); earlier rows (from 2016-01-01) are warm-up only. All
  configurations start in cash on 2018-01-01 and the first day is a refresh day for every configuration (entry costs are paid).
* Survivorship: REDUCED but not removed. The wide universe includes dead coins as long as they are in the PIT top-150; the `kraken` and
  `firi` filters use FIXED ex-post lists of today's venues (see section 3): they remove coins that were never or are no longer listed
  there, which is a survivor/look-ahead bias that flatters the `kraken`/`firi` configurations (ASSUMPTION; biases UPWARD, so it can only
  make a null result more robust). There is no point-in-time Firi/Kraken listing history on disk.
* Tradability: Firi lists only a handful of markets (data on disk: ADA, BTC, ETH, SOL, XRP, USDC, plus LTC and DOT in the manifest), Kraken
  has a wider list; the `wide` universe (Binance-like) is NOT executable on Firi/Kraken and is kept as a reference configuration set.

## 3. Rules (decision at the close of day d, weight held over d+1; every quantity uses rows <= d)

Universe filters (static venue lists are constants in the code, fixed now):
* `wide`: no venue filter. `kraken`: asset is in the frozen 195-coin list of assets with a Kraken spot market file on disk
  (USD/USDT/USDC/EUR quote, XBT->BTC, XDG->DOGE) that also appear in the PIT table up to 2023. `firi`: {btc, eth, sol, xrp, ada, ltc, dot}.
* Within the venue-OK coins with a price on day d, rank by PIT market cap (`rank_core` order) and keep the top-U (`U` in {10, 20, 50};
  `firi`: U = 7 = all seven).
* Liquidity floor (all configurations, fixed): 30-day median of `volume_usd` (min 20 obs) >= 1,000,000 USD.
* A coin is eligible only if its score is finite (full history available). Ineligible coins are never held at a refresh.

Scores (higher = better; top-k by score, ties broken by alphabetical asset order). `ret(L,s)_d = P_{d-s}/P_{d-s-L} - 1` on the cleaned price
(section 5); `sd_w` = std of the last w daily returns; `V_w` = mean of `volume_usd` over the last w days:
* `mom` L in {7, 14, 30, 60, 90, 180} x skip s in {0, 7}: `ret(L, s)`. (12)
* `momra` L in {30, 90}: `ret(L,0) / sd_L`. (2)
* `rev` L in {1, 3, 7, 14}: `-ret(L,0)`. (4)
* `lowvol` w in {30, 90}: `-sd_w`; `highvol` w in {30, 90}: `+sd_w`. (4)
* `small` / `large`: `-log mcap_d` / `+log mcap_d`. (2)
* `liqhi` / `liqlo` w in {30, 90}: `+/- log V_w`. (4)
* `vshockhi` / `vshocklo` (a,b) in {(7,90), (3,30)}: `+/- log(V_a / V_b)`. (4)
* `nearhigh` / `farhigh` w in {30, 90, 180}: `+/- P_d / max(P_{d-w+1..d})`. (6)
* `rand1`, `rand2`: a deterministic hash of (seed id, day number, crc32 of the ticker) mapped to (0,1); truncation-stable. (2)
Total 40 sort definitions.

Pick sets (25 per sort): venue `wide` and `kraken`, each with (U, k) in {10:(2,3,5), 20:(2,3,5,10), 50:(2,3,5,10)} = 11 sets; `firi`: U=7,
k in {1,2,3} = 3 sets. Equal weight 1/k per pick; if fewer than k coins are eligible the remainder is cash (weights sum to < 1).

Rebalance (refresh) `rebal` in {1, 7, 30} days: a refresh happens when `(days since 1970-01-01 of d) mod rebal == 0` (a fixed absolute
calendar phase, independent of the data end => truncation stable), on the very first day, and on the day a gate turns on. On a refresh
day the picks are recomputed (and, for the abs gate, picks with own `ret(30,0) <= 0` are dropped to cash). Between refreshes the holdings DRIFT
(buy-and-hold; no free daily rebalancing). Gate `g` in {none, btc_ma100, btc_ma200, abs30}: `btc_maN`: BTC close_d > SMA_N(BTC close)_d
(NaN => off); when off the whole portfolio is cash (sold on that decision day, costs paid).
Dead/missing prices: a held coin whose price is missing keeps return 0 until the next refresh, when it is dropped (ASSUMPTION; 10 coins
in the table die before the end of 2023).

Configuration count: 40 sorts x 25 pick sets x 3 rebal x 4 gates = **12,000** configurations; ids `cross_section:00000..11999`, param
order sort (outermost), pick set, rebal, gate (innermost). Every one is a trial; none is dropped; flat/never-trading configs stay as
columns. Parameters recorded in meta: `sort`, `p1`, `p2`, `venue`, `U`, `k`, `rebal`, `gate`.

## 4. Cost and accounting

Net = gross - turnover * 0.0090 (TrialSet, Firi 0.70% + 15 bps + 5 bps, market orders, no price impact; ASSUMPTION: unrealistic for
non-top-20 coins). The turnover stored is the EXACT traded amount `sum |target_after_trade - drifted_before_trade|` (not the difference of
held weights), so drift is not charged. Gross = sum of held weights times same-day returns, exact for buy-and-hold between refreshes.
Cash earns 0. No carry. Tax is applied only to finalists (cre/tax.py). Known limitation: `runner.returns_from_weights` charges
|w_t - w_{t-1}| on held weights (it would charge drift); a finalist of this family therefore needs a runner hook to reproduce its stored
returns in TEST. This is stated up front, not a result.

## 5. Data hygiene rule (fixed now)

A daily return above +900% is a price-base discontinuity (observed: `apt`, `tao_bittensor`, `meme`, `core`, `rook` on listing/contract
days), not a tradable return: such a day's return is set to 0 and the cleaned price series is rebuilt from cleaned returns (so signals and
returns are consistent). Returns of -99.9% (LUNA, CORE) are kept. Missing returns are 0. Counts are reported in the info/meta.

## 6. Checks

Unit tests: grid size 12,000 and unique param hashes; look-ahead test (perturbing all rows after a cut leaves every decision up to the cut
unchanged); `base.assert_causal` at several cuts; universe equals `data.universe_at`; drift/turnover accounting reconstructed
independently; exposure in [0,1]; `weights_for` reproduces generated returns; kraken list matches disk. Sanity output only: NaN rate,
exposure range, count of configs with zero active days. No ranking of results, no winner inspection.
