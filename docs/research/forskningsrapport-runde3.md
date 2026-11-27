# Forskningsrapport runde 3: Crypto Research Engine (CRE)

Dato: 2026-11-27. Omfang: ni forhåndsregistrerte hypoteser (h01-h09) på BTC/ETH (h07 også SOL/XRP) i NOK, etter kostnader og 22 % skatt. Ingen ekte handler, ingen autentiserte API-nøkler, kun offentlige markedsdata.

Merking: **PROOF** (matematisk), **EMPIRICAL** (observert i data, utvalg oppgitt), **ASSUMPTION** (antakelse/skjønn).

## 0. Hovedkonklusjon

**Ingen strategi er lønnsom.** (EMPIRICAL, 2022-2023-vinduet, BTC/ETH, Firi-kostnader, 22 % skatt.) Alle ni hypoteser (13 registrerte forskningsløp inkl. h00-sanity) feilet sine forhåndsdeklarerte VALIDATION-kriterier, og TEST-perioden (2024 og senere) ble aldri åpnet for noen av dem. Verdikt i registeret: `validation_failed` for alle 12 hypotese-ID-er h01-h09 (h01, h03 har flere ID-er).

Dette er **fravær av evidens for en netto edge**, ikke bevis for at ingen edge finnes (se avsnitt 6 og 7). Valideringsvinduet er ett toårig bjørne-/gjenvinningsregime, to (til fire) sterkt korrelerte aktiva og én historisk bane. Kostnadsantakelsen (Firi 0,70 % per side, ASSUMPTION) avgjør flere utfall; Kraken-presetene redder ingen av dem.

`h00_buy_and_hold_sanity` er ren rørlegging (test av motoren) og er den eneste hypotesen med test-lås (registeret har nøyaktig én `test_lock`, for h00). Den teller ikke som en strategi.

## 1. Status per hypotese: forfatter mot skeptiker

