# Hvordan tjene penger på krypto, gitt det dataene viser

Dato: 2026-12-01. Grunnlag: repoets data, 5 domenerapporter (cross-section, intraday, derivater, regime/makro, arbitrasje, allokasjon) og eksisterende hypoteser h00-h11 i `experiments/results/`. Alle tall er simulert netto av kostnader (Firi 0,70 % per side, Kraken-tiers) og 22 % norsk skatt der annet ikke er sagt.

Merking: **[PROOF]** = matematisk/definisjonsmessig, **[EMPIRICAL]** = målt på én historisk bane, **[ASSUMPTION]** = antakelse.

Forbehold: Dette er forskning, ikke finansiell rådgivning. Historiske simuleringer lover ingenting om fremtiden. Du kan tape hele innsatsen.

Datadisiplin: all utforsking brukte kun rader før 2024-01-01 (TRAIN <= 2021, VALIDATION 2022-23). TEST (2024-01-01 og utover) er kun åpnet én gang, for pipeline-sanity-hypotesen h00 (ren buy-and-hold BTC). Ingen aktiv strategi har passert VALIDATION, så ingen aktiv strategi har fått åpnet TEST.

---

## 1. Sammendrag og anbefaling

**Ingen aktiv strategi i dataene er lønnsom etter realistiske kostnader og norsk skatt.** Alle ca. 20 pre-registrerte hypoteser som er kjørt (trend, vol-styring, mean reversion, volatilitetsbrudd, orderflow, volum-divergens, stat-arb, on-chain/funding, ML, cross-sectional rotasjon, kalendereffekt, stablecoin-regime, allokasjon med bånd/overlay, funding-carry) feilet de forhåndsdeklarerte VALIDATION-kriteriene. [EMPIRICAL]

**Det beste alternativet er det enkleste:** en liten, langsiktig, passiv posisjon i BTC (eventuelt BTC/ETH 50/50 med BTC som kjerne), kjøpt over 6-12 måneder (DCA som risikoverktøy, ikke som avkastningskilde), uten timing og uten handel, dimensjonert slik at et fall på 80-90 % over opptil 3 år er økonomisk og psykologisk overlevbart. Fordelen er struktur, ikke alfa: ingen løpende kostnader, og norsk realisasjonsbeskatning utsetter 22 % skatt til salg. [EMPIRICAL/ASSUMPTION]

Hvis du ikke tåler risikoen, er alternativet kontantinnskudd (rundt 4 % brutto i datagrunnlaget, [ASSUMPTION]), som i 2022-23 slo nesten alle aktive krypto-strategier etter skatt og kostnader.

**Konfidensnivå:**
- At ingen testet aktiv strategi har påvist netto edge for norsk retail: **høy** (men ikke bevis for null edge; lav styrke, to år og ett regime i VALIDATION).
- At passiv BTC gir positiv avkastning fremover: **lav til moderat**. Det er en risikopremie-antakelse, ikke noe dataene beviser. TEST-perioden for BTC (h00) ga +7,7 % netto CAGR, men med Sharpe-konfidensintervall [-0,75; 1,53], altså statistisk umulig å skille fra null. [EMPIRICAL]
- At trend/regime-filtre kan redusere drawdown: **moderat** (virker i 2022, kostbart ellers), men de øker ikke avkastning.

---

## 2. Rangert tabell over alle veier

Rangert etter hvor godt veien tåler skepsis (ikke etter pene tall). Alle "VAL" = 2022-23 (BTC B&H ca. +0,2 % CAGR, ETH ca. -17 %; BTC maks drawdown ca. -62 til -67 %). "TEST åpnet" betyr om 2024+ er brukt.

