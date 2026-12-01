# search_trend: pre-registration of family `trend` for MASTER_search

Written BEFORE any code of `cre/search/families/trend.py` was run and before `experiments/search/trend.parquet` exists.
Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline, trial accounting all apply unchanged).
Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. Nothing in this file is tuned on results;
no result has been looked at.

## 1. Hypothesis and economic rationale (ASSUMPTION, not established here)

Long/flat trend-following (time-series momentum, breakout, moving-average crossover) on crypto spot earns a net-of-cost edge relative to
a volatility-matched buy-and-hold because (a) crypto flows (retail attention, leverage cycles, slow institutional adoption) may create
positive autocorrelation at weeks-to-months horizons; (b) trend rules cut exposure in long drawdowns (convex payoff), improving
risk-adjusted return even when CAGR does not beat buy-and-hold in a rising sample.

**Expected sign: +1 for slow rules (>= 50 days) on liquid large caps in terms of Sharpe/drawdown vs. buy-and-hold; ~0 or negative for fast
rules and for all hourly rules after Firi costs (0.90% per side).** Prior openly stated (ASSUMPTION): most configurations are expected to
be net-negative or indistinguishable from the vol-matched benchmark, and the family-level expectation is a NULL result after deflation.
No frequency cap is imposed, the fast variants are included as trials on purpose (they count toward N).

## 2. Data (EMPIRICAL facts from the catalog, applied by the loader)

* Daily: `base.load_search_data()` (Binance {A}USDT 1d; before the Binance listing the close is the CoinMetrics PriceUSD reference
  rate, where open/high/low are NaN). For high/low-based rules a NaN high or low is replaced by the close of that bar (declared
  convention; it only affects pre-listing history of some assets).
* Hourly (1h): `cre.datasets.spot_intraday.load_binance(<A>USDT, "1h")`, passed through `data.truncate` (rows <= 2023-12-31 23:00 UTC),
  reindexed to the complete hourly grid, gaps forward-filled (zero return in a gap). The hourly bar labelled `h` has return
  `close[h]/close[h-1]-1`; the position over bar `h` is decided with rows <= `h-1` (lag of ONE bar). Daily return of a config =
  sum over the 24 bars of the day of `w_h * r_h` (arithmetic aggregation of the hourly P&L, ASSUMPTION: no intraday compounding of
  partial weights); turnover of the day = sum over its 24 bars of `|w_h - w_(h-1)|`, so every intraday switch pays Firi costs.
* Search period: ONLY rows <= 2023-12-31; stored window 2018-01-01..2023-12-31 (T = 2191). Earlier rows are warm-up only. A
  configuration that cannot trade early in the window (asset not yet listed, lookback not yet filled) is flat there and keeps the
  full T (MASTER section 3). NaN signal => flat (weight 0).
* Survivorship (ASSUMPTION/EMPIRICAL): the asset list is the base default list chosen ex post (assets that survive or were large);
  Binance USDT prices are a proxy for Firi prices. This biases per-asset results UPWARD and can only make a null result more robust.
* Costs: Firi 0.0090 per side applied by `TrialSet` (net = gross - turnover*0.0090); no funding/borrow (long/flat spot only, no shorts,
  no leverage, weights in [0,1] per asset; basket weights sum to <= 1).

## 3. Rules (all long/flat, decided at the close of bar t-1, held over bar t)

Windows are in BARS of the interval (daily: days; hourly: hours). `C,H,L` are close/high/low (H/L fall back to C if NaN).
MA_n is SMA(n) (rolling mean, min_periods=n) or EMA(span=n, adjust=False, min_periods=n) depending on parameter `ma`.

1. `ma_cross`: signal = 1 if MA_fast > MA_slow else 0, fast < slow, `ma` in {sma, ema}.
2. `price_ma`: price-vs-MA with hysteresis band b. State machine, start flat: enter (1) when C > MA_n*(1+b), exit (0) when C < MA_n*(1-b),
   otherwise keep the previous state. b = 0 is the plain price-above-MA rule. `ma` in {sma, ema}.
3. `donchian`: state machine, start flat. Enter when C > max(H over the previous n bars), exit when C < min(L over the previous m bars),
   m = max(2, round(n*exit_frac)), exit_frac in {0.25, 0.5, 1.0}. "Previous" excludes the current bar.
4. `ewmac` (Carver): raw = (EMA_f - EMA_s) / (C * sigma_d), slow = ratio*fast, ratio in {2, 4}; sigma_d = EWM std (span 32 days;
   hourly: 768 bars) of bar returns times sqrt(bars per day) (i.e. a daily-equivalent volatility), min_periods = span. Mode `binary`:
   weight = 1 if raw > 0; `cont1`: weight = clip(raw, 0, 1); `cont3`: weight = clip(raw/3, 0, 1). No scalar is estimated from data.
5. `supertrend`: standard Supertrend on (H+L)/2 with Wilder ATR (EWM alpha=1/n, adjust=False, min_periods=n), multiplier m;
   long while the trend state is up, flat while down; start flat until the ATR is defined.
6. `atr_channel`: state machine, start flat: enter when C > MA_n + k*ATR, exit when C < MA_n - k*ATR, ATR = Wilder ATR with period 14 days
   (hourly: 336 bars); `ma` in {sma, ema}.
7. `tsmom`: signal = 1 if C/C[n bars ago] - 1 > 0 else 0.