| ID | Forfatterstatus | Skeptikerens justerte konklusjon | Resultat trygt? | Look-ahead? |
|---|---|---|---|---|
| h01 trend (daglig + 1t) | not_profitable | Står for omfanget: lang/flat trend, BTC/ETH, validert 2022-23. Skeptikers uavhengige USD-reimplementasjon ga snitt-Sharpe ca. 0,37 uten kostnader og 0,18 med 0,7 % gebyr, altså under 0,5 selv uten kostnader. Rettet: daglig B&H CAGR er -8,4 %, ikke -7,4 %. 1t-prereg ble registrert sekunder etter dagsfeilen (ikke blind). Lav styrke, 4t og 2024+ utestet. | Ja | Nei |
| h02 TSMOM x vol-mål | not_profitable | Negativt resultat står, reprodusert eksakt. Strategien lå også under vol-matchet B&H på begge aktiva (BTC 1,1 % mot 2,4 %, ETH -12,1 % mot -0,1 %), noe forfatteren utelot. Struping senket drawdown men ikke Sharpe (-0,43 mot -0,27 uten). Enkeltbane, 2 år, 2 aktiva. | Ja | Nei |
| h03 mean reversion (daglig, 1t, intradag mom/rev) | not_profitable | Gjelder bare de 64 forhåndsregistrerte lang/flat-konfigurasjonene. Ikke en generell avvisning av mean reversion. Daglig resultat er underdrevet i styrke (ca. 3,5 rundturer i VALIDATION). 1t-Sharpe -0,71 med 0 handler betyr "ingen signal". Limit-ordre-resultater bruker optimistisk fyllmodell. | Ja | Nei |
| h04 vol-breakout + regime | not_profitable | Står: plain ATR-breakout (N=50, k=1) feiler 3 av 5 kriterier. Tolkes som "ikke vist lønnsom netto på dette vinduet", ikke "breakout virker ikke". Kostnadsfølsomt og marginale bom (Sharpe 0,18 mot 0,3; DD 42,4 % mot 40 %). BTC alene hadde positiv CAGR. +7,9 pp mot B&H er bjørnemarkedsartefakt. | Ja | Nei (0 avvik i uavhengig reimplementasjon) |
| h05 ordrebok-ubalanse | data_blocked (proxy: not_profitable) | NO_PROFITABLE_STRATEGY står for timebasert taker-flow-proxy (uavhengig backtest replikerer feilen). Sier ingenting om ekte ordrebok-ubalanse, som er utestet. B&H-benchmarktall i resultattabellen ser feil ut (BTC +1,3 %/ETH -16,4 % mot ca. -4,4 %/-21,2 % fra rå priser), så "excess" -16,1 pp er overdrevet (ca. -10,5 pp). Motorens benchmarkregnskap bør revideres. | Ja | Nei |
| h06 volum/pris-divergens | not_profitable | Står. Feilet max drawdown (0,503 mot 0,40). Beståtte kriterier (Sharpe 0,34, excess +11,3 pp) er marginale eller beta-drevne; CMF>0 er i markedet ca. 83 % av dagene. Skal beskrives som "ikke skillbar fra lang beta", ikke "nesten bestått". Taker-ratio-versjonen er utestet. | Ja | Nei |
| h07 stat-arb/rotasjon | not_profitable | Ingen evidens for lønnsom lang-only alt/BTC-reversering. Valideringsfeilen er reell og robust mot kost/skatt-antakelser, men små utvalg (ca. 11 rundturer per aktiva), enkeltbane og et "brent" VALIDATION-vindu betyr fravær av evidens, ikke evidens for fravær. Excess mot B&H passerte bare fordi alts falt. Lang/kort-futures utestet. | Ja | Nei |
| h08 on-chain/funding/likvidasjon | not_profitable | Feilen står som port-feil. Filteret var nesten inaktivt i 2022-23 (flatt 3 dager BTC, 0 dager ETH; ETH er identisk med B&H), så VALIDATION testet knapt signalet. Sier ikke at on-chain/funding/OI mangler verdi. Likvidasjoner utestet (data-blokkert). Revidert CoinMetrics-vintage er optimistisk. | Ja | Nei |
| h09 Bayes/ML-kombo | not_profitable | Feilen (4 av 5 kriterier, alle 16 konfigurasjoner negativ Sharpe) er pålitelig. Les som "ingen edge vist på én bjørnebane for dette feature-settet", ikke bevis for at ingen finnes. Slo tilfeldig-feature-null (p=0,048), men nullen er dominert av omsetningskost og er et svakt mål. | Ja | Nei |

Skeptikernes felles funn: ingen look-ahead, prereg-integritet OK i alle ni (sha256 stemmer mot registeret). Ett forbehold: `cre/data.py` har ikke-committede endringer som skeptiker for h04 ikke kunne inspisere (git ikke tillatt); dataharsher i resultatene stemte.

Merknad om test-bruk: h07-skeptikeren markerer "test_set_used_once: false" (TEST ikke åpnet); for de øvrige står feltet som true, men TEST ble ikke åpnet for noen av h01-h09 (EMPIRICAL, registeret: ingen `test`-rader og ingen `test_lock` for dem).

## 2. Netto resultater etter kostnader og skatt

Alle tall er VALIDATION 2022-01-01..2023-12-31, Firi-preset (0,70 % maker/taker, ASSUMPTION), 22 % skatt, kapital 100k NOK hvis ikke annet er oppgitt, BTC/ETH-snitt. Kilde: resultatfilene i `experiments/results/` og forfatter-/skeptikerrapportene. Referanse (EMPIRICAL): buy-and-hold ga i samme vindu BTC ca. +0,2 % og ETH ca. -16,9 % CAGR (snitt ca. -8,4 %), Sharpe ca. 0,19-0,20, maks drawdown ca. 66 %. Kontanter gir 0 % i motoren (kontantrenten 4 % brukes bare som hinder i h01-kriteriet; ASSUMPTION).