| # | Vei | Netto resultat etter kostnad og skatt | Risiko (maks DD, verste start) | Statistisk usikkerhet | TEST åpnet? | Norsk retail? | Skeptikerens justering |
|---|---|---|---|---|---|---|---|
| 1 | **Passiv BTC (og ETH) buy-and-hold** | 2017-11 til 2023-12: BTC ca. 35 % netto CAGR, ETH ca. 39 %, 50/50 ca. 37 % (utsatt skatt latent: ca. 1,5x kapital ubetalt). VAL: BTC +0,2 %, ETH -16,9 %. **TEST (h00, BTC, 2024 til 2026-11): +7,7 % (Kraken base) / +7,8 % (Firi) netto CAGR, DSR 0,75 (n_trials=1)** | BTC maks DD -83 % (2018), -62 til -66 % (2022). Rullerende 1 år: P(tap) 29-36 %, verste start 0,30x (2018-01). 2 år: P(tap) 17-29 %. 3 år: aldri tap for starter til 2020 (verste 1,05x). ETH: verste 1 år 0,11x | Sharpe 95 % KI i TEST [-0,75; 1,53]: ikke skillbar fra null. 3-4 år "aldri tap" hviler på 2-3 uavhengige sykluser og overlevende aktiva | Ja, én gang (kun h00) | Ja | 3-4 år uten tap må ikke ekstrapoleres til et modent aktivum. Medianmultipler faller med senere start (3y: 4,8x for 2013-start, 2,5x for 2020-start). Overlevelsesskjevhet [ASSUMPTION: større enn målt] |
| 2 | DCA (6-12 månedlige kjøp) | Lump sum slo DCA i 55-73 % av vinduene; BTC 24 mnd median 3,19x lump vs 1,79x DCA. Fra 2017-09: DCA vinner 45 % (12 mnd) | Kutter verste start: BTC 12 mnd 0,51x vs 0,30x; ETH 0,30x vs 0,11x | Overlappende vinduer, effektivt 2-3 sykluser | Nei | Ja | Forsikring mot dårlig starttidspunkt, ikke avkastningskilde. Valg av 6 mnd var TRAIN-optimert på bull-bane |
| 3 | Rebalansering BTC/ETH (månedlig / 20 %-bånd) | Før kostnad: månedlig slo B&H i 66-86 % av vinduene. Etter kostnad og skatt: 7,50x (månedlig), 8,49x (20 % bånd), 6,95x (B&H) over 2017-23. VAL: 0,85x vs 0,85x. Prereg-kjøring (alloc_A): VAL snitt -8,4 % CAGR, Sharpe 0,195 | Samme som B&H; BTC/ETH-korrelasjon 0,57 til 0,88 | Én bane, 2 aktiva, bånd valgt etter utforsking. Ikke atskillbar fra støy | Nei (feilet VAL-gate) | Ja | Ingen bevis for fordel over ren BTC B&H. Bånd gir ca. +2 pp i én bane, ikke evidens |
| 4 | Vol-styring / drawdown-kontroll | Vol-styrt BTC matcher vol-matchet B&H (Sharpe 1,37 vs 1,37 TRAIN) og taper ca. 7 pp CAGR til skatt/avgifter. Mekanisk DD-stopp (-30 % fra 365d-høy): 5 % netto CAGR fullt vindu, VAL -27 %. h02 TSMOM x vol-mål: VAL Sharpe -0,43, CAGR -5,5 % | Reduserer risiko og avkastning proporsjonalt; DD-stopp gir whipsaw (avgifter 2,5x kapital) | Én bane | Nei | Ja | Kun risikokrymping. Ikke edge |
| 5 | Trend (SMA/EMA/Donchian/EWMAC; SMA200-overlay) | h01 daglig (EWMAC-50, TRAIN-valgt): VAL Sharpe -0,01, CAGR -3,7 %, feilet. h01 timesbasert: VAL CAGR -12,6 %. alloc_B overlay s=0,5: VAL +6,2 % CAGR, DD 0,43 (vs 0,66), men feilet TRAIN-gate (Sharpe 0,91 vs 1,04; CAGR 48,1 % vs vol-matchet 55,5 %). SMA200 2017-21: 31 % netto vs B&H 54 % | Kutter DD i bjørnemarked 2022 (DD -19 til -32 % vs -62 %), men taper i bull-faser | Fordelen finnes i ett regime (2022). Parameterfølsomt (SMA100 vs SMA200 snur fortegn) | Nei | Ja | Troverdig kun som risikoreduksjon, ikke som avkastningsløft. Valideringsgevinsten var kjent før kriteriene ble satt |
| 6 | Cross-sectional rotasjon (alts, momentum) | Ungatet: tapte mot BTC B&H i VAL i alle netto-konfigurasjoner (mom30 N=20: VAL -28 % vs BTC -0,1 %). xs1 (BTC>MA100-gate, top-20, mom30): VAL Firi +1,6 % vs gated BTC +4,3 % (eksess -2,7 pp), Kraken -2,5 % vs +3,2 % | Alt-kurver: DD -75 til -81 %; korrelasjon mellom topp-30 alts 0,58 til 0,66 | 24+ screens, ingen signal signifikant i både TRAIN og VAL (maks |t| ca. 2,3 forventet av tilfeldighet). Fasevariasjon (ukedag) ca. +/-10 pp > påstått edge | Nei (feilet VAL) | Ja (kun long) | Liten brutto pick-edge (ca. +8 pp i VAL) spises av turnover (ca. 0,67 % per uke). Bakkeskjevhet: "dagens topp-coins"-backtest blåser opp 2019-21 CAGR ca. 2,7x |
| 7 | Intraday (time-på-dagen, ukedag, momentum/reversal, orderflow) | h03 intradag mom/rev: VAL -33,5 %; h05 orderflow: VAL -23,7 %; h03 1h mean reversion: aldri handlet; turn-of-month: VAL -6,6 %, Sharpe -0,33. Effekter er 1-10 bp/time mot 110-180 bp rundtur | Høy turnover; DD opp til 57-71 % | Ca. 170 beskrivende statistikker; TRAIN/VAL-korrelasjon for timegjennomsnitt ca. 0 | Nei | Ja (long-only) | Brutto-kun-effekter. Bruk kun til utførelse (lav-vol-timer 04-08 UTC) |
| 8 | Derivater / funding-carry | h11 (long spot, short perp): TRAIN 2020-21 netto etter skatt 13,2 %; **VAL -1,4 % (Firi), -1,8 % (Kraken)**; før skatt 1,4 %; kontant etter skatt 1,95 %, vol-matchet B&H 2,3 % | Maks DD ca. 6,7 % (daglig markert); børs-, margin- og likvidasjonsrisiko ikke i data | 2 år x 2 aktiva; gevinsten var 2020-21 gearingsboom | Nei | **Nei: research only** (perp-short ikke tilbudt norsk retail, [ASSUMPTION]) | Foreslått: ikke bevis for at carry aldri lønner seg, men uansett utilgjengelig. Filtrert carry var dårligere enn always-on |
| 9 | Arbitrasje (cross-venue, trekant-FX, USDT-basis, depeg) | Ingen kandidat. Coinbase-Bitstamp gap sd 2-10 bp (2019-23) mot avgifter 40-75 bp; gap lukkes på ca. 1 time, raskere enn en coin-overføring | Børs-/motpartsrisiko, krasj-likviditet | Under 10 uavhengige depeg-episoder | Nei | Nei i praksis (0,70 % Firi per side, spread 130-160 bp, overføringstid) | Ingen retail-edge. Firi-premie kan ikke måles (ingen historikk) |
| 10 | On-chain / makro-filtre | h08 (funding/OI/F&G/MVRV/flows): VAL -10,2 % CAGR, DD 0,68. Stablecoin-supply-gate (W=60): VAL snitt CAGR 2,8 %, Sharpe 0,26 (krav 0,8), DD 31,9 % (krav 30 %); tapte klart mot SMA200 (Sharpe 0,60). VIX/SPX/DXY/renter/M2/F&G/MVRV: ingen stabil edge | Hyppig bytte (40-110 per 4 år) spises av 0,70 % per side | 3-5 reelle regimer for langsomme signaler; ca. 110 konfigurasjoner, ingen overlever Bonferroni/DSR | Nei | Ja | Nesten alle filtre som er "flat i 2022" ser bra ut i VAL: det måler "bjørnemarked ute", ikke makro-informasjon |
| 11 | ML / Bayes-kombinasjon | h09 (GBM, H=20): VAL CAGR -47,8 %, Sharpe -1,10, DD 0,76 | Høy turnover (48 rundturer) | Stor overtilpasningsrisiko | Nei | Ja | Verre enn alt annet. Ingen grunn til å forfølge |
| - | Andre (ikke rangert høyere) | h04 volatilitetsbrudd: VAL CAGR -0,5 %, DD 42 % (feilet). h06 volum/pris-divergens: VAL CAGR +2,9 %, Sharpe 0,34, feilet kun DD (50,3 % vs 40 %). h07 stat-arb alt/BTC: VAL -4,9 %, DD 67 % | - | h06 er nærmeste nesten-bestått, men 12 konfigurasjoner på én bane | Nei | Ja | h06 teller som nytt forsøk og er ikke et funn |

