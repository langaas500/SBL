# search_derivs_signals: pre-registration of family `derivs_signals` for MASTER_search

Written BEFORE any code of `cre/search/families/derivs_signals.py` was run and before `experiments/search/derivs_signals.parquet` exists.
Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline, trial accounting apply unchanged).
Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. No result of this family has been looked at.
Planned N = 8720 configurations. No additions or removals without an AMENDMENT (counts as extra trials, all old param hashes stay in N_raw/N_eff).
Nothing is ranked or selected in this step; only NaN rate and exposure range are sanity-checked.

## 1. Hypotheses and economic rationale (ASSUMPTION, not established here)

Perpetual-futures data describe leverage and positioning of the marginal crypto trader. The spot long/flat investor can use them only as a
timing signal for the spot position (no perp trading, no funding paid or received: spot has no carry). Every signal is tried in BOTH
directions, because the sign is not known ex ante:

1. **Funding rate (level, z-score, percentile extreme, change)**. High positive funding = crowded leveraged longs. Contrarian reading
   (expected sign: flat when funding is extreme-high, long when it is extreme-low/negative, i.e. capitulation) versus confirming reading
   (funding as a sentiment/demand proxy: long when funding is high). Expected sign in the literature is mixed; prior = ~0 net of cost.
2. **Premium index** (perp price vs index, from 1d premium klines): same logic as funding, instantaneous rather than 8h-settled.
3. **Taker buy/sell ratio** (futures 1d klines, taker_buy_volume / (volume - taker_buy_volume)): aggressive buying pressure.
   Confirming (momentum of flow) versus contrarian (exhaustion).
4. **Open interest** (BTC, ETH only): n-day change z-score, level z-score, and the 4 price-direction x OI-direction quadrants
   (price up/OI up = new longs; price up/OI down = short covering; price down/OI up = new shorts; price down/OI down = long liquidation).
   All 14 non-empty proper subsets of the quadrants are tried as long-sets (mask 1..14, mask 15 = buy-and-hold is NOT included).
5. **Long/short ratios** (BTC, ETH only; global accounts, top-trader accounts, top-trader positions, and the top-trader-minus-crowd spread):
   crowd positioning, contrarian versus confirming; "smart money minus crowd" spread.
6. **DVOL** (Deribit 30d implied vol, BTC and ETH): level z-score and change z-score; expected sign: high DVOL = fear. Overlaps with
   family `vol_regime` (its dvol rules); overlap is accepted and handled by N_eff clustering.
7. **Composites** (BTC, ETH): "crowding" (funding z high AND OI change z high) and "capitulation" (funding z low AND OI change z low).
8. **Market-wide funding** (mean of per-asset funding z-scores over the 20 listed perp assets) applied to BTC and ETH spot.

Prior (ASSUMPTION): the family-level expectation is a NULL result after deflation. All variants, also those expected negative, are trials on purpose.

## 2. Data (EMPIRICAL facts from docs/data/datakatalog.md, checked on disk)

* Spot: `base.load_search_data()`; the 20 default assets (survivor choice, ASSUMPTION; biases upward, can only make a null more robust). Weights in [0,1] per asset;
  basket "B7" = equal weight 1/7 of BTC, ETH, BNB, XRP, ADA, LTC, SOL, each leg running its own rule (missing leg = cash). Long/flat, no leverage, no shorts.
* Funding: `binance_um_funding/{A}USDT` (settlement-stamped, point-in-time; intervals 1/2/4/8 h; the daily funding of calendar day D is the SUM of the rates of settlements stamped in D).
  All 20 default assets have >= 1100 pre-2024 days (first listing 2020-01..2020-10). Annualised % = daily mean x 365 x 100. EOS, NEO, DASH, ZEC: funding only (no premium/klines/metrics files).
* Premium and taker: `binance_um_premiumIndexKlines_1d` (close) and `binance_um_klines_1d` (taker buy volume), 16 assets (all default assets with files and >= 1100 pre-2024 days):
  BTC, ETH, BNB, XRP, ADA, LTC, TRX, XLM, ETC, LINK, DOGE, SOL, DOT, AVAX, MATIC, ATOM. Bars are stamped at OPEN time; bar D is known at the end of D.
