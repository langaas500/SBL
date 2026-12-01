# Datakatalog (revisjon 2026-12-01)

Totalt `data/`: 4 081 495 218 byte (ca. 4,08 GB; budsjettet er 3 GB, se `prune-plan.md`). Ingen filer er slettet eller endret i rådata. Ingen filer var avkortet/korrupte, så `data/quarantine/` er ikke opprettet. Aggregert manifest: `data/manifest/INDEX.json`.

TEST-splitten (2024-01-01 og senere) ligger på disk i alle kategorier. Revisjonen har bare beregnet datakvalitetsstatistikk, ingen avkastninger eller backtester.

Litteraturoppgaven (`docs/research/litteratur.md`) ble IKKE gjennomført: filen finnes ikke. Eksisterende i `docs/research/` er bare `crypto-kunnskapsbase.md`, `forskningsrapport-runde3.md`, `matematikk-kunnskapsbase.md` og `revisjonslogg.md`.

## Oversikt

| Kategori | Størrelse | Filer | Dekning | Verdikt |
|---|---|---|---|---|
| spot_daily_wide | 254 MB | 5 169 | 2009-01-03 til 2026-12-01 | Brukbar med filtre |
| spot_intraday | 1,6 GB | 949 | 2011 til 2026-12-01 | Brukbar (TRAIN) med forbehold |
| nok_fx_firi_kraken | 28 MB | 236 | 1990 til 2026-12-01 | Stort sett brukbar |
| derivatives | 630 MB | 2 283 | 2018-08 til 2026-12-01 | Kjernen brukbar, resten delvis |
| onchain | 100 MB | 1 769 | 2009 til 2026-12-01 | Brukbar (TRAIN) med lag |
| sentiment_macro | 18 MB | 170 | 1871 til 2026-12-01 | Brukbar med forbehold |
| orderbook_trades | 228 MB | 28 (+ metadata) | Spredte hendelsesdager 2022-06 til 2026-11 | DELVIS, ikke brukbar til H05 |
| data/raw | ca. 1,1 GB | | | Kan hentes på nytt (se prune-plan) |

## 1. spot_daily_wide
- Innhold: CoinMetrics 3 560 filer / 3 254 933 rader (2009-01-03 til 2026-12-01, 94,9 MB); Binance 784 filer / 878 678 rader (2017-08-17 til 2026-11-30, 61,4 MB); Coinbase 501 / 571 846 (2015-07-20 til 2026-12-02, 20 MB); Bitstamp 130 / 139 234 (2011-08-18 til 2026-12-01); Kraken 760 / 403 632 (2024-12-11 til, kun 720 dager); CoinGecko 12 filer / 4 359 rader (365 dagers snapshot, kun overlevere). Univers: `pit_top150_daily` 453 715 rader og `mcap_panel_long` 1 349 541 rader (2010-07-18 til 2026-11-30, ingen manglende dager).
- Integritet: alle 5 169 filer lesbare; sha256 og radantall stemmer med manifest.
- Funn (flagget, ikke endret): 240 Coinbase-filer har syntetisk sluttbar datert 2026-12-02 (volum 0, o=h=l=c) som er etter revisjonstidspunktet; 37 539 Coinbase-bar med null volum og flat pris; 2026-12-01-rader er delvise dager (coinbase, bitstamp, kraken, coingecko, coinmetrics; 890 coinmetrics-filer har nesten bare NaN i siste rad); Binance BTTUSDT har negativt volum på 5 rader (2019); AUDUSDT har 1 OHLC-brudd; BGBPUSDC har 107 nullvolumrader; lever­te UP/DOWN-tokens, fiat- og stablepar gir ekstreme bevegelser; hull: coinmetrics 559 filer (115 262 dager), binance 25 filer, coinbase 54 filer. Priser er USD (coinmetrics, coinbase, bitstamp, kraken) eller USDT/BUSD/USDC (binance) uten USDT-til-USD-justering.
- Look-ahead: Coinbase 2026-12-02-barer er fremtid; CoinMetrics er revidert, ikke point-in-time (lag minst 1 dag); universrangering på dag t bruker close på t, bruk `universe_at(lag_days>=1)`; Binance månedsfiler publiseres 1-3 dager etter månedsslutt.
- Survivorship: redusert, ikke eliminert. CoinMetrics (3 560 aktiva) og Binance-arkivet beholder døde mynter, universtabellen beholder døde aktiva (>20 i test). Coinbase, Bitstamp, Kraken og CoinGecko er overlevertinget. Univers dekker bare CoinMetrics-listede aktiva; tynn dekning før 2020.
- Lisenser: CoinMetrics Community CC BY-NC 4.0 (kun ikke-kommersiell, attribusjon); Binance public data, Coinbase, Bitstamp, Kraken, CoinGecko: vilkår gjelder, kun forskningsbruk, videredistribusjon ikke verifisert.