---

## 3. Bevist vs empirisk vs antakelse

**[PROOF]**
- En konstant vektet blanding mellom en risikabel eiendel og kontanter har samme Sharpe som eiendelen; en strategi som kun skalerer eksponering kan derfor ikke slå vol-matchet buy-and-hold på Sharpe uten informasjon. Slike strategier bør måles mot vol-matchet B&H, ikke bare mot B&H.
- Et filter som er flat i et bjørnemarked "slår" et fallende B&H i VAL nesten per definisjon; VAL-suksess alene er derfor ikke evidens.
- Skatteutsettelse: 22 % på gevinst betalt ved salg i stedet for årlig gir høyere sluttformue enn årlig realisasjon, når verdien vokser.

**[EMPIRICAL]** (én historisk bane, 2017-2023 for utforsking; BTC/ETH er overlevende)
- Alle aktive strategier feilet VAL etter kostnad og skatt. Brutto-edge finnes enkelte steder (xs1 ca. +8 pp i VAL, funding-carry 4-8 % brutto, turn-of-month 57-74 bp per trade) men er mindre enn kostnadene.
- Alts: ekvivektet top-20/50/150 hadde CAGR +121/+141/+148 % i TRAIN vs BTC +122 %, men -26/-36/-36 % i VAL vs BTC -0,1 %. Medianalten underpresterer BTC.
- Volatilitetsklynging er sterk (korrelasjon 0,7): vol er forutsigbar, retning er det ikke.
- Gap mellom likvide børser er 2-10 bp og lukkes på ca. 1 time.

