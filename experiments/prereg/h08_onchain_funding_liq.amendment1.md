# Amendment 1 to h08_onchain_funding_liq (data-fact corrections only; written BEFORE any h08 backtest result was seen)

The prereg file itself is NOT edited (sha256 stays). Corrections of factual statements about data coverage, found when the
loaders were first run (no strategy numbers had been computed): no parameter, grid, criterion or rule changes; no extra trial.
* Binance funding archive in the cache starts 2020-01-01 (not 2019-09) and ends 2026-10-31 (monthly archive only up to the last
  full month). From 2026-11-01 funding is NaN after a 3-day forward fill, so the `fund` filter is inactive (= LONG) for the last
  ~3-4 weeks of the TEST period.
* Open interest (Binance `metrics`): BTC from 2020-09-01, ETH only from 2021-12-01. With the 365-observation minimum, the
  ETH `oi` filter is inactive (= LONG) until ~2022-12 (i.e. all of TRAIN and most of VALIDATION), BTC `oi` until ~2021-09.
* Fear & Greed cached 2018-02-01..2026-11-27. CoinMetrics on-chain BTC 2010.., ETH 2015-07.. (flows start 2011 / 2015-08).