## 2. spot_intraday
- Innhold: 949 parquet-filer, 1 651 474 736 byte. Binance 1h: 875 filer (BTC/ETH fra 2017-08-17 04:00 UTC, siste 2026-11-30 23:00; 577 filer når siste bar, 298 er delistet); Binance 1m: BTCUSDT og ETHUSDT (ca. 4,9 M rader hver, 204 og 182 MB); 34 165 476 Binance-rader totalt. Bitstamp 1h: 21 filer / 1 294 142 rader; Coinbase 20 / 1 305 024; Bitfinex 10 / 770 283 (LTCUSD fra 2013); OKX 6 / 310 243 (2018-01-11 til); Kraken-snapshots 12 filer og Gemini 3 filer (kun 720/1450 barer, ikke historikk). Rå-zip: 5 315 filer, ca. 137 MB (kun 1h-kjerne).
- Integritet: alle 949 parquet lesbare; 5 315 zip bestått testzip; sha256, byte og rader stemmer med manifest. 10 tester bestått.
- Funn (flagget): 14 filer med off-grid tidsstempler 2018-02-09 til 2018-02-11 (forskyvning 28m14,789s i 1h, opp til 20,8s i 1m); AUDUSDT 1h 2020-11-13 04:00 close > high; ca. 40 bar pr. BTC/ETH der 1m-resample avviker fra 1h (0,05 %); 252 883 manglende timebarer i 536 filer (ikke fremfylt); 385 en-bar spike-og-revert-hendelser, de fleste ekte (LUNA, leveraged tokens) bortsett fra Bitfinex LTCUSD 2013; bitstamp_SHIBUSD har gamle pris­er (fylt med null volum); sluttbar for Bitstamp/Coinbase/Bitfinex 2026-12-01 17:00 kan være delvis (loaderen dropper den).
- Look-ahead: barer er merket med OPEN-tid, kjent først ved open + intervall (`available_at()`), bruk shift(1); loaderen håndhever ikke TEST-cutoff, bruk `end=`; USDT regnes som USD; REST-venues slutter ulikt (Binance 11-30 23:00, andre 12-01 16:00/17:00).
- Survivorship: delvis redusert (Binance har delistede symboler; rene slettinger mangler; re-tickere som MATIC til POL er separate serier). Venue-parlister er håndplukket ex post.
- Lisenser: Binance data.binance.vision (vilkår, kun forskning, ikke verifisert åpen lisens); øvrige venues offentlige API-er, kun forskning.