**[ASSUMPTION]**
- Kostnadspresetene (Firi 0,70 % per side + spread; Kraken-tiers), at spreaden fra én 2026-snapshot er representativ, kontant rente rundt 4 %.
- Perp-short utilgjengelig for norsk retail.
- Overlevelsesskjevhet for døde coins er større enn målt (kun 12 av 476 aktiva er "døde" i panelet).
- At 22 % per inntektsår med fremføring av tap er riktig skattemodell for hele spekteret av handlinger (funding-inntekt og perp-gevinster er uavklart; formuesskatt og eventuell næringsklassifisering er ikke modellert).
- At fremtidig krypto-avkastning har positiv forventning (risikopremie/adopsjonsbeta).

---

## 4. Antall prøvde varianter og DSR-konsekvens

- Distinkte konfigurasjoner i `experiments/registry.jsonl` (`Registry.n_trials` per familie): explore 302, mean_reversion 64, trend 40, onchain_derivs 24, ml_combo 16, volbreak 16, orderflow 16, stat_arb 12, volume_divergence 12, trend_vt 9, carry 2, sanity 1. Sum ca. **514**. Rapportene oppgir 497 (forfatter) og 510 (skeptiker); forskjellen skyldes når tellingen ble tatt og at 24 tidlige cross-section-screens kun er ført som plassholdere. Registeret har 1058 rader totalt inkludert dubletter og benchmark-poster.
- I tillegg ble ca. 170 beskrivende intraday-statistikker og ca. 12 ulogg-førte diagnostikker undersøkt (bare 1 intraday-post i registeret). **Ærlig antall "ting sett på" er trolig 700 eller mer.** [EMPIRICAL på logg, ASSUMPTION på resten]
- **DSR-konsekvens:** med N rundt 500 forsøk er det forventede maksimum av ren-støy-Sharpe omtrent 3 standardavvik av forsøks-Sharpe-fordelingen (standard ekstremverdi-tilnærming for N i hundrevis). Med to års VAL har en årlig Sharpe-estimator en standardfeil på omtrent 0,7 til 1; en Sharpe godt over 2 ville trengt for å skille seg fra det beste av 500 støytrekk. Ingen kandidat nærmet seg dette (beste VAL-Sharpe for en pre-registrert strategi: ca. 0,36 til 0,49 på delkomponenter). Derfor beregnet ingen forfatter DSR på TEST; ingen TEST ble åpnet. Den eneste DSR-verdien i systemet er h00 (buy-and-hold) med n_trials=1: 0,75, noe som ikke er et funn om edge, bare en pipeline-sjekk.
- Konsekvens: selv om en strategi hadde sett pen ut i VAL, er signifikans-terskelen etter 500+ forsøk høy nok til at null-resultatet er forventet.

---

## 5. Realistiske forventninger for NOK 10k / 50k / 100k

Dette er spenn fra historiske rullerende utfall (BTC B&H, etter 22 % skatt og 0,70 % kostnad), ikke prognoser. Fortid er bare én-to-tre sykluser. [EMPIRICAL, ASSUMPTION]

Historiske multipler for 1 år: verste ca. 0,30x, p10 ca. 0,50x, median ca. 1,6x (i en periode med kraftig oppgang). For 3 år: median 2,5-5x avhengig av starttidspunkt, men fremtiden trenger ikke gjentakelse. Sett derfor et bredt, deklarert-usikkert spenn for ett år: **omtrent -70 % til +100 % eller mer, med reell sannsynlighet (30-36 % historisk) for tap**.

