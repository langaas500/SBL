# search_vol_regime: pre-registration of family `vol_regime` for MASTER_search

Written BEFORE any code of `cre/search/families/vol_regime.py` was run and before `experiments/search/vol_regime.parquet` exists.
Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline, trial accounting all apply unchanged).
Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. Nothing in this file is tuned on results; no
result has been looked at. Planned N = 15094 configurations; no additions or removals without an AMENDMENT (counts as extra trials).

## 1. Hypothesis and economic rationale (ASSUMPTION, not established here)

Volatility is persistent and (in equities, EMPIRICAL in the literature, not verified here) negatively related to subsequent
risk-adjusted return: high-vol states are bear/crash states, low-vol states are drift states. The hypotheses are:

1. **Low-vol regime holding** (`rv_rank`, `ewma_var_ratio`, `hmm_lite`, `drawdown_regime`, `state_subset`): being long only when realised vol
   is low relative to its own long history, or when a regime filter says "calm", improves Sharpe versus a vol-matched buy-and-hold
   (expected sign +1 for the "low" side, because the vol-matched benchmark is penalised less by avoiding the high-vol tail; a "high" side is
   included as the mirror-image trial and is expected ~0 or negative).
2. **Compression to expansion breakouts** (`compress_break`, `keltner`, `vol_expansion`, `shock`): after a period of range/vol
   compression, a price breakout starts a directional move that is captured by a long entry (expected sign +1 for trend-aligned
   breakouts, ~0 after cost for fast variants; the unfiltered control c = 999 isolates the value of the compression filter).
3. **Trend-state x vol-state** (`state_subset`, `vol_expansion`): trend is more reliable in one vol state; the 15 non-empty subsets of the
   four (trend up/down) x (vol high/low) states are all tried (mask 15 = always long is a buy-and-hold control, it counts as a trial).
4. **Implied vol (DVOL, BTC and ETH only)**: DVOL level/percentile, implied-minus-realised ratio (variance risk premium proxy) and
   DVOL spikes as risk-off or risk-on signals (expected sign: high DVOL = fear = flat is favourable; contrarian high-DVOL buying is the mirror trial).

Prior (ASSUMPTION): the family-level expectation is a NULL result after deflation; most configurations are expected net-negative or
indistinguishable from the vol-matched benchmark. All variants (also the ones expected negative) are trials on purpose.

## 2. Data (EMPIRICAL facts from the catalog)

* Daily: `base.load_search_data()` (Binance {A}USDT 1d; before the Binance listing close = CoinMetrics PriceUSD reference rate, where
  open/high/low are NaN and are replaced by the close of that bar, declared convention). Assets: the 20 base default assets
  BTC, ETH, BNB, XRP, ADA, LTC, EOS, TRX, XLM, ETC, LINK, DOGE, SOL, DOT, AVAX, MATIC, ATOM, NEO, DASH, ZEC (survivorship ASSUMPTION: chosen ex post;
  this biases per-asset results upward and can only make a null more robust). Interval: daily only (the family is about long windows).
* DVOL: `cre.datasets.derivatives.load_dvol(BTC|ETH, "1d")` (Deribit 30d implied-vol index, % points; available from 2021-03-24), passed through
  `data.truncate`. Catalog caveat: DVOL is a recomputed index without vintage. A daily bar labelled D covers day D; its close is known at the
  end of D. Conservative convention: the DVOL value used for the position over day t is the close of bar t-2 (the label is moved
  forward by one extra day, on top of the standard one-bar lag). Before 2021-03-24 + warm-up the DVOL configs are flat (zero return) and keep the full T.
* Search period: ONLY rows <= 2023-12-31; stored window 2018-01-01..2023-12-31 (T = 2191). Earlier rows are warm-up only. A signal that is not yet
  defined (NaN: lookback not filled, asset not yet listed) is flat (weight 0). Rolling windows require the full window (min_periods = window).
* Costs: Firi 0.0090 per side applied by `TrialSet` (net = gross - turnover x 0.0090). Long/flat spot only, weights in [0,1] per asset, no leverage,
  no shorts, no funding/borrow. Basket weights sum to <= 1.

## 3. Common definitions

`C,H,L` close/high/low (H/L fall back to C if NaN). `r_t = C_t/C_(t-1) - 1`. `rv_n(t)` = rolling std (ddof 1, window n, full window) of r.
`TR_t` = max(H-L, |H-C_(t-1)|, |L-C_(t-1)|); relative range `R_t = TR_t / C_(t-1)`. `ATR20` = Wilder ATR of TR in price units (ewm alpha 1/20, adjust False, min_periods 20).
`SMA_n`, `EMA_n` (span n, adjust False, min_periods n). `Q_q(x, L)` = rolling quantile q (linear) of x over the last L values including t (min_periods L).
All signals are computed at the close of day t from rows <= t and the weight HELD over day t+1 is the signal of day t (one-bar lag, `weights[t] = signal[t-1]`).
NaN signal means weight 0. Unit tests include a look-ahead test (changing all data from t0 on does not change weights up to t0) and the runner's `assert_causal`.

## 4. Models and parameter grids (fixed now; round numbers)

Per asset, 710 configurations in the following order (rule specs in this table order, parameters nested in the listed order, first axis slowest):

