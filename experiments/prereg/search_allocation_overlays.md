# search_allocation_overlays: pre-registration of family `allocation_overlays` for MASTER_search

Written BEFORE any code of `cre/search/families/allocation_overlays.py` was run and before `experiments/search/allocation_overlays.parquet`
exists. Subordinate to `experiments/prereg/MASTER_search.md` (decision rule, cost model, data discipline and trial accounting apply
unchanged). Claim tags: **PROOF**, **EMPIRICAL**, **ASSUMPTION**. A null result is a valid outcome. No result has been looked at; nothing
here is tuned. The grids below are fixed; any addition after the first run is an AMENDMENT (counts as extra trials).

## 1. Hypotheses, rationale, expected sign (all ASSUMPTION unless tagged)

This family holds the passive and allocation-level alternatives, i.e. the things a Norwegian retail investor could do without
"signals", plus mild overlays, plus a NULL block that measures what the best Sharpe looks like when there is no information at all.

1. **Constant mixes and rebalancing (`mix`).** BTC share s in a BTC/ETH sleeve, constant cash fraction, rebalancing rules (never, daily,
   weekly, monthly, quarterly, relative bands). [PROOF] A constant mix of one risky asset with cash has the Sharpe of the asset (scaling
   only), so cash fractions cannot beat the vol-matched buy-and-hold benchmark except through costs and drift; a BTC/ETH mix has diversification
   but BTC/ETH correlation is high. A rebalancing premium (selling winners, buying losers) exists only if relative returns mean-revert;
   costs (0.90% per side) charge every rebalance trade. Expected sign vs vol-matched buy-and-hold: ~0 / slightly negative after cost;
   expected family result: no configuration beats the vol-matched benchmark significantly. Prior from `docs/research/hvordan-tjene-penger.md`
   (EMPIRICAL, explore phase): 20%-band BTC/ETH rebalancing and 50/50 mixes were indistinguishable from buy-and-hold net of cost.
2. **DCA versus lump sum (`dca`).** [PROOF-style argument, ASSUMPTION on drift] With positive expected drift, expected terminal wealth of a
   delayed/staged entry is below lump sum; DCA reduces exposure early and therefore variance/worst-start risk. Expected sign on Sharpe vs
   vol-matched buy-and-hold: ~0 or negative in a rising sample (cash drag while waiting; cash earns 0); the claim tested is that DCA is a risk
   tool, not a return source. Start dates differ (2018..2022), a config that has not started is flat in cash (MASTER section 3).
3. **SMA overlays (`sma`).** Hold the asset while the previous close is above its SMA(n); otherwise cut to a risk fraction rf (0 = park in
   cash). Rationale: slow trend filters cut exposure in long drawdowns (convex payoff); expected sign +1 on drawdown and ~0 to slightly + on
   Sharpe for slow n (>= 100) in this sample, negative for fast n after costs. The family-level expectation is NULL after deflation.
4. **Drawdown overlays (`dd`).** Cut exposure to rf when the asset is more than thr below its rolling L-day high; re-enter after half of
   the loss is recovered. Rationale: crash-control rule; expected sign ~0 on Sharpe, positive on max drawdown, costs hurt through whipsaw.
5. **Volatility-targeting overlays (`vol`).** Exposure min(1, target / trailing realised vol). Rationale: volatility clusters
   (EMPIRICAL, correlation ~0.7) and risk-managed portfolios may improve Sharpe; long-only cap 1 means the target is only binding in high-vol
   regimes. Expected sign: small + on Sharpe/drawdown, eaten by cost when rebalanced frequently.
6. **Cash/stablecoin parking.** Parking = the cash leg of every overlay (rf = 0 means full parking) and the constant cash fraction of `mix`.
   Cash earns 0 (MASTER section 5). A stablecoin yield is NOT modelled (ASSUMPTION: no riskless yield is claimed; any yield would have to sit
   inside gross returns and is excluded, which keeps weights_for reproducible). Moving to a stablecoin costs the same 0.90% as moving to cash.
7. **NULL block (`null`): random-entry strategies with matched exposure.** Two-state (in/out) random Markov chains independent of all prices:
   the position is a function of a seeded random number stream only, with expected exposure e and mean cycle length C matched to the
   exposure and switching frequency of the overlays above. They are trials (counted in N). Purpose: the empirical distribution of the best
   Sharpe among N_null = 1152 zero-information strategies (after cost), against which the best real overlay can be compared; the global
   DSR/PBO/SPA machinery then handles the multiple-testing. Expected sign: Sharpe of a null config ~ e x Sharpe of the asset minus cost
   drag; no skill. [PROOF] under the null the cross-sectional dispersion of Sharpe is pure sampling noise.

