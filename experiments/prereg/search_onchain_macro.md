# search_onchain_macro: pre-registration of family `onchain_macro` for MASTER_search

Written BEFORE any code of `cre/search/families/onchain_macro.py` was run on data and before `experiments/search/onchain_macro.parquet`
exists. Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model 0.0090 per side, data discipline, trial accounting
all apply unchanged). Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. Nothing here is tuned on
results; no result has been looked at. Planned N = 5540 configurations (arithmetic in section 5; asserted in code by a data-free catalog);
no additions or removals without an AMENDMENT (counts as extra trials). The only data looked at before this file was written were
coverage/NaN checks of the raw series (start dates, units, whether a source covers 2018-2023), never returns of any signal.

## 1. Hypothesis and economic rationale (ASSUMPTION, not established here)

Slow-moving state variables might describe when BTC/ETH have positive vs negative expected return, so that holding the asset only when a
gate is "on" (else flat, or half-weight) improves the Sharpe ratio against the vol-matched buy-and-hold. The gate families and the
direction the story would predict (the mirror-image side is ALWAYS also a trial, because the sign is not known ex ante):

| block | features | expected sign of "gate on" (ASSUMPTION) |
|---|---|---|
| on-chain activity | active addresses, transfer count, fees (native) | rising/high activity = adoption = long (+) |
| on-chain valuation | MVRV, MVRV-Z, NVT (count-based; USD-volume based for BTC) | low valuation = long (cheap), high = flat (+ for "below") |
| exchange balances/flows | net exchange flow / market cap (7d, 30d), share of supply on exchanges | outflow / falling exchange share = accumulation = long (+) |
| BTC network | hash rate | rising hash rate = miner confidence = long (+, weak) |
| crypto liquidity | total stablecoin supply, USDT+USDC supply, stablecoin supply ratio (SSR), DeFi TVL | rising stable supply / TVL = liquidity inflow = long (+) |
| sentiment | alternative.me Fear and Greed | contrarian (below = long) at slow horizons, momentum at fast; both sides tried |
| global risk | VIX, SPX, DXY, gold, MOVE, HYG, TLT | calm VIX, rising SPX/HYG, falling DXY = risk-on = long (+) |
| rates and liquidity | DGS10, T10Y2Y, DFF, real yield DFII10, 10y breakeven T10YIE, Fed net liquidity (WALCL - TGA - RRP) | falling real yields / rising net liquidity = long (+) |
| revised macro | CPI, PAYEMS, UNRATE, INDPRO, M2 (ALFRED vintages) | expansion = risk-on; sign ambiguous for crypto (both sides) |
| composites | vote of fixed, direction-by-prior voters (macro, liquidity, on-chain, all) | a diversified gate is less noisy than one series (+) |

Prior (ASSUMPTION): the family-level expectation is a NULL result after deflation. The configurations are heavily correlated (same few
regimes: 2018 and 2022 bears, 2020-21 bull), so the effective number of independent tests is much smaller than N, but the number of
independent regimes in 2018-2023 is also tiny. Most gates will simply detect "bear market" (they are lagged proxies for the price trend).
The vol-matched buy-and-hold is the benchmark, so a gate that only avoids drawdowns at the price of missing upside is expected to fail.

Declared prior contamination (honesty): `experiments/prereg/regime_stablecoin_supply_gate.md` records an earlier exploration on pre-2024
rows (about 110 trials under registry family `explore`) in which the sign of 30/60 day USDT+USDC supply growth beat buy-and-hold. The
stablecoin features here (`stbl`, `stbl2`, `ssr`, windows 30/90 etc.) are therefore NOT clean out-of-sample over 2018-2023; they are
included on purpose and counted as trials. Any "success" of a stablecoin gate must be read with that in mind.

## 2. Data and timing (EMPIRICAL facts from the catalog; every item is a look-ahead control)

Search period ONLY rows <= 2023-12-31; stored window 2018-01-01..2023-12-31 (T = 2191); earlier rows are warm-up. Every frame passes through
`data.truncate` / `data.add_extra`. Weights are `lag1(gate)`: the gate computed from rows <= t-1 is held over day t. On top of that, each
source gets a publication lag L added to its label date d (value usable at row d+L, therefore first held on day d+L+1):

| source | label d meaning | L (days) | note |
|---|---|---|---|
| CoinMetrics community on-chain (BTC, ETH) | revised vintage; MVRV/caps embed same-day close | 2 | catalog: 2 days for revised on-chain / exchange flows |
| blockchain.com est. tx volume USD (NVT, BTC) | revised | 2 | |
| DefiLlama stablecoins, TVL | revised; TVL tiny/erratic before 2019-07-01 | 2 | TVL masked (NaN = flat) for labels < 2019-07-01 |
| alternative.me Fear and Greed | published around 00:00 UTC of day d, vendor-recomputed history | 1 | `fear_greed(available=True)` convention |
| Yahoo VIX, SPX, DXY, GOLD_FUT, MOVE, HYG, TLT (close) | session close of d | 1 | `yahoo(available=True)` convention; unadjusted, only close used |
| FRED daily (DGS10, T10Y2Y, DFF, DFII10, T10YIE), weekly (WALCL, WTREGEN), RRPONTSYD | not revised | `lag_days_conservative` in `sentiment_macro_meta.FRED_META` (1 for all of these) | |
| Fed net liquidity | WALCL - WTREGEN - 1000 x RRPONTSYD (USD mn), each forward-filled <= 14d first | 1 + `xlag` | `xlag` in {0, 14} extra days |
| ALFRED CPIAUCSL, PAYEMS, UNRATE, INDPRO, M2SL | month-end snapshot panels 2010+ | snapshot (vintage) date + 1 + `xlag` | `xlag` in {0, 14} |