| # | model | rule | grid | n |
|---|---|---|---|---|
| A | `rv_rank` | x = rv_n. Low side: in-state if x < Q_q(x,L); high side: in-state if x > Q_q(x,L). Weight 1 in-state else w_off | n in {10,20,30,60,90}; L in {180,365,730}; q in {0.25,0.5,0.75}; side in {low,high}; w_off in {0,0.5} | 180 |
| B | `compress_break` | ratio = mean(R,s)/mean(R,l); compressed = min over the last 10 days of ratio < c. State machine, start flat: enter when C > max(H over previous N days) AND compressed; exit when C < min(L over previous max(2,N//2) days). c = 999 = control without compression filter | (s,l) in {(5,20),(5,60),(10,30),(10,60),(20,90)}; c in {0.5,0.7,0.85,999}; N in {10,20,50} | 60 |
| C | `keltner` | (meta column `n_ma`) state machine, start flat: enter when C > EMA_n + k ATR20; exit when C < EMA_n ("mid") or C < EMA_n - k ATR20 ("lower") | n in {10,20,50,100}; k in {1,1.5,2,3}; exit in {mid,lower} | 32 |
| D | `vol_expansion` | ratio = rv_s/rv_l; expansion: ratio > r, contraction: ratio < 1/r; long if (state) AND C > SMA_tn, else flat | (s,l) in {(5,20),(5,60),(10,30),(10,60),(20,90)}; r in {1.0,1.25,1.5}; tn in {20,50,100,200}; mode in {expansion,contraction} | 120 |
| E | `state_subset` | volhigh = rv_v > Q_0.5(rv_v, L); up = C > SMA_tn; state = 2 up + volhigh in {0..3}; long iff bit `state` of `mask` is set | v in {20,60}; L in {365,730}; tn in {50,100,200}; mask in 1..15 | 180 |
| F | `hmm_lite` | two-state Hamilton filter on r_t, zero-mean Gaussian emissions with sd_lo = Q_0.25(rv_20,L), sd_hi = Q_0.75(rv_20,L) (both shifted one day, so no use of r_t in its own emission), symmetric persistence `stay`, prior P(high)=0.5 at start; pi_t = P(high | r_<=t). Low side: long if pi_t < thr; high side: long if pi_t > thr | L in {365,730}; stay in {0.95,0.98,0.99}; thr in {0.3,0.5,0.7}; side in {low,high} | 36 |
| G | `ewma_var_ratio` | v_t = EWMA of r^2 (alpha 1-lam, adjust False, min_periods 30); score = sqrt(v_t / mean(r^2 over L)); below: long if score < thr; above: long if score > thr | lam in {0.94,0.97,0.99}; L in {180,365,730}; thr in {0.8,1.0,1.25}; side in {below,above} | 54 |
| H | `drawdown_regime` | dd = C / max(C over L) - 1 (full window); long if dd > -x; "lowvol" additionally requires rv_30 < Q_0.5(rv_30, 365) | L in {90,180,365}; x in {0.1,0.2,0.3,0.5}; volfilter in {none,lowvol} | 24 |
| I | `shock` | sigma = EWM std (span 30, min_periods 30) of r, lagged one day; up shock: r_t > k sigma; down shock: r_t < -k sigma. up_long: long for h days after an up shock (h=1 means the day after); down_flat: long except flat for h days after a down shock | k in {1.5,2,3}; h in {1,3,5,10}; mode in {up_long,down_flat} | 24 |

Total per asset: 180+60+32+120+180+36+54+24+24 = 710.

Scopes:
* Daily single-asset: the 20 assets: 20 x 710 = 14200.
* Daily basket `B7`: equal weight 1/7 over {BTC, ETH, BNB, XRP, ADA, LTC, SOL}, each leg running the same single-asset rule with weight (rule weight)/7
  (an unlisted asset sits in cash; turnover and gross are exact sums over legs): 710.
* DVOL block, own-asset trading with the asset's own DVOL (BTC with BTC DVOL, ETH with ETH DVOL), 92 specs each, 2 x 92 = 184:

| model | rule | grid | n |
|---|---|---|---|
| `dvol_rank` | x = DVOL (lagged as in section 2); low: long if x < Q_q(x,L); high: long if x > Q_q(x,L); weight 1 in-state else w_off | L in {90,180,365}; q in {0.25,0.5,0.75}; side in {low,high}; w_off in {0,0.5} | 36 |
| `dvol_vrp` | ratio = DVOL / (100 rv_n sqrt(365)); above: long if ratio > thr; below: long if ratio < thr | n in {10,20,30,60}; thr in {0.9,1.0,1.1,1.25}; side in {above,below} | 32 |
| `dvol_change` | chg = DVOL / DVOL[m days ago] - 1; calm: long if chg < x; spike: long if chg > x | m in {1,3,7}; x in {0.05,0.10,0.20}; mode in {calm,spike} | 18 |
| `dvol_trend` | long if C > SMA_tn AND DVOL <= Q_q(DVOL,365) | tn in {50,100,200}; q in {0.5,0.75} | 6 |

**Planned N = 14200 + 710 + 184 = 15094.** Configs that are flat (never trade) or whose asset/DVOL data are absent stay as flat columns with the
`failed` flag (declared: failed = data absent or the config never took a position in the window). Config ids are `vol_regime:{i:05d}` in the
order: single assets in the list order above (each 710 specs), basket, DVOL BTC, DVOL ETH.

## 5. What is NOT done here

No ranking, no selection, no PnL inspection. Only sanity checks are allowed after generation: share of NaN-filled days, exposure range
[0,1], number of failed/never-trading configs, determinism (sha256 stable on re-run), causality, `weights_for` reproduction.
Known limitations: many configs are near-duplicates (the ONC clustering in MASTER handles N_eff); the 2018-2023 sample holds a few vol regimes only;
DVOL configs are active only from 2021 and have few independent regime changes; survivorship in the asset list.