Family expectation (ASSUMPTION, stated before looking): zero finalists. Passive buy-and-hold variants will have the highest raw returns in a
rising sample but do not beat their own vol-matched benchmark (benchmark c of MASTER section 1); overlays reduce drawdown, not Sharpe.

## 2. Data

* Assets: BTC and ETH daily close from `base.load_search_data()` (Binance {A}USDT 1d; before the Binance listing the CoinMetrics PriceUSD
  reference rate). Search data hard-truncated at 2023-12-31 by `SearchData`; signals use rows <= t-1 for the weight held over day t.
  Warm-up before 2018-01-01 is used for rolling windows only; stored window 2018-01-01..2023-12-31 (T = 2191).
* No other data is loaded (no derivatives, on-chain, macro): no publication lag issues. Survivorship (ASSUMPTION): BTC/ETH are ex-post winners,
  biasing buy-and-hold-like results UPWARD, which can only make a null conclusion more robust.
* Costs: Firi 0.0090 per side (`TrialSet`: net = gross - turnover x 0.0090). No carry, no yield, no borrowing, long-only, weights in [0,1],
  sum of weights <= 1 (the rest is cash at 0 return).

## 3. Exact accounting (drift-aware trades; declared deviation from the "target-weight" convention)

The infrastructure convention charges turnover on changes of the held target weight path, which implicitly makes drift rebalancing free. Because
rebalancing, bands and DCA are exactly the question here, this family simulates a value-based portfolio and charges every actual trade:

* State: asset values x_a and cash c (initial wealth 1, all cash). Day t: V = sum x + c (value at close t-1 prices). Trades at close t-1
  prices bring the portfolio to the weights HELD over day t, held weight h_a = x_a / V; then x_a <- x_a (1 + r_{a,t}); gross_t = sum h_a r_{a,t};
  turnover_t = sum_a |trade_a| / V. Entry from cash on 2018-01-01 pays the cost on day 1. Drift between trades is free. V is tracked on gross
  growth (cost second order, ASSUMPTION).
* A rebalance trade moves ALL assets to the target weights tau_t (full rebalance; no partial leg trading, so no leverage is possible).
* Trigger of a trade on day t (decided with information <= t-1): (i) the first day; (ii) for rules flagged `event`: tau_t differs from tau_{t-1}
  (signal change); (iii) the rule's periodic flag (daily: every day; weekly: Mondays; monthly: day 1 of month; quarterly: day 1 of Jan/Apr/Jul/Oct);
  (iv) relative band: for any asset with tau_a > 0, |d_a - tau_a| > band x tau_a where d is the drifted weight.
* Consequence (declared limitation): the TEST-phase integrity check recomputes costs from the held-weights path with plain |w_t - w_{t-1}| turnover,
  which counts drift as trading and ignores constant-target rebalancing. For configurations where exact and naive turnover differ the check
  would fail, so such a configuration cannot become a tested finalist without a runner change (conservative). `meta` carries the column
  `naive_turnover_max_abs_diff` per config (0 = integrity-compatible). This does NOT affect the search statistics.
* DCA: buys are in cash amounts of initial wealth (1 / n_buys per buy date, split s : (1 - s) between BTC and ETH), capped by remaining cash;
  after the last buy the position is held without rebalancing (drift).

## 4. Rules and parameter grids (fixed now; round numbers; NO additions after the first run)

Leg weights of an asset label: BTC = (1, 0), ETH = (0, 1), MIX = (0.5, 0.5) over (BTC, ETH). For MIX overlays each leg has its own
signal and contributes 0.5 x (leg exposure).