## 3. nok_fx_firi_kraken
- Innhold: Norges Bank FX (USDNOK, SEKNOK, DKKNOK, GBPNOK, CHFNOK 9 302 rader fra 1990-01-02; EURNOK 7 032 rader fra 1999-01-04); ECB 6 serier à 7 210 rader (62 NaN-rader, ikke-TARGET-dager); Bitstamp 1d ca. 117 filer og 1h 14 filer; Kraken 80 snapshot-filer à 720 rader (20 par, daglig fra 2024-12-11); Firi 6 tradefiler à 1 000 trades (korte perioder 2026); 1 orderbook-snapshot 2026-12-01 ca. 18:00Z; gebyrtekster. Totalt 236 filer (ca. 28 MB), 5 tester bestått.
- Funn (flagget): SEKNOK, DKKNOK og CHFNOK er notert i NOK per 100 enheter, men kolonnen heter `nok_per_unit` (100x feil hvis brukt rått); Bitstamp har mange nullvolum-bar (f.eks. AEROEUR 202 av 257); glitch-bar (LTCEUR 2018-10-07, WIFEUR 2024-06-30, SKREUR, SKYEUR m.fl.); Firi-trades har 8-18 % eksakte duplikater uten trade-id; kun ett orderbook-tidspunkt (Firi-spread BTCNOK ca. 157 bps, ETHNOK ca. 133 bps); `ecb_usdnok.parquet` på toppnivå er to handelsdager eldre enn fx/-kopien.
- Look-ahead: fixing for dag D publiseres ca. 14:15 CET men indeksen er D 00:00 UTC, bruk `fx_asof()`; syntetisk NOK-pris (EUR-par x EURNOK) er ikke handlebar.
- Survivorship: Bitstamp/Kraken/Firi-parlister er per 2026-12-01 (overlevere); FX uten problem.
- Lisenser: Norges Bank NLOD 2.0 (attribusjon); ECB fri gjenbruk med kildeangivelse; Bitstamp, Kraken, Firi offentlige API-er, kun forskning.

## 4. derivatives
- Innhold: 2 283 parquet (630 MB). Binance UM funding 1 025 filer / 3,18 M rader (2020-01-01 til 2026-11-30, intervall 1/2/4/8 t varierer); CM funding 49 filer (slutter 2026-06-30, utdatert); UM klines 1d, mark, index og premium 1h for 30 symboler (2020-01-01 til 2026-11-30); metrics 5m BTC/ETH 1,18 M rader (2020-09-01 til) og metrics 1h 22 symboler (2021-12-01 til); BVOL 1m (2023-06-20 til); CM likvidasjonssnapshots 118 filer (2023-06-25 til 2024-10-14); opsjons-EOH 5 filer (2023-05 til 2023-10); Deribit funding (2019-04-30 til), DVOL 1d/1h (2021-03-24 til), futures 1d 628 filer (2018-08-14 til); Hyperliquid funding 235 filer / 5,08 M rader (2023-05-12 til); dYdX (2023-10-26 til), Kraken Futures (2025-11-26 til), Bitfinex status (2025-12-19 til); OKX, Gate, Bitget kun måneder av historikk; Bybit premium 1m 2019-10 til 2020-03.
- Integritet: sha256 og rader stemmer for 2 283 av 2 283. 6 tester bestått (dekker ikke kvalitetsproblemene).
- Funn (flagget): opsjons-EOH har bevisst duplikate tidsstempler (nøkkel (time, symbol)); metrics 5m har 481 nullrader i OI og mange NaN i ratio-kolonner; ICP 1d-klines midt 2022 upålitelige (27 dagers hull, avvik opp til 28 %); NUUSDT har 1 730 dagers hull (re-listing); crash-vikene 2025-10-10 på index/mark bør winsoriseres; premiumindeks er brøkdeler og skal ikke gi avkastninger; funding har ms-jitter, avrund til sekund; Hyperliquid-funding er ca. 1,9x Binance, ikke direkte sammenlignbar; Deribit-daglige barer stemples 08:00 UTC; toppnivåfilene `binance_um_funding_*` og `binance_um_oi_*` er utdaterte dubletter.
- Look-ahead: klines stemplet på OPEN-tid, bruk shift(1); Binance-metrics publiseres neste dag og kan baksnittes, lag minst 1 bar; DVOL/BVOL er rekomputerte indekser uten vintage.
- Survivorship: 30-symbolsettet og 22-symbolsettet er valgt ex post (overlevere); funding (1 025 symboler) inkluderer delistede; Hyperliquid kun dagens univers; Deribit mangler ikke-fredags utløp.
- Lisenser: Binance public archive; Deribit, OKX, Kraken Futures, Gate, Bitget, Bitfinex, Hyperliquid, dYdX, Bybit: offentlige nøkkelfrie endepunkter, vilkår gjelder, ikke videredistribuer. Ikke nåbare: Binance fapi (HTTP 451), Bybit REST (403), BitMEX, CME/CFTC COT, Coinglass/Glassnode (betalt).