All rules use only rows <= t-1 for the position held over t. Unit tests include a look-ahead test (modifying all future data leaves
all past weights unchanged) and the runner's `assert_causal` is run at 2021-06-30.

## 4. Parameter grids (fixed now; round numbers; NO additions after the first run, any addition is an AMENDMENT)

| model | daily grid | hourly grid | n per asset |
|---|---|---|---|
| ma_cross | ma in {sma,ema}; fast in {3,5,10,20,30,50,75,100}; slow in {10,20,30,50,75,100,150,200,300}; fast<slow (51 pairs) | fast in {6,12,24,48,96,168,336,720}; slow in {24,48,96,168,336,720,1440,2160,4800}; fast<slow (51 pairs) | 102 |
| price_ma | ma in {sma,ema}; n in {10,20,30,50,75,100,150,200,300}; band in {0,0.01,0.02,0.05,0.10} | n in {24,48,96,168,336,720,1440,2160,4800}; same bands | 90 |
| donchian | n in {5,10,20,30,40,50,75,100,150,200,300}; exit_frac in {0.25,0.5,1.0} | n in {12,24,48,96,168,336,720,1440,2160,4800,7200}; same exit_frac | 33 |
| ewmac | fast in {2,4,8,16,32,64}; ratio in {2,4}; mode in {binary,cont1,cont3} | fast in {12,24,48,96,192,384}; same ratio, mode | 36 |
| supertrend | atr_n in {7,10,14,20,30,50}; mult in {1,1.5,2,3,4,5} | atr_n in {24,48,96,168,336,720}; same mult | 36 |
| atr_channel | ma in {sma,ema}; n in {20,50,100,200}; k in {0.5,1,2,3} | n in {48,168,720,2400}; same ma, k | 32 |
| tsmom | n in {5,10,20,30,60,90,120,180,250,365} | n in {24,48,72,168,336,720,1440,2160,4320,8760} | 10 |

Total per (asset, interval): 339 configurations.

Assets / scopes:
* Daily single-asset: the 20 base default assets BTC, ETH, BNB, XRP, ADA, LTC, EOS, TRX, XLM, ETC, LINK, DOGE, SOL, DOT, AVAX, MATIC, ATOM,
  NEO, DASH, ZEC: 20 x 339 = 6780 configs.
* Daily basket `B7`: equal-weight 1/7 across {BTC, ETH, BNB, XRP, ADA, LTC, SOL}, each leg running the same single-asset rule with weight
  (rule weight)/7 (an unlisted asset sits in cash): 339 configs. Cost and turnover are the sums over legs (exact).
* Hourly single-asset: BTC, ETH, BNB, XRP, ADA, LTC, SOL (the 7 majors with a 1h file in `data/spot_intraday`): 7 x 339 = 2373 configs.
* Hourly basket `B7` (same 7): 339 configs.

**Planned N = 6780 + 339 + 2373 + 339 = 9831 configurations** (hourly assets absent from the data would stay as flat configs, never
removed). Config ids are `trend:00000 .. trend:09830` in the order: daily single (asset order above, model order of the table),
daily basket, hourly single, hourly basket. The grid does not depend on the data (config set is data-independent, as the causality
check requires). Many configurations are highly correlated (clones across windows and across assets); N_eff handles this at the
global level, and this family reports N honestly rather than a reduced count.

## 5. Output and what is NOT done

* Output: `experiments/search/trend.parquet` (+ `.meta`, `.turnover`, `.exposure`, `.info.json`, `.trials_ever.txt`) written by the
  runner/saver; net of Firi costs; no configuration dropped; failures remain as flat columns.
* Sanity checks only (NaN rate, exposure range, shape, causality, uniqueness of ids). No ranking, no winner inspection, no per-config
  Sharpe table, no selection by this author. Selection happens only through the global decision rule of MASTER_search.
* Weights for the TEST/tax phase: `weights_for` is implemented for DAILY configurations (single and basket). For HOURLY configurations
  it raises `NotImplementedError` (daily weights cannot reproduce intraday-switching returns to 1e-8), so an hourly finalist
  cannot be tax-tested and would fail on that basis. This is a declared limitation, decided now.

## 6. Falsification / acceptable outcomes

Not rejected: positive sign for slow daily rules. Rejected (per the global rule): no configuration reaching DSR(N_eff) > 0.95 and
DSR(N_raw) > 0.95 with Sharpe above its vol-matched buy-and-hold, PBO < 0.5, SPA and reality-check p < 0.05. Zero finalists from this
family is an acceptable and expected outcome.

## 7. Known limitations (stated up front)

One historical path (2018-2023: two bull/bear cycles); ex-post survivor assets; a BTC bull-dominated window flatters buy-and-hold
CAGR; iid-based DSR is optimistic under volatility clustering; configurations are not independent; hourly bars use USDT-pair prices
and do not model intra-bar fills beyond the 0.90% per-side cost; the sum-aggregation of hourly P&L ignores intraday compounding of
partial weights (small).

```json
{
  "id": "search_trend",
  "family": "trend",
  "planned_n": 9831,
  "per_asset_interval": 339,
  "daily_single_assets": 20,
  "hourly_single_assets": 7,
  "basket": "B7: BTC,ETH,BNB,XRP,ADA,LTC,SOL equal weight 1/7",
  "search_end": "2023-12-31",
  "cost_per_side": 0.009,
  "expected_sign": "+ for slow daily rules, ~0/- otherwise; family expectation: null"
}
```