| group | rule | grid | n |
|---|---|---|---|
| `mix` | tau = expo x (s, 1-s), constant | s_btc in {1.0,0.9,...,0.1,0.0} (11); expo in {1.0,0.75,0.5,0.25}; rebal in {none, daily, weekly, monthly, quarterly, band10, band20, band30, band50}; EXCLUDED a priori: expo = 1.0 with s in {0,1} and rebal != none (identical single-asset paths: 16 clones) | 11x4x9 - 16 = 380 |
| `dca` | staged entry from `dca_start`, hold after | dca_start in {2018-01-01, 2019-01-01, 2020-01-01, 2021-01-01, 2022-01-01}; s_btc in {1.0, 0.5, 0.0}; schedule in {lump; weekly buys over M months; monthly buys over M months}, M in {3,6,12,24,36} (weekly: round(52 M/12) buys at 7-day steps; monthly: M buys on the 1st) | 5x3x11 = 165 |
| `sma` | leg exposure = 1 if C_{t-1} > SMA_n(C)_{t-1} else rf; undefined SMA => flat | asset in {BTC, ETH, MIX}; n in {10,20,30,50,75,100,150,200,250,300}; rf in {0, 0.25, 0.5}; rebal in {event, monthly (event plus monthly full rebalance)} | 3x10x3x2 = 180 |
| `dd` | rolling max over L days of C (incl. t-1), dd = C/max - 1; state starts ON; OFF when dd < -thr; back ON when dd > -thr/2; exposure ON 1, OFF rf; event rebalancing | asset in {BTC, ETH, MIX}; L in {90,180,365}; thr in {0.2,0.3,0.4}; rf in {0, 0.5} | 3x3x3x2 = 54 |
| `vol` | leg exposure = min(1, target / (std_L(r) x sqrt(365))) with std over the L returns ending t-1 (ddof 1); undefined => flat; trades ONLY on the periodic flag (and day 1) | asset in {BTC, ETH, MIX}; L in {30, 90}; target in {0.2,0.4,0.6,0.8}; rebal in {daily, weekly, monthly} | 3x2x4x3 = 72 |
| `null` | state s_t in {0,1} from a seeded two-state chain, tau = s_t x leg weights, event rebalancing; mean ON duration e x C, mean OFF duration (1-e) x C, p_out = 1/(eC), p_in = 1/((1-e)C); s_0 ~ Bernoulli(e) | asset in {BTC, ETH, MIX}; e in {0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9}; C in {10,20,50,100,200,400}; rep in 0..7 | 3x8x6x8 = 1152 |

Null generation: each config draws 6000 uniforms from `Family.rng(salt)` with salt = `null|asset|e|C|rep` (the first T are used; the stream
prefix does not depend on T, so the config set and past states are independent of the data length). The null position is a function of
random numbers only (no price information), hence causal by construction; "matched exposure" means matched in EXPECTATION (realised exposure
varies by chain; its range is a sanity output, not a selection variable).

**Planned N = 380 + 165 + 180 + 54 + 72 + 1152 = 2003 configurations**, ids `allocation_overlays:00000 .. 02002` in the order mix, dca, sma, dd,
vol, null (inside a group: axis order as in the table, first axis slowest). The config set does not depend on the data. Many configurations
are clones or near-clones (same asset, neighbouring windows, identical when a rule never fires); N_eff handles this globally and this
family reports N honestly. Configs that never take a position stay as flat columns with `failed = True`.

## 5. Output, checks, and what is NOT done

* Output: `experiments/search/allocation_overlays.parquet` (+ `.meta`, `.turnover`, `.exposure`, `.info.json`, `.trials_ever.txt`),
  config ids and `meta` with all parameters. Net of Firi costs. No config dropped.
* Unit tests (`tests/test_search_allocation_overlays.py`): grid count and unique hashes; engine against a naive scalar loop for every group;
  SMA/dd/vol signals against naive code; DCA buys sum to one; null chain statistics; look-ahead test (changing all data after a cut leaves
  weights and returns up to the cut unchanged); `base.assert_causal`; search-end assertion; weights_for reproduces gross returns.
* NOT done in this step: no ranking, no winner inspection, no Sharpe tables, no DSR/PBO. Only sanity outputs: NaN rate, exposure range,
  turnover range, counts. The measurement of the null distribution of the best Sharpe is left to the global analysis (the null block is in the
  matrix and is addressed by `p_group == 'null'`), computed with the same pre-declared statistics as everything else.
* If a defect is found after the first run, a fix that does not change the config set is documented as a bug fix; any change of the config set
  or of the rule definitions is an AMENDMENT.

## 6. Known limitations

One historical path with two bull/bear cycles; BTC/ETH survivorship; Binance USDT prices as a proxy for Firi prices; cash earns 0 (no deposit
or stablecoin yield, conservative for parked capital); iid-based DSR optimistic under vol clustering; full-rebalance trades slightly overstate
turnover for the MIX overlays when only one leg switches; drift-aware accounting is not integrity-compatible with the naive TEST check (section 3);
start dates of DCA configs are anchored on 1 January of 2018..2022 and are a handful of independent paths.

```json
{
  "id": "search_allocation_overlays",
  "family": "allocation_overlays",
  "planned_n": 2003,
  "groups": {"mix": 380, "dca": 165, "sma": 180, "dd": 54, "vol": 72, "null": 1152},
  "assets": ["BTC", "ETH"],
  "search_end": "2023-12-31",
  "cost_per_side": 0.009,
  "expected_sign": "~0 vs vol-matched buy-and-hold for passive/mix and DCA, slightly + on drawdown for slow overlays, nulls ~0 skill; family expectation: null result"
}
```