ALFRED vintage axis (`vint`): `first` = yoy (UNRATE: level) of each observation using its FIRST-release value, available from the first
snapshot that contains it; `rt` = the yoy (UNRATE: level) of the latest observation inside each snapshot panel, computed from that
snapshot's own (as-then-revised) values. Both are point-in-time at monthly granularity. The latest-vintage FRED files of revised series
(CPI, PAYEMS, M2, UNRATE, INDPRO, NFCI, ...) are NOT used at all (look-ahead by revision). Series NOT used because the disk coverage
cannot serve 2018-2023: ICE BofA spreads (FRED history starts 2023-12-04), Grayscale GBTC (no rows <= 2023), FRED SP500 (from 2016-12),
bitcoin_data/BGeometrics (from 2022-12), NFCI/STLFSI4 (revised, no vintages), ETH NVT in USD (no transfer-value series) and ETH hash rate
(ends at the Merge).

Residual look-ahead that cannot be removed (ASSUMPTION, direction: optimistic): CoinMetrics, DefiLlama (TVL, stablecoin supply), blockchain.com
and Fear and Greed are CURRENT revised vintages; the 2-day lag does not undo later restatements of history. This biases the on-chain,
stablecoin, TVL and F&G blocks UPWARD, so a null result for them is robust and a positive one would be suspect.
Survivorship: BTC and ETH only (both alive; ex-post choice of assets, ASSUMPTION, upward bias on price level but not on gating).

Forward fill: daily market/FRED series <= 10 days, weekly <= 14, on-chain/DefiLlama/F&G <= 7, ALFRED <= 70 days (stale beyond that = NaN =
flat). Rolling windows need the full window (min_periods = window). NaN gate => weight 0 (flat); the number of such days inside the window is
stored in the extra meta column `n_gate_undefined` (`n_nan_filled` stays 0 because undefined gates are turned into flat weights BEFORE the
matrix is built, so that the exit cost is charged correctly). A configuration with zero exposure over the whole window is flagged `failed`
and stays in the matrix as a flat column.
The configuration keeps the full T. No leverage, no shorts, long/flat only, weights in [0,1].

## 3. Gate construction (exact)

Feature x_t = the lagged, forward-filled daily series of a feature variant. Kind `pos` = strictly positive level (mom uses ratio change),
kind `signed` = may be <= 0 (mom uses difference). Gate g_t in {0, 1} (NaN where undefined). Held weight over day t+1:
`w = g_t if on else w_off`, i.e. `w = w_off + (1 - w_off) g`, then `weights[t+1] = w_t` (one-bar lag, `base.lag1`).

Transforms (applied to every feature variant, "STD set", 38 gates):

* `mom` n in {7, 30, 90}: d = x_t / x_{t-n} - 1 (pos) or x_t - x_{t-n} (signed); side `pos`: g = [d > 0]; side `neg`: g = [d < 0]  (6)
* `ma` (s, l) in {(7,30), (30,90), (30,180), (50,200)}: g = [SMA_s(x) > SMA_l(x)] (side `pos`) or [SMA_s(x) < SMA_l(x)] (side `neg`)  (8)
* `rank` L in {365, 730}, q in {0.25, 0.5, 0.75}: Q = rolling quantile (linear) of x over the last L rows incl. t; side `above`: [x > Q],
  `below`: [x < Q]  (12)
* `z` L in {180, 365}, thr in {-1, 0, 1}: z = (x - mean_L)/std_L (ddof 1); side `above`: [z > thr], `below`: [z < thr]  (12)

each with `w_off` in {0, 0.5}  =>  76 configurations per feature variant and asset.

`abs` transform (only for features with a natural scale; side in {above, below}, w_off in {0, 0.5}): g = [x > thr] / [x < thr]:
MVRV thr {1, 1.5, 2, 2.5, 3}; MVRV-Z {0, 1, 2, 3}; net flow 7d and 30d {0}; Fear and Greed {20, 30, 40, 50, 60, 70}; VIX {15, 20, 25, 30, 35};
T10Y2Y {0}.

SLOW set (ALFRED variants only, 10 gates): `mom` n in {90, 180} x side (4); `rank` L = 730, q in {0.25, 0.5, 0.75} x side above/below (6); each x w_off (20).