| Startkapital | Verste historiske 1 år (0,30x) | p10 1 år (0,50x) | Median 1 år (1,6x, ikke forventning) | Kommentar |
|---|---|---|---|---|
| 10 000 | ca. 3 000 | ca. 5 000 | ca. 16 000 | Faste kostnader merkes: NOK-uttak koster 69 kr (0,7 %) |
| 50 000 | ca. 15 000 | ca. 25 000 | ca. 80 000 | |
| 100 000 | ca. 30 000 | ca. 50 000 | ca. 160 000 | Skattefradrag: tap kan føres mot andre gevinster |

Etter 2022-23 hadde en passiv BTC-holder rundt 0 %, en ETH-holder -17 % per år (CAGR). Aktive strategier hadde det typisk verre.

**Skatteeffekt (22 % i modellen):**
- Kjøp og hold: skatten betales først ved salg. På en gevinst på NOK 200k er skatten NOK 44k, men den utsettes og blir værende i kapitalen frem til salg (derfor latent skatt 1,5x kapital i fullvindu-simuleringen).
- Aktiv handel: årlig realisering reduserer CAGR med ca. 2 til 4,5 prosentpoeng (BTC B&H før/etter skatt: 40 % vs 35 %); vol-styring mistet ca. 7 pp til skatt og avgifter.
- Tap kan føres til fradrag i samme år og mot fremtidige gevinster; modellen bruker FIFO og tapsfremføring, men uavklarte punkter (funding-inntekt, perp-posisjoner, formuesskatt, om aktiviteten regnes som næring) er ikke modellert. Verifiser med skatteetaten/rådgiver.

---

## 6. Forslag til forward paper-trading-plan

Ingen aktiv kandidat overlevde VAL, så det finnes ingen kandidat å "promotere". Det rimelige er en liten, ærlig forward-test som kun skal falsifisere, ikke bekrefte:

**Kandidater (lav prior, kun fordi de er de nærmeste og med økonomisk mekanisme):**
1. **BTC SMA200-overlay på en del av posisjonen (alloc_B, s=0,5 og s=1,0 ikke tunet)** som ren drawdown-reduksjon, målt mot vol-matchet B&H.
2. **xs1-gated rotasjon** kun som negativ kontroll mot gated BTC (forventet resultat: ingen fordel).

**Regler:** Pre-registrer parametere (ingen endring), loggfør i `experiments/registry.jsonl`, papirhandel 12 måneder minimum med faktiske Firi-/Kraken-spreader samplet daglig (historikk for NOK-spread mangler, må samles inn fremover). Referanser: BTC B&H, vol-matchet B&H og kontantrente.

**Kill-kriterier (stopp og forkast hvis noen inntreffer):**
- Netto CAGR etter 22 % skatt og faktiske kostnader under vol-matchet B&H over 12 måneder, eller negativ over 6 måneder mens referansen er positiv.
- Maks drawdown større enn B&H eller større enn 30 % for overlayet.
- Mer enn 3 pp av den påståtte fordelen forsvinner når faktisk fill-rate og spread brukes.
- Realiserte kostnader over 1,25x antatt.
- Én enkelt regimeepisode (f.eks. ett bjørnemarked) står for hele fordelen.

---

## 7. Hva som ikke kan konkluderes

- Om aktive strategier aldri kan fungere: VAL er to år og ett regime (bjørn og gjenoppgang). Styrken er lav; en liten ekte edge kan ikke utelukkes.
- Om passiv BTC vil gi positiv avkastning fremover: ikke avgjørbart fra data; TEST-Sharpe KI [-0,75; 1,53].
- Sann overlevelsesskjevhet (døde coins), og en point-in-time-liste over hva Firi/Kraken noterte: mangler.
- Firi-spread-historikk og Firi-premie: bare én snapshot (2026-12-01), ingen historikk.
- Funding-carry fremover: Kraken Futures-data starter først 2025-11, og tilgjengelighet for norsk retail er ikke dokumentert; skattebehandling er uavklart.
- Intraday-basis (kun daglig lukkekurs målt), børsrisiko (FTX-type), USDT-depeg, margin-likvidasjon: ikke modellert.
- ETH OI før 2021-12, DVOL før 2021-03, HY-spreader, point-in-time on-chain, M2-vintageforskjeller: ikke testbart.
- Tilfeldig utfall av TEST for alle aktive hypoteser: TEST er aldri åpnet (bortsett fra h00), så post-2023 ytelse for aktive strategier er ukjent. Åpne ikke TEST for å "se hva som skjedde".

---

## Test

`pytest` ble kjørt: **213 passed, 0 failed** (14,5 s).