| Hypotese (valgt konfig) | Netto Sharpe | Netto CAGR | Maks DD | Mot B&H (CAGR) | Mot kontanter (0 %) | Mot vol-matchet B&H |
|---|---|---|---|---|---|---|
| h01 daglig ewmac n=50 | -0,01 | -3,7 % | 27,8 % | +4,7 pp (B&H også negativ) | tapte | ikke beregnet |
| h01 1t ewmac n=720 | -0,30 | -12,6 % | 45,6 % | ikke oppgitt | tapte | ikke beregnet |
| h02 TSMOM L=30, vol 0,6 | -0,43 | -5,5 % | 25,6 % (59,5 % uten struping) | BTC 1,1 % mot 0,2 %; ETH -12,1 % mot -16,9 % | tapte | **tapte** (BTC 1,1 % mot 2,4 %; ETH -12,1 % mot -0,1 %) |
| h03 daglig RSI(20) | -0,04 | -6,5 % | 45,6 % | ikke oppgitt | tapte | ikke beregnet |
| h03 1t RSI(168) | -0,71 (0 handler) | ca. 0 før fast uttakskost | n/a | n/a | ingen signal | n/a |
| h03 intradag 24t-reversering | -1,15 | -33,5 % | 57,3 % | ikke oppgitt | tapte | ikke beregnet |
| h04 ATR-breakout N=50 k=1 | 0,18 | -0,5 % | 42,4 % | +7,9 pp (bjørnemarkedsartefakt) | ca. lik/tapte | ikke beregnet |
| h05 flow-proxy n=6 | -0,11 | -23,7 % | 71,4 % | skeptiker: ca. -10,5 pp (forfatter: -16,1 pp) | tapte | ikke beregnet |
| h06 CMF n=50 h=10 | 0,34 | +2,9 % (BTC 12,7 %, ETH -6,8 %) | 50,3 % | +11,3 pp (beta-drevet) | marginalt over 0 | ikke beregnet |
| h07 coint n=60 k=1 | 0,19 | -4,9 % | 67 % | +10,3 pp (alts falt) | tapte | ikke beregnet |
| h08 flow(30, 0,9) | 0,16 | -10,2 % | 67,6 % (B&H 66,1 %) | -1,9 pp | tapte | ikke beregnet |
| h09 GBM H=20 | -1,10 | -47,8 % | 76 % | -39,5 pp | tapte | ikke beregnet |

Hovedpoeng (EMPIRICAL): bare h06 hadde positiv netto CAGR i VALIDATION (+2,9 %), og den feilet på drawdown og er i hovedsak lang beta (ETH negativ). "Slår B&H" i tabellen skyldes oftest at B&H selv tapte penger i 2022-23. Vol-matchet B&H er bare vurdert for h02 (og tapt der); for de andre er det ikke beregnet og skal ikke antas.

Kostnadsscenarioer (EMPIRICAL, descriptive, kun VALIDATION): kapital 10k/50k/100k NOK endret ikke utfallet i noen hypotese. Kraken-presetene endret h02 til -7,4 % (base) og -3,9 % (10k-nivå), h04 til -2,3 % (base) og +1,1 % (10k) for BTC/ETH-snittet. Skatt er sjelden avgjørende: negative årsresultater gir null skatt, og for h01 er resultatet feil selv med null kostnad (skeptiker), for h04 endrer skatt av nesten ingenting. Tapsfradrag og carry-forward er modellert konservativt (carry_forward), men er ikke verifisert mot regelverket (se kunnskapsbasene).

Drawdown-struping 10/20/30 % reduserte maks drawdown i flere hypoteser (h01 27,8 til 12,1 %, h02 59,5 til 25,6 %), men skapte ingen edge. Enkelte post-hoc-verdier (h07 struping +12,6 %/+3,9 %/+2,5 %, h09 ca. 0 %) er beskrivende på et allerede brukt vindu og **skal ikke leses som bestått**.