Composites (`model = vote`): set in {macro, liquidity, onchain, all}; voters are fixed by the economic prior (NOT tuned):
macro = {VIX down-trend, SPX up-trend, DXY down-trend, HYG up-trend}; liquidity = {stbl up, tvl up, netliq (xlag 0) up, fng up};
onchain (asset's own data) = {adr up, txc up, exsh down, nf30 down}; all = union (12 voters). "up/down" means SMA_s > / < SMA_l for the horizon
h = (s,l) in {(7,30), (30,90), (50,200)}. frac_t = mean of the defined voters (at least 2 defined, else NaN). mode `frac`: g = frac (continuous
exposure in [0,1]); `maj`: g = [frac >= 0.5]; `all`: g = [frac = 1]. base in {hold, sma200}: `hold` w = g; `sma200` w = g x [close_t > SMA200_t]
(trend overlay with the gate, same lag). No w_off here. 4 x 3 x 3 x 2 bases x 2 assets = 144.

Controls: constant weight 1.0 (buy-and-hold) and 0.5, for BTC and ETH (4 trials, `model = const`).

Assets: BTC and ETH single-asset (Binance USDT daily, CoinMetrics PriceUSD before listing, `base.load_search_data`); on-chain features are
the asset's own, macro/liquidity/sentiment features are common to both. Interval: daily only.

## 4. Feature variants

On-chain (CoinMetrics, own asset, L=2): `adr` AdrActCnt (pos); `txc` TxTfrCnt (pos); `fee` FeeTotNtv (pos); `mvrv` CapMVRVCur (pos, abs);
`mvrvz` = (CapMrktCurUSD - realized cap)/expanding std of CapMrktCurUSD (min 365 obs) with realized cap = CapMrktCurUSD/CapMVRVCur (signed, abs);
`nf7` / `nf30` = rolling 7 / 30 day mean of (FlowInExUSD - FlowOutExUSD)/CapMrktCurUSD (signed, abs 0; positive = net inflow to exchanges = bearish story);
`exsh` = SplyExUSD/CapMrktCurUSD (pos); `nvtc` = CapMrktCurUSD/TxTfrCnt (pos, count-based NVT proxy). BTC only: `hash` HashRate (pos);
`nvtu` = CapMrktCurUSD / 90d mean of blockchain.com estimated-transaction-volume-usd (pos). BTC: 11 variants, ETH: 9.
Common (both assets): `stbl` DefiLlama total stablecoin USD supply; `stbl2` USDT+USDC USD supply (USDC = 0 before its first record);
`ssr` = BTC CapMrktCurUSD / `stbl`; `tvl` total DeFi TVL; `fng` Fear and Greed (abs); `vix` (abs), `spx`, `dxy`, `gold` (GOLD_FUT), `move`,
`hyg`, `tlt` (Yahoo closes); `dgs10`, `t10y2y` (abs), `dff`, `dfii10`, `t10yie` (signed, FRED); `netliq` with xlag in {0, 14}  =>  19 common variants.
ALFRED: `cpi` CPIAUCSL yoy, `payems` yoy, `unrate` level, `indpro` yoy, `m2` yoy; vint in {first, rt}; xlag in {0, 14}  =>  20 variants (signed, SLOW set).

## 5. Count (asserted by a data-free catalog in the code and in the unit tests)

* on-chain: (11 + 9) variant-assets x 76 = 1520
* common STD: 19 variants x 2 assets x 76 = 2888
* abs: MVRV 20 x 2 + MVRV-Z 16 x 2 + nf7 4 x 2 + nf30 4 x 2 + fng 24 x 2 + vix 20 x 2 + t10y2y 4 x 2 = 184
* ALFRED: 20 variants x 2 assets x 20 = 800
* composites: 144; controls: 4
* **N = 1520 + 2888 + 184 + 800 + 144 + 4 = 5540**

Config ids `onchain_macro:00000 ..` follow this block order (on-chain STD per asset, common STD per asset, abs, ALFRED, composites, controls),
variants then transform grid in the nesting listed above (first axis slowest). Meta (`p_*` columns) carries asset, model, feature, vint, xlag,
transform parameters, side, w_off, base, set, h, mode.

## 6. Cost and carry
Firi 0.0090 per side on all turnover via `TrialSet` (market orders, no impact). Long/flat spot: no funding, no borrow, cash earns 0.

## 7. Verification (unit tests, written with the code)
Catalog count = 5540 with unique parameter hashes; every stored/extras frame <= 2023-12-31; look-ahead tests: (a) replacing all raw data after
a date t0 by noise leaves the weights up to t0 unchanged; (b) a spike inserted at label d in an on-chain/DefiLlama/F&G/Yahoo/FRED/ALFRED
series cannot change any weight before d + L + 1 (their respective publication lag); (c) `base.assert_causal` at cuts 2021-06-30 and
2019-12-31; (d) `weights_for` reproduces the stored returns to 1e-8.

## 8. Falsification / interpretation
No configuration is selected, ranked or inspected here. Winners (if any) are determined only by the MASTER decision rule on the merged
matrix. A family-level null (no config deflates above 0.95 net of Firi costs against the vol-matched benchmark) is the expected outcome.