* Metrics (OI, long/short ratios): `binance_um_metrics_5m` BTCUSDT, ETHUSDT only (from 2020-09-01). The 22-symbol 1h metrics start 2021-12-01 (only 2 pre-2024 years):
  NOT used (not enough history). Daily OI = last non-NaN snapshot of day D (coin units); daily ratios = mean of the day's snapshots.
* DVOL: `deribit_dvol_1d` BTC, ETH (from 2021-03-24); daily close of label D.
* NOT used, with reason: okx_rubik_* (2026 only), Hyperliquid/dYdX/Kraken Futures/Bitfinex/Gate/Bitget/OKX funding (start 2023 or later, or months only), BVOL (2023-06+),
  options EOH (2023-05..10), liquidation snapshots (2023-06+), Deribit funding (BTC/ETH only, would duplicate Binance funding), cm_funding (coin-margined, duplicate).
* Lags (catalog): funding, premium, klines-taker: the day-D aggregate is used for the position over day D+1 (one-bar lag). OI, long/short ratios (published next day, may be
  back-snapped) and DVOL (recomputed index, no vintage): an extra one-day shift, the value labelled D is first usable for the position over day D+2 (identical to vol_regime's DVOL convention).
  The quadrant rule uses the spot price shifted by the same extra day so that price and OI refer to the same date.
* All frames pass through `data.truncate` (search rows <= 2023-12-31, asserted). Search window 2018-01-01..2023-12-31, T = 2191; derivatives configs are flat before data availability
  plus warm-up and keep the full T. Undefined signal (NaN) = flat. Roll windows: min_periods = ceil(0.8 x window).
* Costs: Firi 0.0090 per side by `TrialSet`; no funding/carry (spot long/flat).

## 3. Common definitions

`x(D)` = feature on day D. Daily funding sum `f_D`. `m_n = rolling mean of f over n days x 365 x 100` (annualised %). z-score `z(y, L) = (y - mean_L(y)) / std_L(y)` (window includes D; std ddof 1; std = 0 gives NaN).
Percentile rank `rank(y, L)` = fraction of the last L values (including D) that are <= y_D. Tails: `above` is `x >= thr` for rank, `x > thr` otherwise; `below` is `x <= thr` for rank, `x < thr` otherwise.
Action `act`: `long_when` = weight 1 when the condition holds, else 0; `flat_when` = weight 0 when the condition holds, else 1 (NaN feature gives 0 in both).
Gate `gate`: `none` or `sma100` (weight multiplied by 1[C_D > SMA100(C)_D] of the traded asset; the gate is applied only to BTC, ETH and basket B7 configurations of a group, other assets have gate = none).
Held weight over day t = signal of the last usable label (one-bar lag, plus the extra day for OI/LS/DVOL groups). Look-ahead unit test: changing all raw inputs from label d0 on does not change weights up to d0+1 (+2 for lagged groups).

## 4. Grids (fixed now; round numbers)

Threshold sets used below: `Z6` = above {0.5, 1, 2} and below {-0.5, -1, -2} (6 thresholds); both actions {long_when, flat_when}.

Group F (funding), 174 base specs per asset:
| feature | grid | n |
|---|---|---|
| `f_level` m_n (annualised %) | n in {1,7,30}; above {10,20,40}, below {0,-10}; act 2 | 30 |
| `f_z` z(m_n, L) | n in {1,7}; L in {30,90,180}; Z6; act 2 | 72 |
| `f_rank` rank(m_n, L) | n in {1,7}; L in {90,365}; above q {0.8,0.9,0.95}, below {0.2,0.1,0.05}; act 2 | 48 |
| `f_chg` m_n - m_m (annualised %) | (n,m) in {(3,14),(7,30),(14,60),(7,90)}; above {0,10}, below {-10}; act 2 | 24 |

Group P (premium) `p_z`: z(mean_n of premium close, L): n in {1,7}; L in {30,90}; Z6; act 2 = 48 specs. Group T (taker) `t_z`: z(mean_n of log taker ratio, L): same grid = 48 specs.
Group O (open interest, BTC/ETH), 224 specs: `oi_chgz` z of the n-day % change of OI (coins), n in {1,3,7,14}, L in {60,180}, Z6, act 2 = 96; `oi_levz` z(mean_n log OI, L), n in {1,7}, L in {90,180,365}, Z6, act 2 = 72;
`oi_quad` n in {3,7,14,30}, mask in 1..14 (1 = price up & OI up, 2 = price up & OI down, 4 = price down & OI up, 8 = price down & OI down; long when the current quadrant is in the mask) = 56.
Group L (long/short, BTC/ETH), 192 specs: `ls_g_z` (log global account ratio), `ls_ta_z` (log top-trader account ratio), `ls_tp_z` (log top-trader position ratio), `ls_sp_z` (log top-trader position ratio minus log global ratio):
each z(mean_n y, L), n in {1,7}, L in {60,180}, Z6, act 2 = 48 per feature.
Group D (DVOL, BTC/ETH), 144 specs: `dv_z` z(mean_n log DVOL, L), n in {1,7}, L in {30,90,180}, Z6, act 2 = 72; `dv_chgz` z of the m-day log DVOL change, m in {1,3,7}, L in {60,180}, Z6, act 2 = 72.
Group C (composites, BTC/ETH, gate none), 120 specs: `crowd` = [z(m_n, 90) > a] AND [oi_chgz(m days, L=90) > b], n in {3,7}, m in {3,7}, a in {0.5,1,1.5}, b in {0,0.5,1}, act 2 = 72;
`capit` = [z(m_n, 90) < -a] AND [oi_chgz(m days, 90) < -b], n in {3,7}, m in {3,7}, a in {0.5,1}, b in {0,0.5,1}, act 2 = 48.
Group M (market funding, BTC/ETH, gate none), 72 specs: `mkt_fz` = mean over the 20 funding assets (available at D, >= 3) of z(m_n, L): n in {1,7}, L in {30,90,180}, Z6, act 2.

## 5. Configuration count (order in the matrix)

1. Funding: 20 single assets in DEFAULT_ASSETS order (BTC, ETH x gates {none, sma100} = 348 each; 18 others 174 each) = 696 + 3132, then basket B7 (gates both) 348 -> 4176.
2. Premium: 16 assets in the order above (BTC, ETH x 2 gates = 96 each; 14 others 48) = 192 + 672, then basket B7 96 -> 960.
3. Taker: same structure -> 960.
4. Open interest: BTC, ETH x 224 x 2 gates -> 896.
5. Long/short: BTC, ETH x 192 x 2 gates -> 768.
6. DVOL: BTC, ETH x 144 x 2 gates -> 576.
7. Composites: BTC, ETH x 120 -> 240.
8. Market funding: BTC, ETH x 72 -> 144.

Total N = 4176 + 960 + 960 + 896 + 768 + 576 + 240 + 144 = **8720**. Configs whose data are absent (asset not in data, or an empty feature) stay in the matrix as flat columns with `failed = True`.
Configs that never take a position also stay (flagged failed, never dropped). Heavy near-duplication across n/L/threshold neighbours is intended; N_eff clustering accounts for it.

## 6. Reporting and discipline

Only sanity checks are produced in this step: NaN rate, exposure range, active-day counts. No Sharpe ranking, no winner selection. The family is evaluated in the pooled MASTER decision rule
(DSR with N_eff and N_raw, PBO, SPA/RC) exactly as pre-declared; finalists (if any) are run once on TEST via `weights_for`, which reproduces the stored returns to 1e-8.
Known limitations: 2020-2023 only (about 3.5 years of funding, 2.3 years of DVOL), few independent regimes; survivor assets; Binance USDT perp data as a proxy; DVOL/metrics have no vintage.