## 5. onchain
- Innhold: 1 769 parquet (ca. 100 MB; rå gzip ca. 497 MB per manifest). CoinMetrics 142 filer / 409 736 rader (BTC fra 2009-01-03, ETH fra 2015-07-30, 42 kolonner); Grayscale 28 filer (siste dato 2024-01 til 2026-11); blockchain.com 58 filer / 4,67 M rader; mempool.space 9 filer; bitcoin_data (BGeometrics) 9 filer, kun 2022-12-01 til 2026-11-24 (dekker ikke TRAIN); DefiLlama 1 523 filer / 1,71 M rader.
- Integritet: alle lesbare; manifest oppdatert og stemmer; 22 tester bestått.
- Funn (flagget i revisjonen, ikke ført i manifestet): 250 defillama `tvl_protocols`-filer har 2 rader siste dag med ulik TVL; `pool_hashrate` er langformat; 4 DefiLlama-snapshotfiler har RangeIndex; ca. 87 % av CoinMetrics-statusflagg er `flash` (foreløpig); 106 filer har hull over 30 dager; 52 filer er utdaterte (før 2026-11-01); 453 filer har over 50 % NaN (mange stablecoins 100 % NaN); negativ FeeTotNtv i DCR og XVG; siste dag 2026-12-01 er delvis.
- Look-ahead: alt er nyeste reviderte vintage uten point-in-time; bruk `available_at(df, lag_days>=1)`, helst 2 dager for reviderte kilder og børsstrømmer; prisrelaterte felt (MVRV, markedsverdi) inneholder samme dags close; bitcoin_data har ca. 7 dagers lag på gratisnivå.
- Survivorship: tilstede. CoinMetrics-aktivalisten og DefiLlama topp-250 protokoller er valgt med etterpåklokskap; døde protokoller mangler. BTC/ETH-serier påvirkes ikke.
- Lisenser: CoinMetrics CC BY-NC 4.0 (kun ikke-kommersiell, ingen videredistribusjon); blockchain.com, mempool.space, DefiLlama: gratis API, attribusjon; bitcoin_data gratisnivå (10 req/t, 15/dag). Lisensuttalelsene er fra manifest, ikke uavhengig verifisert.

## 6. sentiment_macro
- Innhold: 170 filer (18 MB). Fear and Greed 3 222 rader (2018-02-01 til 2026-12-01); FRED 110 serier / 683 k rader; ALFRED 8 vintage-paneler (2010-01 til 2026-11); Yahoo 36 daglige filer / 271 k rader; BIS 2 filer; gull månedlig 2 326; Shiller 1 871; attention (Wikipedia, HN) 8 filer; events 314 rader; rå 1 875 gz-filer. 8 tester bestått.
- Funn (flagget): Yahoo OHLC-brudd (COPPER_FUT 300, GOLD_FUT 441, SILVER_FUT 243, USDJPY 278, EURUSD 131, USDNOK 100); Yahoo USDNOK-glitch 2020-03-20 (7,74 mot ca. 11,7 i FRED); ETHE upålitelig 2019; WTI har ekte negativ close 2020-04-20 (ikke bruk logavkastning); utdaterte serier (DTWEXM 2019, TWEXB 2020, TEDRATE 2022); store hull (ECBMRRFR 3 032 dager, DGS20 2 466).
- Look-ahead: FRED siste vintage er revidert for CPI, PAYEMS, M2, GDP; bruk ALFRED (kun månedsgranularitet) og `lag_days_conservative` fra manifest; Fear and Greed publiseres rundt 00:00 UTC samme dag (bruk +1 dag); Yahoo-lukkekurser +1 dag; events er håndplukket med etterpåklokskap.
- Survivorship: Yahoo-aksjer/ETF er overlevere (GBTC, IBIT, FBTC, MSTR, COIN, ETHE, BITO); nyheter/HN beholder bare det som fortsatt er online.
- Lisenser: alternative.me (attribusjon, kommersiell bruk krever tillatelse); FRED/ALFRED (tredjepartsserier som S&P, ICE BofA, CBOE har begrenset redistribusjon); Yahoo (uoffisielt endepunkt, personlig bruk); BIS (attribusjon); Norges Bank NLOD 2.0; GitHub datasets (sjekk datapackage.json).