## 3. Statistisk usikkerhet

* **Antall forsøk (EMPIRICAL, `experiments/registry.jsonl`, 489 linjer):** 13 prereg, 13 verdikt, 1 test_lock, 462 run-poster. Av run-postene er 7 fra h00 (sanity, inkl. 5 test-rader), resten TRAIN (430 rader = konfigurasjon x aktiva) og VALIDATION (25 rader, h00 unntatt). Antall konfigurasjoner (forsøk) per familie: trend 40 (20 daglig + 20 1t), trend_vt 9, mean_reversion 64 (24+24+16), volbreak 16, orderflow 16, volume_divergence 12, stat arb 12, onchain_derivs 24, ml_combo 16. **Sum: 209 logget forsøk** over ni familier (h00 ikke regnet). Beskrivende kjøringer (sensitivitet for kapital, struping, null-/ablasjonstester) er bevisst ikke logget som forsøk og ble ikke brukt til utvelgelse.
* **Konsekvens for DSR:** DSR ble **ikke beregnet for noen hypotese**, fordi ingen nådde TEST (EMPIRICAL). Som illustrasjon (PROOF under iid-normalantakelse, ASSUMPTION om uavhengige forsøk): med N=209 uavhengige forsøk er forventet maksimal Sharpe fra ren støy ca. 2,8 standardfeil. For et toårig vindu er standardfeilen til en årlig Sharpe ca. 0,7 (1/sqrt(2 år)), dvs. støy alene kan gi beste-av-209 på ca. 2 uten noen edge. Forsøkene er korrelerte (samme aktiva, overlappende signaler), så effektivt N er lavere, men poenget gjelder: TRAIN-Sharpe 1,0-1,4 for valgte konfigurasjoner (f.eks. h01 1,26/1,36, h04 1,31, h06 1,07, h08 1,08) er innenfor det støy og bull-beta (2017-2021) kan gi. Dette stemmer med at alle falt kraftig ut-av-utvalg.
* **Styrke:** ett toårig VALIDATION-vindu, 2 (h07: 3) aktiva, ofte 2-10 rundturer per aktiva. Konfidensintervaller ble ikke produsert (bootstrap/PSR ligger i TEST-trinnet som ikke kjørte). iid-baserte PSR/DSR/bootstrap er optimistiske under volatilitetsklynger (ASSUMPTION/kjent egenskap).
* **Ingen ren out-of-sample (ASSUMPTION):** forskerne kjenner BTCs overordnede prishistorie; ett historisk forløp med noen få regimer. VALIDATION er dessuten gjentatte ganger inspisert av beskrivende analyser (særlig h07) og er "brent" for varianter av disse hypotesene.
* **Valideringsvindu som test av hypotesene:** flere negative resultater er lavt informative (h03 daglig ca. 3,5 rundturer; h08 filteret nesten aldri aktivt; h03 1t aldri handlet). Det betyr "ingen evidens", ikke "evidens mot".

## 4. Datakvalitet og begrensninger

