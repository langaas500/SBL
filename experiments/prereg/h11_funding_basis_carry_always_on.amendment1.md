# Amendment 1 to h11_funding_basis_carry_always_on (written after the first TRAIN-only run, before any VALIDATION number was produced)

Bug fix, not a parameter change. The first implementation measured the adverse intraday excursion of the short leg as
`margin_at_close - q*(high - close)`, which flags crash days (high far above close because price FELL) as liquidations (ETH 2020-03-13).
Correct: `margin_after_open - q*(high - open)`. Maintenance margin (1 %), the 0.6/1.4 band, grid {mf: 1.0, 0.5}, selection rule and
all validation criteria in the original prereg are unchanged. The original prereg file is untouched (sha256 unchanged); this file is
the only change record. TRAIN results (all 4 grid rows x 2 assets) had been seen before this fix, VALIDATION had not.
The TRAIN rows from the buggy run remain in the registry (same hypothesis id and params, so the trial count is unaffected).

## Amendment 1b (same status: after TRAIN, before any VALIDATION number)
The 1d perp last-trade `high` contains a glitch print (ETHUSDT 2020-03-13 high 323 vs open 107; the spot 1h high that day is 138 and the
1h MARK-price high is 138). Binance liquidates on MARK price, so the liquidation test now uses the daily max of the 1h mark-price
highs (`binance_um_markPriceKlines_1h`), floored at the day's open. P&L, funding and rebalancing still use the daily perp open/close.
Declared in the data-quality-filter spirit of the prereg ("apply the catalog's filters"); no threshold was moved.