## 7. orderbook_trades (DELVIS)
- Innhold: 28 filer (228 MB) pluss 244 MB rå kilder. OKX spot trades BTC-USDT og ETH-USDT, 7 dager hver (ca. 17,7 M rader); Bybit spot trades BTCUSDT og ETHUSDT, 5 dager hver (ca. 16,4 M rader); Bybit orderbook topp-10 1s, BTCUSDT, 2 dager (2025-10-10, 2026-11-30; 172 801 rader); `_source_checksums.csv.gz` (335 rader), `_missing_bookDepth_BTCUSDT.json` (4 manglende dager). `l2_forward/` har 2 små CSV-er; `raw/kraken_ob/` har 8 dybdesnapshots fra 2026-12-01 17:56.
- Kollektoren ble avbrutt midt i kjøringen: Binance bookDepth (wide), spot flow1m, ticks og bookTicker bt1s og Kraken/Coinbase REST-prøver finnes ikke. Sjekksummer logger 319 BTCUSDT bookDepth-zip (fra 2026-01-15) uten utdatafil, og rå-zipene ble ikke beholdt. Ikke gjenopprettbart uten nedlasting (forbudt i denne runden).
- Integritet: alle 26 parquet lesbare og hele dager dekket (ikke avkortet); radantall og sjekksummer stemmer; ingenting satt i karantene. Manifestet `data/manifest/orderbook_trades.json` ble opprettet i revisjonen. Ingen loader og ingen test for kategorien (`tests/test_h05_orderbook_imbalance.py` bruker syntetiske data).
- Funn: OKX-dagsfiler følger UTC+8 (16:00 UTC til 16:00 UTC), ikke UTC-dato; Bybit-filen 2025-10-10 har 86 401 rader og overlapper neste dag med 1 rad; dagene er valgt som hendelsesdager (utvalgsskjevhet), og 2021-05-19 og 2022-Bybit-dagene mangler.
- Look-ahead: handelstidsstempler er hendelsestid UTC (ms) og point-in-time; orderbook `sec`-label er udefinert, bruk minst 1 sekunds lag. TEST-dager: 2024-03-01, 2024-08-05, 2025-10-10, 2026-11-30 (størstedelen av dataene).
- Survivorship: kun BTC/ETH og overlevende børser (Bybit, OKX).
- Lisenser: OKX og Bybit offentlige arkiver, kun forskning, ingen videredistribusjon; Binance data.binance.vision-vilkår for bookDepth-kilden.

## Stale toppnivåfiler
`data/binance_spot_*_1h*.parquet`, `data/binance_um_funding_*`, `data/binance_um_oi_*`, `data/coinmetrics_*`, `data/ecb_usdnok.parquet`, `data/fear_greed_1d.parquet` er eldre delmengder av kategorifilene (slutter 2026-10-31 til 2026-11-27). De er identiske på overlappet; bruk kategorikopiene.