* Binance USDT-priser (data.binance.vision, CoinMetrics, ECB USD/NOK) er en **proxy** for norske venues (Firi/Kraken). Prisavvik, spread og likviditet i NOK er ikke målt (ASSUMPTION).
* Kostnadspresets er **scenarioer**: Firi 0,70 % maker og taker (antatt), Kraken Pro 0,40/0,80 % ved start og 0,22/0,38 % ved $10k 30d-volum. Fyllrate, ikke-fyll-kost, spread, slippage og NOK/EUR-valutakost er ikke målt på Firi/Kraken. Limit-ordre-resultater (h03) bruker en optimistisk fyllmodell uten adverse selection.
* Kun lang/flat spot: ingen shortsiden, ingen perpetuals/futures, ingen belåning. Daglige og timebaserte barer; 4t og 15m ikke testet; ingen intrabar-stopper.
* Utvalg: BTC og ETH (h07 også SOL/XRP, med SOL-historikk fra 2020-08 og overlevelsesskjevhet). Utvalget av BTC/ETH er gjort med etterpåklokskap.
* Motoren modellerer kontanter til 0 % mens h01-kriteriet bruker 4 % hinder (ASSUMPTION). Motorens B&H-benchmarkregnskap har avvik (h05) og bør revideres. Daglig `.md`-resultat for h03 ble overskrevet av kombinert rapport (rådata finnes i `.json`).
* On-chain: CoinMetrics-cachen er revidert vintage (ikke point-in-time), derfor optimistisk med ukjent størrelse; h09 hadde kun PriceUSD. Funding finnes fra 2020-01, OI fra 2020-09 (BTC)/2021-12 (ETH); 365-observasjons oppvarming gjør filtre inaktive i lange perioder.
* Skatt (Skatteetaten V-13): ingen FIFO-plikt, tap fradragsberettiget til 22 %, gebyrer kapitaliseres. Fremføring av tap, omgåelsesregelen og FX-kilde er **uverifisert** (se `crypto-kunnskapsbase.md` og `revisjonslogg.md`).

## 5. Hva som gjenstår (data-blokkert eller uprøvd)

* **Ekte ordrebok-ubalanse (h05):** historisk spot L2/L1 er ikke tilgjengelig (Binance spot bookTicker gir 404). Futures `bookDepth` finnes fra 2023-01-01 (ingen TRAIN-periode under de faste splittene) og kunne støtte en egen preregistrert oppfølging med ny splitt. En fremover-innsamler (`experiments/scripts/h05_l2_collector.py`) er bygget og røyktestet kun; ingen konklusjon er trukket.
* **Likvidasjonstopper (h08):** Binance-arkivet gir 404, fapi 451, Bybit 403. Data-blokkert.
* **Taker-buy-ratio på ekte (h06):** CMF ble brukt som proxy; kline-kolonne 9 (taker-buy) ble brukt kun i h05-proxyen.
* **Kort side/futures stat-arb, perpetuals, basis, funding-carry:** ikke testet (kun lang/flat spot).
* **TEST-perioden 2024+:** aldri åpnet for noen hypotese (bevisst). Ingen kunnskap om ytelse der.
* **4t-barer, andre aktiva, andre regimer, kombinert portefølje (flere strategier samtidig).**
* **Måling av fyllrate og ikke-fyll-kost på Firi/Kraken** (nødvendig før noen maker-only-break-even kan stoles på), og **faktiske NOK-spreader over tid**.
* **Point-in-time on-chain-data.**

## 6. Eksplisitt uttalelse: ingen lønnsom strategi

**Ingen av de ni hypotesene viste en lønnsom strategi etter kostnader og skatt.** Ingen er klar for TEST, for papirhandel eller for ekte kapital. Den eneste hypotesen med positiv netto CAGR i VALIDATION (h06, +2,9 %) feilet drawdown-kriteriet og er i hovedsak lang beta. Anbefalingen for en norsk privatinvestor basert på dette materialet er derfor: **ingen aktiv handelsstrategi er støttet; buy-and-hold (eller kontanter) er referansen**, og buy-and-hold hadde selv negativ avkastning i vinduet (EMPIRICAL). Dette er ikke en investeringsrådgivning.

Samtidig er det ikke bevis for at ingen edge finnes: det er fravær av evidens i et smalt vindu. Verken "profitt" eller "bevist umulig" skal hevdes. Kunnskapsbasene er rettet slik at ordlyden "matematisk utelukket" for kortsiktig mønstergjenkjenning er endret til "ikke lønnsom etter kostnad under antakelsene, og må testes", og at "1-4 handler per år" og "11 år kreves" er regler/tabeller under angitte antakelser (ASSUMPTION), ikke resultater (se `revisjonslogg.md`).

## 7. Forslag til KI-rolle

KI (språkmodell) kan bidra, men **aldri som godkjenner eller testsett-bruker**:

