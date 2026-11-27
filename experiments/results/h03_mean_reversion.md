# Result: h03_mean_reversion (daily + hourly + intraday momentum-vs-reversal)

**Verdict (all three pre-registered sub-hypotheses): NO_PROFITABLE_STRATEGY. Every one failed the pre-declared VALIDATION
criteria, so the TEST split (2024-01-01..) was never touched (registry: no test_lock for any h03 id).**

Prereg files (written before any run; sha256 unmodified since first sight): `experiments/prereg/h03_mean_reversion.md`,
`h03_mean_reversion_1h.md`, `h03_intraday_momrev.md`. Code: `cre/hypotheses/h03_mean_reversion*.py`, `h03_intraday_momrev.py`;
tests `tests/test_h03_mean_reversion.py` (causality via `assert_causal`, truncation property, future-shock look-ahead test, behavioural
tests, OU half-life check; full suite 88 passed). Raw per-run output: `h03_mean_reversion.json` (daily; the runner's daily .md was overwritten by this combined report),
`h03_mean_reversion_1h.{md,json}`, `h03_intraday_momrev.{md,json}`; descriptive sensitivity: `h03_sensitivity.{py,md}`.
No amendment was needed; no config was added or changed after seeing results. Trials counted toward DSR: 64 (24 + 24 + 16,
family `mean_reversion`).

Data (EMPIRICAL): Binance spot BTC/ETH USDT, 2017-08-17..2026-11-26, daily (resampled from 1h) and hourly; ECB USD/NOK; no FX fallback.
Selection: max mean Sharpe on TRAIN (..2021-12-31), preset `firi`, 22% FIFO tax, 100k NOK, market orders. Equal-weight mean over BTC/ETH.

## Results by sub-hypothesis (EMPIRICAL, simulated, net of Firi costs and tax)

| id | TRAIN-chosen config | TRAIN Sharpe | VAL Sharpe | VAL net CAGR | VAL B&H CAGR (BTC/ETH) | VAL maxDD | VAL round trips | criteria failed |
|---|---|---|---|---|---|---|---|---|
| h03_mean_reversion (1d, 24 cfg) | RSI(20), enter RSI<30, exit RSI>50 | 0.35 | -0.04 | -6.5% | 0.2% / -16.9% | 45.6% | 3.5 | Sharpe, CAGR, maxDD, round trips |
| h03_mean_reversion_1h (1h, 24 cfg) | RSI(168h), RSI<30 | 0.10 | -0.71 | -0.0% | 1.3% / -16.4% | 0.1% | 0 | Sharpe, CAGR, round trips (never traded) |
| h03_intraday_momrev (1h, 16 cfg) | reversal, n=24h, k=2, hold 24h | 0.05 | -1.15 | -33.5% | 1.3% / -16.4% | 57.3% | 41.5 | all except round trips |

The "excess vs buy-and-hold" criterion passed for the two sparse rules only because buy-and-hold was negative in 2022-23 (and
for the 1h rule because it sat in cash); it is not evidence of skill. Selected TRAIN Sharpes (0.05-0.35) are already far below the
0.5 bar and are the maximum of a 16-24 config search (selection bias is upward).

## Whole grid (descriptive, TRAIN/VALIDATION only; `h03_sensitivity.md`)

* Daily grid, net of Firi costs and tax: only 6/24 configs had positive TRAIN Sharpe and 4/24 positive VALIDATION Sharpe; median
  net CAGR -14.8% (TRAIN) and -13.1% (VAL). With zero costs and no tax, 20/24 (TRAIN) and 18/24 (VAL) have positive Sharpe but
  median CAGR ~0 and best Sharpe 0.52/0.60: **EMPIRICAL: the gross edge, where it exists, is small and is wiped out by the
  0.70%/side fee plus spread**; the rule is mostly flat so cannot compete with B&H in the TRAIN bull (B&H 69% CAGR).
* Hourly grid: net Sharpe positive for 1/24 (TRAIN) and 0/24 (VAL) under Firi; median net CAGR about -50%. Zero-cost median
  Sharpe about 0. **EMPIRICAL: no gross reversion edge at 1-7 day z-score/band scale on hourly bars.**
* Intraday mom/rev: gross (zero-cost) TRAIN Sharpe is positive for 16/16 configs (median 0.89) for BOTH momentum and reversal. This is
  mainly long-only market beta in a rising sample (B&H Sharpe much higher; VAL gross median 0.09), not evidence of predictability:
  momentum and reversal variants look alike, so the sign of the intraday effect is not identified here. After Firi costs and tax
  0/16 configs are positive in VALIDATION (median CAGR -78%). Fees alone make hourly trading impossible (40-90 round trips per
  asset in 2 years at ~1.5-2% round trip cost each).
* Limit orders (maker fee, offset 0 or 10 bps, fill probability 0.7, full fill) cut the losses (e.g. daily VAL median net CAGR
  -13.1% market vs -9.5% limit; intraday VAL -77.8% vs -68.2%) but no scenario turned any median or the chosen config positive,
  and the fill model has no adverse selection (filled limit buys are disproportionately the losers), so these numbers are an
  optimistic bound. Kraken_base/Kraken_10k were marginally better than Firi for the daily grid, none profitable.
* Capital (10k/50k/100k NOK) changes results only in the third decimal (the Firi preset has no size-dependent fee; the 69 NOK fixed
  withdrawal is the only fixed cost). Drawdown throttle 10/20/30% lowered maxDD for the daily chosen config (45.6% -> 26.0% VAL)
  and the intraday one (57.3% -> 27.1%) but turned TRAIN CAGR negative for the daily rule and did not make any config meet the
  Sharpe/CAGR criteria (descriptive, no selection).

## Interpretation (honest)
* Hypothesis falsified in this sample under its own pre-declared criteria: **no short-horizon mean-reversion or intraday
  reversal/momentum rule survives realistic Norwegian-venue costs and tax** (EMPIRICAL, BTC/ETH, 2017-2023, single path).
* Consistent with the stated PRIOR (trend persistence, high fees, long/flat only), but not a proof that reversion does not exist
  gross of costs: the zero-cost daily grid shows a small positive Sharpe (best 0.5-0.6) that I do not claim is significant (no CI
  computed for the gross grid; 24 correlated configs; ASSUMPTION: noise).
* The TEST period was kept pristine: 2024+ was not looked at. Nothing here supports spending the one-shot TEST lock on h03.
* Limitations: long/flat only (no short leg, no perpetuals); no stops, time stops or vol targeting (not pre-registered); OU gate
  uses a crude AR(1) fit; 4h/15m bars, SOL/XRP and altcoin cross-sectional reversal untested; Binance USDT proxy prices;
  limit-fill model optimistic; hourly RSI(168) rule never traded in VALIDATION (RSI never <30), so that sub-result is "no
  signal", not "bad signal". Published-research references in the prereg are recalled, not re-verified (ASSUMPTION).

## Skeptic review
Reviewer: independent skeptic (did not edit strategy or prereg; ran no git commands).

* Prereg integrity (EMPIRICAL): sha256 of the three prereg files equals the registry `prereg` rows; each prereg row precedes its runs; no `amendment` rows; file mtimes precede result files. Registry has exactly 48+48+32 TRAIN runs and 2+2+2 VALIDATION runs for h03; no `test` runs and no h03 `test_lock` (only h00 has one). TEST was not used.
* Look-ahead (EMPIRICAL): I re-implemented Wilder RSI(20) with the enter<30 / exit>50 state machine independently. It matches `H.signal` exactly on BTC and ETH daily. With the signal applied at the close of t and filled at open t+1, gross Sharpe is BTC/ETH 0.36/0.46 on TRAIN and 0.09/-0.14 on VALIDATION. These are consistent with the author's net-of-cost picture, with no sign of leakage. The 26 h03 tests pass, including truncation and future-shock tests.
* Cherry-picking: none found. The selection rule is prereg-fixed and the chosen config (RSI 20) is the TRAIN maximum. The sensitivity script is descriptive and uses TRAIN/VALIDATION only.
* DSR trial count 64 = 24+24+16 is correct for the family, but it is moot because TEST was never run.
* Weaknesses and overstatements:
  1. The daily chosen config has only about 3.5 round trips in VALIDATION (about 6 per asset in TRAIN, 5 years). Its failure is a power failure as much as a refutation. "Falsified" holds only for the pre-declared long/flat rules on BTC/ETH, not for mean reversion in general. The sentence "no short-horizon mean-reversion rule survives realistic costs and tax" should be read as "none of these 64 long-only configs".
  2. The 1h VALIDATION Sharpe of -0.71 with 0 trades is an artifact of the fixed 69 NOK withdrawal cost on a flat equity curve (net return -0.069%). It is not evidence about the signal. It should be read as "no signal".
  3. The TRAIN Sharpes of the chosen configs (0.05-0.35) are noisy maxima over correlated grids. The "gross edge exists" language rests on no CI.
  4. Limit-order results rest on an optimistic fill model, and the author flags this. The 22% tax is applied with FIFO and carry-forward, which is realistic for Norway, but the Binance-USDT proxy and the Firi 0.70%/side fee are ASSUMPTIONS that dominate the result (high-turnover configs lose mostly to fees, not to the signal).
  5. Survivorship is low (BTC/ETH only), but the 2017-2021 TRAIN is a single strong bull path, so the "cash vs B&H" comparison there is dominated by beta.
  6. The daily runner .md was overwritten by the combined report, so the raw output is in the .json only (a reproducibility nit).
* Verdict: the result is trustworthy for what it claims, which is that the pre-registered long/flat configs do not clear the VALIDATION bar after Firi costs and tax. Conclusion adjusted: NO_PROFITABLE_STRATEGY for these specific rules and venue costs. This is not a general refutation of mean reversion, and the daily result is underpowered.