## DATA GAP (mangler eller ikke nåbart gratis)

| Gap | Hva det blokkerer | Forslag |
|---|---|---|
| Lange historiske orderbøker (L2/L3) for flere børser og år; kun 2 Bybit-dager og 1 Firi/Kraken-snapshot finnes | H05 orderbook imbalance (kjørt kun som taker-flow-proxy), spread/dybde over tid, realistiske slippage-modeller, NOK-spread-tidsserie for Firi | Betalt: Tardis.dev, Kaiko, CoinAPI, Amberdata. Gratis: fremoverinnsamling av Firi/Kraken/Binance depth (egen daglig kollektor, minst 6-12 måneder), og re-kjøre `collect_orderbook_trades.py depth` med nettverk (Binance bookDepth fra 2023) |
| Likvidasjoner: kun CM-snapshots 2023-06 til 2024-10, USD-M-arkivet tomt, ingen WebSocket-strøm | Funding/likvidasjons-hypoteser (H08-utvidelse), kaskade- og stress-signaler | Betalt: Coinglass, Tardis (liquidations), Kaiko. Gratis: forward-innsamling av `forceOrder`-strøm fra Binance/Bybit/OKX/Deribit |
| Delistede mynter og døde børser: CoinGecko/Coinbase/Bitstamp/Kraken er overlevere; døde protokoller mangler i DefiLlama; FTX og andre feilede børser mangler | Bredt aktivauniverse uten survivorship-bias, stat-arb/rotasjon (H07) uten skjevhet | Betalt: CoinMetrics Pro, Kaiko, CoinAPI, CryptoCompare/CCData, Messari. Gratis delvis: Binance-arkivet (inkluderer delistede), CoinMetrics Community (3 560 aktiva) |
| Point-in-time on-chain (alt er revidert vintage); ingen gratis børsstrømmer med vintage | On-chain-hypoteser uten optimistisk bias | Betalt: Glassnode, CoinMetrics Pro, CryptoQuant (har historikk), eller forward-snapshot-arkiv fra nå |
| bitcoin_data (BGeometrics) starter 2022-12 (gratisnivå), SOPR/MVRV-varianter mangler for TRAIN | LTH-SOPR-type signaler i TRAIN | Betalt BGeometrics/Glassnode |
| Binance fapi (HTTP 451), Bybit REST (403), BitMEX, CME/CFTC COT, Coinglass/Glassnode utilgjengelig | Fullstendig funding/OI-historikk per børs, COT-posisjonering, opsjons-OI | Betalt API, eller kjøring fra region uten blokkering; CFTC COT er gratis men ikke nådd |
| Funding/OI: OKX, Gate, Bitget, Kraken Futures, Bitfinex bare måneder; CM funding slutter 2026-06-30; opsjons-EOH kun 2023; Bybit premium kun 2019-20 | Cross-venue funding-arbitrasje med train/test-split 2024-01-01 | Forward-innsamling, eller betalt Tardis/Kaiko/Amberdata historikk |
| Flere børser' intradag før 2018 og gratis tick-nivå; Kraken/Gemini kun 720/1450 barer | Lang intradagshistorikk, cross-venue-latens | Betalt Kaiko/CoinAPI/Tardis; ellers akkumulering |
| Binance depth, flow1m, ticks, bt1s (kollektor avbrutt) | Taker-flow og microstructure på mer enn 2 dager | Kjør kollektoren med nettverk (forbudt i denne runden) |
| NOK-spesifikke kostnader: Firi-gebyrer kun som tekst, 6 markeder à 1 000 trades, 1 spread-snapshot | NOK-realistiske kostnadsmodeller, Firi-spread over tid | Forward-innsamling av Firi orderbook/trades (offentlig API) daglig |
| Litteraturdatasett/bibliografi (`docs/research/litteratur.md`) ikke gjennomført | Kildegrunnlag for prereg-begrunnelser | Må kjøres som egen oppgave |