* **Hypotesegenerator:** foreslår hypoteser, rasjonale og rutenett *før* kjøring; alt skrives som prereg og hashes før første løp. Hver forslagsrunde logger sine forsøk i registeret (teller mot DSR).
* **Skeptiker (adversarial):** uavhengig reimplementasjon, sjekk av look-ahead, prereg-integritet, registertelling, kostnadsfølsomhet. Dette ble gjort i runde 3 og fant reelle feil (B&H-tall, CAGR-skrivefeil, utelatt vol-matchet sammenligning).
* **Analytiker/rapportør:** oppsummerer, merker påstander PROOF/EMPIRICAL/ASSUMPTION, og skriver ned negative resultater uten pynting.
* **Forbud:** KI godkjenner aldri egne strategier, åpner aldri TEST-settet (ingen `TestToken`), endrer aldri kriterier etter at resultater er sett, og handler aldri med ekte penger. Godkjenning er en menneskelig beslutning basert på forhåndsdeklarerte kriterier og TEST kun én gang.
* **Bevis for merverdi:** et KI-drevet signal (som h09) må slå enkle modeller (B&H, kontanter, vol-matchet B&H, enkel SMA/ewmac) på VALIDATION og TEST etter kostnad, med ablasjon og tilfeldig-feature-null, og telle alle forsøk. I runde 3 slo h09 ikke de enkle modellene (Sharpe -1,10 mot B&H 0,20, h01 -0,01), så merverdi er **ikke vist** (EMPIRICAL).

## 8. Anbefalte neste steg

1. **Måle før modellering:** logg Firi/Kraken-ordrebok og NOK-spreader fremover; mål fyllrate og ikke-fyll-kost for hvilende limit-ordre. Uten dette er break-even (Firi 1,4 % rundtur; Kraken start 0,805 %/1,619 %, $10k-nivå 0,441 %/0,764 %, PROOF gitt satsene) ikke etterprøvbar.
2. **Revider motoren:** benchmark-regnskap (h05-avvik), kontantrente-konsistens (0 % mot 4 % hinder), reproduserbarhet av overskrevne resultatfiler, og commit/diff-gjennomgang av `cre/data.py`.
3. **Utvid datagrunnlaget uten å tune:** nye, separat preregistrerte hypoteser med ny splitt for futures `bookDepth` (2023+), 4t-barer, funding-carry/basis, og lang/kort der det er tillatt. Hver ny hypotese må telle mot forsøksantallet (nå 209).
4. **Bruk TEST kun for en kandidat som har bestått VALIDATION og er forhåndsregistrert**; ingen kandidat finnes i dag. Hvis ingen dukker opp, er riktig sluttrapport "ingen lønnsom strategi".
5. **Styrkeanalyse:** før nye hypoteser, beregn nødvendig antall år/handler for å skille en realistisk Sharpe fra null (se tabell i `matematikk-kunnskapsbase.md`); med 2 år og 2 aktiva er de fleste fremtidige VALIDATION-vinduer uinformative.
6. **Paper trading/forward-test** før noe kapital, med forhåndsdefinerte stoppregler, og kun hvis punkt 1-4 gir en kandidat.

## 9. Reproduserbarhet og tester

* Testsuiten (`python3 -m pytest -q`) kjørt ved avslutning av denne rapporten: **146 bestått, 0 feilet** (EMPIRICAL, 8,96 s). Testene dekker motor, kost/skatt/splitt, statistikk/risiko, og kausalitets-/look-ahead-tester for h01-h09.
* Filer: prereg i `experiments/prereg/`, resultater i `experiments/results/`, forsøkslogg i `experiments/registry.jsonl`, kode i `cre/`, tester i `tests/`.
* Kunnskapsbasene (`matematikk-kunnskapsbase.md`, `crypto-kunnskapsbase.md`) og `revisjonslogg.md` (39 trukne eller myknede påstander) ligger i samme mappe.
