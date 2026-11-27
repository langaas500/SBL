# Matematikk-kunnskapsbase for krypto-boten (spot, long/flat, Firi/Kraken, norsk skatt)

Dato: 2026-11-27 (revidert etter revisjon, se `revisjonslogg.md`). Der skeptikerne har rettet noe, står den rettede versjonen. Litteraturhenvisninger er hentet fra hukommelsen og er ikke verifisert på nett. Alle simuleringer er modellresultater, ikke markedsdata.

**Merking av påstander.** **PROOF** = matematisk følge av oppgitte forutsetninger (gyldig bare innenfor disse). **EMPIRICAL** = observert i data eller i en navngitt simulering (utvalg/frø oppgitt; "modell-EMPIRICAL" betyr simulert, ikke markedsdata). **ASSUMPTION** = antakelse, skjønn eller tommelfingerregel som ikke er målt. En PROOF er aldri sterkere enn forutsetningene bak den. Standardforutsetninger som gjentas under: avkastning iid med konstant, kjent sigma; ingen vol-klynging eller regimeskift; null kostnad og null skatt med mindre annet er oppgitt.

---

## 0. Kort sammendrag

1. Boten har liten dokumenterbar edge. [ASSUMPTION: iid, kjent konstant sigma] Under t=2, iid og 50 % styrke trengs ca. 11-16 år for å skille Sharpe 0,5 fra 0; for Sharpe under ca. 0,6 er en edge dermed bare påvisbar med lav styrke på 10-12 års kryptodata. Dette er ikke bevis for at edge er null, bare at den ikke kan bekreftes med rimelig styrke.
2. Kostnader er sentrale. Break-even per runde er 1,4 % ved Firi 0,70 % per side (PROOF, aritmetikk; avgiftsnivå EMPIRICAL fra firi.com/no/priser 2026-11-27) og kommer i tillegg til spread, slippage, FX og andre kostnader (se 2.1). Antall runder per år bør holdes lavt, men "1-4" er en tommelfingerregel som følger av antatt brutto edge G = 10-20 % og kost 1,4-1,7 % (ASSUMPTION), ikke et resultat. Ved N >= 4 dominerer gebyrene; ved N <= 2 dominerer skatt og eksponering.
3. Ikke bruk full Kelly. Bruk en brøkdel av en shrunket Kelly. I den testede modellen (ASSUMPTION: mu=0,20, sigma=0,70, mu_hat ~ N(mu, sigma^2/T), klipp [0,1], ingen shrinkage, null kost) gir full Kelly ca. 0 vekst på 2-4 års data (modell-EMPIRICAL, eksakt kvadratur); ved mu=0,40 gir den ca. 11-12 %/år. Konklusjonen er betinget og ikke universell.
4. 30 % drawdown er svært sannsynlig for en alltid-investert posisjon i en iid-modell med 60 % vol (modell-EMPIRICAL, > 98 % over 3 år). Dette er avledet fra modellen, ikke fra historiske drawdown-data; historiske data (BTC) står i crypto-kunnskapsbasen.
5. Botens realistiske verdi er trolig drawdown-kontroll, ikke høyere CAGR enn buy-and-hold [ASSUMPTION, støttet av simuleringer i antatte prosesser]. Standardvalget er "ikke handle" inntil netto edge etter alle kostnader og skatt er testet.
6. Skatt: 22 % på nettoresultat per inntektsår, tap fradragsberettiget (Skatteetaten, primærkilde; se 2.4). Hver realisering mister utsettelsesverdien, og latent skatt ved testens slutt må regnes med i sammenligning mot buy-and-hold.

Kortversjon av hva som er bevist og hva som er antatt: formler (Kelly, break-even, MinTRL-algebra, Holm, arcsin-mapping) er PROOF; alle tall som avhenger av sigma, mu, IC, gebyr eller G er ASSUMPTION eller modell-EMPIRICAL.

---

## 1. Kelly og posisjonsstørrelse

### 1.1 Formler

- Kontinuerlig Kelly (Merton/GBM): `f* = (mu - r) / sigma^2`
- Vekstrate: `g(f) = r + f(mu - r) - 0,5 f^2 sigma^2`
- Maksimal vekst: `g* = r + 0,5 S^2`, der `S = (mu - r)/sigma` er Sharpe.
- g(f) = 0 ved f = 2f*. Å satse mer enn 2x Kelly gir negativ vekst selv med positiv edge.
- Diskret (binær) Kelly: `f* = p - q/b`. Eksempel: p=0,4 og b=2,5 gir f*=0,16.
- Generelt diskret: maksimer `E[ln(1 + f R)]`.
- Fraksjonell Kelly: vekst som andel av maks er `c(2 - c)`.
- Vince optimal f: maksimer `TWR(f) = prod(1 + f * (-x_i / |verste tap|))`.
  - Vinces f er en andel av verste historiske tap, ikke av egenkapitalen.
  - Egenkapitalandelen er `f_vince / |verste tap|`.
  - Resultatet er hypersensitivt for ett enkelt verste tap.
- CRRA-kobling: Kelly tilsvarer log-nytte (gamma=1). Fraksjonell Kelly c tilsvarer gamma ≈ 1/c, så halv Kelly er ca. gamma=2.
- Estimeringsfeil: `se(mu_hat) = sigma / sqrt(T_år)` og `t = S * sqrt(T)`.
- Bayesiansk shrinkage: `c_shrink = tau^2 / (tau^2 + sigma^2/T)`, der tau er prior-standardavviket til sann mu. Baker-McHale gir omtrent `c ≈ f*^2 / (f*^2 + Var(f_hat))`. Dette er heuristisk og ikke utledet her.
- Sizing med usikker edge: `f = c * S_shrunk / sigma_prognose`, med `S_shrunk = S_hat * signalvarians / (signalvarians + se^2)`.

### 1.2 Drawdown-sannsynlighet (korrigert)

Formelen `P(noen gang W_t/W_0 <= x) = x^(2/c - 1)` gjelder fall til andel x av **startkapitalen**. [PROOF under: GBM, kjent mu, kontinuerlig overvåkning, uendelig horisont, c < 2.] Den gjelder ikke drawdown fra løpende toppunkt, og er en **øvre grense** for enhver endelig horisont. Over uendelig horisont inntreffer en peak-drawdown av enhver størrelse med sannsynlighet 1, så peak-drawdown er horisontavhengig. "Full Kelly har 50 % sjanse for å falle til halv startkapital" er riktig (uendelig horisont). "50 % sjanse for 50 % drawdown fra topp" er ikke riktig.

Generalisert for fast andel f: `exp(2 m ln x / v)` med `m = f*mu - 0,5 f^2 sigma^2` og `v = f^2 sigma^2`.

Krevd c for sannsynlighet p for noen gang å treffe nivå (1-D) fra start: `c = 2 / (1 + ln p / ln(1-D))`. For "5 % sjanse for noen gang -40 %" gir det c ≈ 0,29. Dette er en tilnærming fra start, ikke en peak-til-bunn-garanti.

Tabell (analytisk, fra start):

| c | Vekst som andel av maks | P(noen gang -50 %) | P(noen gang -70 %) |
|---|---|---|---|
| 0,25 | 0,438 | 0,8 % | ~0 % |
| 0,5 | 0,75 | 12,5 % | 2,7 % |
| 0,75 | 0,938 | 31,5 % | 13,4 % |
| 1 | 1,0 | 50 % | 30 % |
| 1,5 | 0,75 | 79,4 % | 66,9 % |
| 2 | 0 | 100 % | 100 % |

Eksakte 5-års-verdier for P(noen gang -50 % fra start) (PROOF, samme forutsetninger, endelig horisont T=5, sigma=0,70, mu=0,20): c=0,25: ca. 0,0001 %; c=0,5: 0,97 %; c=1: 19,1 %; c=1,5: 41,6 %. Verdiene i tabellen over (0,8 % / 12,5 % osv.) er uendelig-horisont-grenser og må ikke leses som 5-årstall. P(peak-til-bunn > 50 % over 5 år) er en annen og større størrelse (42 % ved c=1, se 1.3). For daglig (diskret) overvåkning er den kontinuerlige formelen litt for høy (ca. 0,7-1,2 prosentpoeng i tilsvarende kontroll i kap. 5).

### 1.3 Simulert peak-drawdown over 5 år

Oppsett [modell-EMPIRICAL, ikke markedsdata]: sigma=70 %, mu=20 % (aritmetisk), Student-t med df=4 skalert til enhetsvarians, daglig rebalansering med konstant andel av egenkapitalen, 10 000 stier, 5 år, seed 1, kun daglige close (intradag- og gap-drawdown undervurderes). ASSUMPTION: iid, konstant kjent sigma, null kost, null skatt, r=0 (mu er meravkastning over NOK-kontanter). f*=0,408 og g*=4,08 %/år (PROOF). MC-standardfeil for sannsynligheter nær 40 % er ca. 0,5 prosentpoeng (ikke rapportert i scriptet; `mc_se_prop`).

Tabellen er reprodusert med scriptet (seed 1) ved revisjon. Den tidligere tabellen avvek med opptil ca. 1 prosentpoeng (2-3 MC-standardfeil), trolig fra et annet frø; den er erstattet. Kolonnene P(tap), p95 maxDD er ikke reprodusert for alle rader (merket med ca.).

| c | f | Median CAGR | p5 CAGR | P(tap over 5 år) | Median maxDD | p95 maxDD | P(maxDD>50 %) |
|---|---|---|---|---|---|---|---|
| 0,25 | 0,10 | 1,8 % | -3,4 % | ca. 29 % | 14 % | ca. 25 % | 0 % |
| 0,5 | 0,20 | 3,1 % | -7,1 % | 31,5 % | 26 % | ca. 45 % | 2,0 % |
| 0,75 | 0,31 | 3,9 % | -11,2 % | ca. 34 % | 37 % | ca. 61 % | 18,0 % |
| 1 | 0,41 | 4,4 % | -15,7 % | 36,6 % | 47 % | ca. 72 % | 42,0 % |
| 1,5 | 0,61 | 3,0 % | -24,9 % | ca. 44 % | 64 % | ca. 86 % | 82,0 % |
| 2 | 0,82 | -0,1 % | -34,1 % | 50,3 % | 76 % | ca. 94 % | 96,7 % |

Teoretisk median-CAGR ved c=1 er 4,17 % (PROOF); simulert 4,4-4,5 % ligger ca. 1-2 standardfeil høyt (årsak ikke undersøkt: høyere ordens ledd under t4, eller støy). Tidligere sitert "4,1 %" var teoriverdien, ikke et simulert tall.


Fast andel f, med sann mu=0,2 og sigma=0,7:

| f | Vekst g |
|---|---|
| 0,10 | 1,8 % |
| 0,20 | 3,0 % |
| 0,41 | 4,1 % |
| 0,60 | 3,2 % |
| 0,82 (=2f*) | -0,1 % |
| 1,0 (fullt investert) | -4,5 % |

Selv f=1 er 2,4x Kelly ved Sharpe 0,3 (egentlig 0,286, PROOF-aritmetikk). Fullt investert er over-Kelly med mindre mu >= sigma^2 (ca. 49 % drift ved 70 % vol). Merk at mu=0,20 med sigma=0,70 gir buy-and-hold geometrisk vekst på 0,20-0,245 = -4,5 %/år: scenariet er en verden uten reell edge over buy-and-hold, ikke et gunstig referansetilfelle.

### 1.4 Edge-estimering ødelegger Kelly

Forventet sann vekst (%/år) når boten bruker `f = clip(c * mu_hat / sigma^2, 0, 1)` og `mu_hat ~ N(mu, sigma^2/T_est)`. Kolonner er T_est = 2 / 4 / 8 / 16 år, og se(mu_hat) er 0,49 / 0,35 / 0,25 / 0,17 (PROOF). Tallene er modell-EMPIRICAL beregnet med **eksakt kvadratur** (`est_growth_exact`); den tidligere 200k-trekk-MC stemmer innen ca. 0,05 prosentpoeng. ASSUMPTIONS: kjent konstant sigma=0,70, fast sann mu, uforandret mu_hat-støy (ingen data-snooping, ingen autokorrelasjon), **ingen shrinkage eller prior** (selv om anbefalingene bruker shrinkage; shrinkage er ikke testet her), klipp [0,1] (long/flat med tak 1), null kost, null skatt.

| Sann mu | c | 2 år | 4 år | 8 år | 16 år |
|---|---|---|---|---|---|
| 0,20 (g*=4,1) | 1 | -0,5 | 0,1 | 0,9 | 1,8 |
| 0,20 | 0,5 | 1,2 | 1,8 | 2,3 | 2,5 |
| 0,20 | 0,25 | 1,8 | 1,8 | 1,7 | 1,7 |
| 0 (ingen edge) | 1 | -6,4 | -4,6 | -2,9 | -1,5 |
| 0 | 0,5 | -2,9 | -1,6 | -0,8 | -0,4 |
| 0 | 0,25 | -0,8 | -0,4 | -0,2 | -0,1 |
| 0,40 (g*=16,3) | 1 | 11,1 | 12,2 | 13,4 | 14,5 |
| 0,40 | 0,25 | ca. 7 | ca. 7 | ca. 7 | ca. 7 |

For mu=0,10 (g*=1,0) og 4 års data: full Kelly -3,1, halv -0,4, kvart +0,4.


Tolkning (modellbetinget, ikke universell):

- Med mu=0,20 og 2-4 års estimeringsdata gir full Kelly ca. 0 vekst i denne modellen; ved mu=0,40 gir full Kelly 11-12 %/år. Resultatet gjelder estimeringsstøy N(0, sigma^2/T), ingen shrinkage, klipp [0,1] og mu=0,20.
- Kvart Kelly sine 1,8 % av g*=4,1 % tilsvarer ca. 44 %, men det tallet er bare `c(2-c)` = 0,4375 (PROOF, uten estimeringsfeil), ikke et resultat av estimeringssimuleringen.
- Rangeringen av halv og kvart Kelly avhenger av ukjent sann mu og T: ved mu=0,20, T=4 er halv (1,83) og kvart (1,78) praktisk talt like; ved T=8-16 slår halv kvart (2,28/2,55 mot 1,74/1,71); kvart slår halv ved T=2 (1,77 mot 1,17) eller lavere mu (mu=0,10, T=4: halv -0,4, kvart +0,4). Tidligere påstand om at kvart Kelly er "eneste regime som beholder noe" er trukket tilbake.
- "Overestimering er dyrere enn underestimering": g(f) er kvadratisk, så tapet er **symmetrisk** i f - f* (PROOF). Asymmetrien i tabellen skapes av klippingen (gulv 0, tak 1). Uten klipp er E[g] ved mu=0,2, T=2, c=1 lik -20,9 %/år mot -0,5 med klipp. Konklusjonen gjelder altså long-only-regelen med tak 1, ikke Kelly generelt.

### 1.5 Fete haler og vol-targeting

- Fete haler endrer optimal f lite under daglig rebalansering (teori: f* ≈ mu/sigma^2 ved endelig varians, PROOF-nivå; ASSUMPTION om daglig rebalansering). Tidligere påstand om empirisk optimum 0,41 (df=3, 4, 6) mot 0,39 (normal) er trukket tilbake som funn: scriptet produserer ikke tallene, og en kontroll med 1e7 trekk ga 0,376 / 0,422 / 0,417 / 0,401 for df=3 / 4 / 6 / normal, altså MC-støy. Forskjellen 0,39 vs 0,41 er ikke oppløsbar. Gap større enn rebalanseringsintervallet, vol-klynging og leverage kan likevel gi avvik fra teorien.
- Enkeltbar-tap for spot med f<=1 er maks f av egenkapitalen. Totalt ruin skjer bare ved f=1 og et -100 %-trekk i aktiva.
- Vol-targeting: `f_t = min(1, sigma_mål / sigma_hat_t)`, med EWMA `v_t = lambda v_{t-1} + (1-lambda) r_t^2` og lambda=0,94.
- Simuleringen av vol-targeting (to regimer 45 %/100 % vol, Sharpe 0,3, t4) viste ingen drawdown-gevinst [modell-EMPIRICAL, **ikke reprodusert**, v.py mangler; skal ikke siteres som evidens mot vol-targeting]:

  | Strategi | CAGR | p5 CAGR | Median maxDD | p95 maxDD |
  |---|---|---|---|---|
  | Fast f=0,4 | 4,2 % | -16,3 % | 49,5 % | 73,6 % |
  | Vol-mål 28 % | 4,9 % | -16,8 % | 50,1 % | 75,1 % |

  Dette tallet er **ikke reprodusert** av skeptikeren (v.py mangler). Det er modellspesifikt og gjelder bare denne EWMA-estimatoren og dette målet. Det er ikke generelt bevis mot vol-targeting.
- Litteratur: Moreira & Muir (2017) og Harvey et al. (2018) finner gevinster i aksjer og risikofaktorer. Cederburg, O'Doherty, Wang og Yan (2020) finner at gevinstene ikke er robuste out-of-sample. Gevinst i krypto er ikke dokumentert.

---

## 2. Gebyrer, break-even og skatt

### 2.1 Gebyrfakta og kostnadskomponenter

Kostnad per handel består av komponenter som **ikke skal slås sammen**. Alle break-even- og netto-tabeller under bruker bare gebyr (og der oppgitt spread), og antar at ordren fylles.

| Komponent | Firi | Kraken Pro | Status |
|---|---|---|---|
| Maker-gebyr | 0,70 % (ingen maker/taker-skille på prissiden) | 0,40 % (starter, $0+ 30d); 0,22 % ($10k+) | EMPIRICAL (firi.com/no/priser og kraken.com/pro/fees, hentet 2026-11-27) |
| Taker-gebyr | 0,70 % | 0,80 % (starter); 0,38 % ($10k+) | samme |
| Spread (kryssing) | **3-8 % observert i ett øyeblikksbilde** (BTCNOK ca. 3,2 %, ETHNOK ca. 7,7 %, SOLNOK ca. 4,0 %, XRPNOK ca. 3,8 %) | ikke målt | EMPIRICAL, n=1 snapshot, tynne bøker; tidsfordeling ukjent |
| Slippage/markedspåvirkning | ukjent; beste BTC-bid var 0,001 BTC dyp i snapshotet | ikke målt | ASSUMPTION |
| FX | NOK-basert, ingen FX | NOK ikke blant Krakens bank-finansieringsvalutaer (USD, EUR, GBP ...); trolig EUR via SEPA, så NOK-EUR-konvertering kommer til; størrelse ikke målt | EMPIRICAL (valutalisten) / ukjent |
| Annet | kortkjøp 3,9 % + 0,7 %; direkte kjøp 1-3 % påslag; uttak 69 NOK; krypto-uttaksgebyr (BTC 0,0001, ETH 0,0025) | SEPA-gebyr ikke funnet; Instant Buy/Sell 1 % + spread | EMPIRICAL (Firi) / ukjent |

- **Firi:** siden viser ett flatt gebyr på 0,70 % for kjøp og salg, uten volumtrapp. Antakelse (ASSUMPTION inntil et ekte fyll er sjekket): 0,70 % både maker og taker, altså 1,4 % rundtur i gebyr. API-et eksponerer et `isMaker`-felt i handelshistorikk, så faktisk avgift per side kan verifiseres med autentisert konto (ikke gjort). Markedsordre-pris kan avvike opptil 3 % fra estimatet; "opptil 3 %" er en øvre grense, ikke typisk verdi.
- **Kraken Pro (spot, 30d volum):** $0+ maker 0,40 / taker 0,80 %; $2,5K+ 0,30/0,60; $10K+ 0,22/0,38; $25K+ 0,20/0,35; $50K+ 0,15/0,30; $100K+ 0,12/0,25. Markedsordre betaler alltid taker. Ikke-fylte kansellerte ordrer koster ingenting. Tidligere sitert "0,25 % / 0,40 %" og "0,16 % / 0,26 %" er ikke bekreftet av offisiell side og er fjernet som scenario.
- **Ikke antatt at limit-ordre alltid fylles.** En passiv limit-ordre kan stå ufylt (tapt trend-inngang, opportunity cost) eller fylles bare når kursen går mot oss (adverse selection). Break-even-tabellene gjelder betinget på fyll. Fyllsannsynlighet p_fill og kost av ikke-fyll må måles i live/papirhandel; Firi dokumenterer heller ikke post-only, IOC eller market-ordre (kun bid/ask limit).
- Spread: 0,3 % brukt i enkelte scenarioer under er en ASSUMPTION og er langt under det som ble observert på Firi (3-8 %, ett øyeblikksbilde). Scenarioene med 0,3 % spread er derfor optimistiske for Firi taker-flyt.


### 2.2 Break-even per runde (eksakt)

Formel (PROOF, aritmetikk): `r* = 1/(1-f)^2 - 1 ≈ 2f`, der f er kostnad per side. Spread s legges til som `f -> f + s/2` (ASSUMPTION: spread delt likt per side). For blandet fyll: `r* = 1/((1-f_kjøp)(1-f_salg)) - 1`.

| Scenario | Kostnad per side | Break-even runde |
|---|---|---|
| Firi, 0,70 % maker og taker | 0,70 % | **1,415 %** |
| Firi + 0,3 % spread (ASSUMPTION, se 2.1) | 0,85 % | **1,722 %** |
| Kraken starter, maker/maker (0,40 %) | 0,40 % | **0,805 %** |
| Kraken starter, maker inn + taker ut | 0,40 / 0,80 % | 1,211 % |
| Kraken starter, taker/taker (0,80 %) | 0,80 % | **1,619 %** |
| Kraken $10k/30d, maker/maker (0,22 %) | 0,22 % | 0,441 % |
| Kraken $10k/30d, maker + taker | 0,22 / 0,38 % | 0,603 % |
| Kraken $10k/30d, taker/taker (0,38 %) | 0,38 % | 0,764 % |

Kun gebyr; spread, slippage, FX og ikke-fyll kommer i tillegg. Tidligere verdi "1,613 %" for Kraken taker var feil (riktig 1,619 %) og er rettet.


Rettelse: 0,40 % per side er Krakens **maker**-sats (starter), ikke taker. Med taker-fyll er Kraken starter (1,619 %) ikke billigere enn Firi (1,415 %). Kraken er bare billigere hvis boten pålitelig får maker-fyll (post-only), og kontoens faktiske nivå og fyllrate må bekreftes. På $10k/30d-nivå er Kraken-gebyrene 0,44-0,76 %, men retail-volum til en lavfrekvent bot vil ligge på starter-nivå.

Firi-markedsordre med inntil 3 % per side gir inntil ca. 6,3 % break-even (ca. 4,4x limit). Det er en øvre grense (ASSUMPTION fra sekundære observasjoner og Firis egen "opptil 3 %"-tekst), ikke typisk verdi. Observert spread (3-8 %) er i seg selv større enn gebyret, så en taker-rundtur på Firi koster i praksis ca. 4,5-17 % (EMPIRICAL, ett snapshot).

### 2.3 Maks antall runder per år

`N* = G / c`, der G er brutto årlig edge og c er kostnad per runde. [PROOF-aritmetikk i en **lineær kostmodell som behandler G som uavhengig av N**; G er ukjent og kan ikke estimeres presist fra få års data (kap. 3).] Dette er nullpunktet. Regelen "godt under halvparten av N*" (ofte `N_max = 0,25 * G/c`) er en **tommelfingerregel (ASSUMPTION)**; sikkerhetsfaktoren 0,25 og G er ikke utledet fra data.

| G (brutto edge) | c=0,8 % | c=1,4 % (min. hold) | c=1,7 % |
|---|---|---|---|
| 10 % | 12,5 | 7,1 (ca. 51 d) | 5,9 |
| 20 % | 25 | 14,3 (ca. 26 d) | 11,8 |
| 40 % | 50 | 28,6 (ca. 13 d) | 23,5 |

Med faktor 0,25 gir G=10-20 % og c=1,4-1,7 % omtrent 1,5-3,6 runder per år; ved c=0,8 % eller G=40 % blir samme regel 3-12. "1-4 runder per år" gjelder derfor bare **hvis** en brutto edge på 10-20 % faktisk finnes. Et mindre antall handler er ikke i seg selv bedre dersom edge per handel er gitt; budsjettet skalerer med G/c. "Runde" = kjøp + salg, ikke enkeltordre.


### 2.4 Skatt (22 %, sekundærkilder)

Primærkilde: Skatteetaten, Skatte-ABC kap. V-13 (virtuelle eiendeler) og siden om skatteregler for virtuell valuta, lest 2026-11-27 (EMPIRICAL, offisiell tekst). Tidligere versjon bygde på sekundærkilder.

- **Sats:** gevinst på virtuelle eiendeler er alminnelig inntekt med 22 % (2026), og **tap er fradragsberettiget** til samme sats (sktl. 6-2, V-13-3.4.1). Ingen skjermingsfradrag og ingen oppjustering (1,72) for krypto.
- **FIFO/FIFU er IKKE påkrevd.** V-13-3.4.5: skattyter skal selv avgjøre hvilket objekt som er solgt, og "det er ikke noe krav om at det objektet som er kjøpt først må selges først. Det gjelder altså ikke noe FIFU-prinsipp." Praktisk følge: lot-valg (spesifikk identifikasjon) er tillatt, men skattyter må kunne dokumentere valget, så boten må føre kostnadsbasis per lot. Om gjennomsnittsmetode er akseptert er ikke angitt i sidene som ble lest (ukjent). Tidligere påstand om at kilder er uenige om FIFO er trukket tilbake.
- **Verdsettelse:** gevinst/tap = utgangsverdi minus inngangsverdi (V-13-3.4.4). Handelsgebyr legges til inngangsverdi ved kjøp og trekkes fra utgangsverdi ved salg (V-13-3.1.3, V-13-3.3).
- **Realisasjon:** krypto-til-krypto-bytte, konvertering og betaling for varer er realisasjon (V-13-3.4.1); også bridging/wrapping og innskudd i likviditetspool. Staking/mining-belønning er kapitalinntekt til markedsverdi ved mottak, som blir inngangsverdi (V-13-3.1.1, 3.2).
- **Valuta:** ved oppgjør i utenlandsk valuta gjelder sammenslåingsprinsippet (V-13-3.4.6): kursendringer inngår i samlet NOK-resultat. Hvilken NOK-kurskilde som skal brukes per transaksjonsdato er ikke angitt i sidene som ble lest.
- **Formuesskatt:** beholdning teller til omsetningsverdi 1. januar året etter inntektsåret (V-13-2); egen verdsettelse. Sats, bunnfradrag og eventuell verdsettelsesrabatt for krypto er ikke verifisert.
- **Næringsrisiko:** hyppig, systematisk korttidshandel kan klassifiseres som virksomhet (V-13-3.5.1: systematikk, antall transaksjoner, omsetning, kortsiktig gevinsthensikt). En høyfrekvent bot har reell risiko; rådfør revisor. Konsekvenser for næring er ikke modellert her.
- **Tapsframføring og omgåelse (UVERIFISERT):** hvordan netto tap i et år framføres/motregnes for en privatperson, og om generell omgåelsesregel (sktl. 13-3, Skatte-ABC T-10) rammer salg og gjenkjøp ved årsskifte for å realisere tap, er ikke lest. Bygg ingen logikk på tax-loss harvesting. Konkurs-tap er fradragsberettiget først når endelig bekreftet (V-13-3.4.8), så børs-svikt gir ikke umiddelbart fradrag.
- ASSUMPTION i modellene under: et netto tap gir full skatteverdi 22 % mot annen skattepliktig inntekt samme år (framføringsreglene er ikke verifisert).


Utsettelsesverdi (10 år, null kostnader; deterministisk konstant vekst, ingen tap-år; PROOF innenfor modellen):

| Brutto CAGR | Skatt kun ved slutt | Skatt realisert hvert år |
|---|---|---|
| 30 % | 27,07 % | 23,4 % |
| 15 % | 12,94 % | 11,7 % |

Skatt hvert år gir netto CAGR lik 0,78 x brutto (PROOF i deterministisk modell uten tap-år). Hver realisering mister rentes rente på betalt skatt.

Formel for buy-and-hold etter skatt: `W_T = (1+g)^T - t((1+g)^T - 1)`, og `CAGR = W_T^(1/T) - 1`.

**Skattemodell som backtester og simuleringer skal bruke (per inntektsår).** De deterministiske tabellene under skatter hver syklus og har aldri tap, så de tester ikke dette:

1. Per inntektsår y: `R_y = sum(realiserte gevinster) - sum(realiserte tap)` etter at gebyrer er kapitalisert i inngangs-/utgangsverdi. Skatt `T_y = 0,22 * R_y`. Skatten forfaller etter året, ikke ved hver handel.
2. Tapsår (`R_y < 0`): skatteverdi `0,22 * |R_y|` bare hvis det finnes annen skattepliktig inntekt å motregne mot (ASSUMPTION; framføring ikke verifisert). Modellér to varianter, "full verdi samme år" og "ingen verdi, ingen framføring", og vis begge.
3. Utsettelse: urealisert gevinst er ikke skattlagt. Buy-and-hold betaler skatt først ved salg.
4. **Latent skatt ved testens slutt:** `T_latent = 0,22 * max(0, MV_slutt - kostnadsbasis_total)` (netto over alle lots, tap kan motregne). Rapporter alltid begge: netto CAGR etter *betalt* skatt og etter *betalt + latent* skatt (likvidasjonsjustert). Sammenlign strategi og buy-and-hold på samme basis; å sammenligne strategi med betalt skatt mot buy-and-hold med ubetalt latent skatt overdriver strategiens ulempe, og omvendt.
5. Lot-føring: spesifikk identifikasjon er tillatt (ikke FIFU-krav), men valget må dokumenteres. Oppgi hvilken regel backtesten bruker (FIFO, gjennomsnitt eller skatteminimerende lot), og at den er en modellantakelse.
6. Gebyrer: kapitaliseres i inngangsverdi og trekkes fra utgangsverdi (V-13). Buy-and-hold-referansen må også betale inngangs- og utgangskostnad, ellers er sammenligningen skjev med ca. c.
7. NOK-resultat: ved EUR/USD-handel inngår kursendring i NOK-resultatet (sammenslåingsprinsippet). Formuesskatt og eventuell virksomhetsklassifisering er ikke inkludert og må vurderes separat.

### 2.5 Netto-CAGR etter skatt (10 år, 60 % eksponering, alpha 0, BH brutto 30 %)

Radene er kostnad per runde og kolonnene er runder per år. Buy-and-hold etter skatt er 27,07 %.

| Kostnad | 1 | 2 | 4 | 8 | 12 | 26 |
|---|---|---|---|---|---|---|
| 0,5 % | 12,84 | 12,29 | 11,36 | 9,60 | 7,90 | 2,15 |
| 0,8 % | 12,57 | 11,75 | 10,31 | 7,56 | 4,89 | -4,97 |
| 1,4 % | 12,02 | 10,69 | 8,24 | 3,58 | -1,11 | -18,77 |
| 1,7 % | 11,75 | 10,16 | 7,22 | 1,64 | -4,63 | -24,91 |

Samme med BH brutto 15 % (BH etter skatt 12,94 %):

| Kostnad | 1 | 2 | 4 | 8 | 12 | 26 |
|---|---|---|---|---|---|---|
| 0,5 % | 6,40 | 5,95 | 5,11 | 3,48 | 1,87 | -4,52 |
| 0,8 % | 6,15 | 5,45 | 4,13 | 1,55 | -1,23 | -11,71 |
| 1,4 % | 5,64 | 4,46 | 2,18 | -2,81 | -8,12 | -24,53 |
| 1,7 % | 5,39 | 3,96 | 1,22 | -5,14 | -11,40 | -30,23 |

Med alpha 5 %/år, BH 30 % og kostnad 1,4 %: 16,53 / 15,06 / 12,47 / 7,60 / 2,98 / -14,71. Med kostnad 0,5 %: 17,38 / 16,73 / 15,72 / 13,87 / 12,09 / 6,11.

Alpha som kreves for å matche BH etter skatt:

| BH brutto | Kostnad | 2 runder/år | 4 runder/år | 8 runder/år |
|---|---|---|---|---|
| 30 % | 1,4 % | +18,9 % | +22,6 % | +29,8 % |
| 30 % | 0,8 % | +17,4 % | | |
| 15 % | 1,4 % | +10,4 % | +13,6 % | +20,2 % |

Viktige forbehold, korrigert av revisjonen:

- **"Alpha" er feilbetegnet.** Modellen gir strategien 60 % eksponering med `G = (1+g)^0,6 x (1+alpha)`, en vilkårlig potensskalering som er geometrisk, ikke volatilitetsbasert, og ikke risikomatchet mot buy-and-hold (40 % kontanter senker både vol og drawdown). Ved null kostnad og årlig skatt trengs allerede ca. +15,1 % ved e=0,6 (g=30 %), mot bare +3,6 % ved e=1,0 (ren skatteeffekt). Av "+22,6 %" ved 4 runder/år er derfor ca. 15 poeng eksponeringshandikap og ca. 7,5 poeng gebyr og skatt. Les tabellen som "meravkastning over buy-and-hold som kreves, inkl. eksponeringsunderskudd", ikke som alpha. Med e=1,0 (isolerer gebyr + skatt) og c=1,4 %, g=30 %: ca. +7,0 / +10,3 / +16,9 % for 2 / 4 / 8 runder/år.
- **Kostnad på hele formuen.** Scriptet trekker kostnad på 100 % av formuen hver syklus selv om strategien bare er 60 % eksponert. Hvis bare handlet andel betaler kost, faller krevd alpha ved N=4, c=1,4 % fra 22,6 til 19,8 % (N=2: 18,9 til 17,5; N=8: 29,8 til 24,1). Tabellene overdriver gebyreffekten med ca. 3-6 poeng.
- **Skatt én gang per år** gir krevd alpha 18,4 / 21,7 / 28,8 % (N=2/4/8) mot 18,9 / 22,6 / 29,8 % per syklus, altså forskjell <= 1 poeng i denne deterministiske modellen. Den tidligere påstanden om at per-syklus-skatt "overdriver skattebyrden for N>1" er derfor liten her; den reelle effekten (innen-års tapsmotregning, framføring) kan ikke oppstå fordi banen ikke har tap.
- **Deterministisk, null volatilitet:** alle sykluser er gevinster, ingen tapsår, ingen drawdown, ingen regime. Tabellene er et kost-og-skatt-regnskap, ikke en strategisimulering, og asymmetrien i skatt (ingen refusjon av tap) er ikke testet.
- Buy-and-hold har null inngangs-/utgangskostnad i `bh()`, mens strategien betaler salgskost i siste syklus: sammenligningen er skjev med ca. c mot strategien.
- Kostnad per runde c er bare gebyr; spread, slippage, FX og ikke-fyll er ikke med (2.1). Gebyrnivå og skattesats er hentet fra primærkilder (2.1, 2.4); eksponering 60 %, BH-CAGR 15/30 % (30 % er en BTC-lignende overlevelses-utfallsverdi) og bull-regime er ASSUMPTION og ikke kalibrert mot data.
- Strategien "dominert av gebyr" gjelder ved N >= 4; ved N <= 2 dominerer skatt (utsettelsestap 3,6-4,4 poeng) og eksponering.
- I bear-regimer snur konklusjonen, fordi trend-unnvikelse av drawdown dominerer.

---

## 3. Statistisk validering og datalengde

### 3.1 Formler

- Sharpe-SE (iid normal, per periode): `SE = sqrt((1 + SR^2/2)/T)`. Annualisert er den ca. `sqrt(P) * SE_daglig`.
- Ikke-normal SE (Mertens/Opdyke): `SE = sqrt((1 - g3 SR + (g4-1)/4 SR^2)/(T-1))`. Her er g3 skjevhet og g4 **rå** kurtosis (normal = 3).
- Probabilistic Sharpe Ratio: `PSR(SR*) = Phi((SR_hat - SR*) sqrt(T-1) / sqrt(1 - g3 SR_hat + (g4-1)/4 SR_hat^2))`. Alle SR er per periode.
- Minimum Track Record Length: `MinTRL = 1 + [1 - g3 SR + (g4-1)/4 SR^2] (z_alfa / (SR_hat - SR*))^2`. Bruk ensidig z=1,645 for 95 %. Divider med 365 for år.
- Deflated Sharpe Ratio: PSR mot `SR0 = sqrt(V[SR_n]) ((1-gamma) Phi^-1(1 - 1/N) + gamma Phi^-1(1 - 1/(N e)))`, med gamma=0,5772. N er **effektivt** antall uavhengige forsøk.
- PBO (CSCV): del T x N-matrisen i S blokker (S=16 gir 12 870 kombinasjoner). Velg beste in-sample n*, beregn relativ OOS-rang `w = rang/(N+1)` og `lambda = ln(w/(1-w))`. PBO er andelen med lambda <= 0.
- Holm: sorter p-verdier og forkast mens `p_(k) <= alfa/(m-k+1)`. Stopp ved første brudd. Holm er uniformt sterkere enn Bonferroni.
- Blokk-bootstrap: bruk Politis-Romano stationary bootstrap (geometrisk blokklengde, snitt ca. T^(1/3)) eller circular block bootstrap med fast L. Koden under er circular med fast L.
- Fundamental lov: `IR ≈ TC * IC * sqrt(BR)` (Grinold 1989, Clarke-de Silva-Thorley 2002). TC er typisk 0,3-0,8.

### 3.2 Beregnede tall

**Datalengde for å skille årlig Sharpe fra 0.** Formelen er `år = k * ((z_alfa + z_styrke)/S)^2`. [PROOF under: iid avkastning, kjent konstant sigma, sann SR kjent og lik S, daglige data.] Konvensjonen må oppgis; tidligere versjon blandet dem. `k = 1 + S^2/2` (Lo 2002, iid normal SE) er valgfri korreksjon.

| Konvensjon | S = 0,5 | S = 1,0 |
|---|---|---|
| Ensidig 5 % (z=1,645), **50 % styrke** (ingen styrkeledd) | 10,8 år | 2,71 år |
| Samme, med fete haler (skjev -0,5, kurtosis 12; ASSUMPTION-inndata) | 10,99 år | 2,80 år |
| Tosidig 5 % (z=1,96), 50 % styrke | 15,4 år | 3,84 år |
| t=2 ("enkel regel" `(2/S)^2`), 50 % styrke | 16 år | 4 år |
| Ensidig 5 %, **80 % styrke** (z=1,645+0,842) | 24,7 år | 6,2 år |
| Ensidig 5 %, 80 % styrke, med Lo-korreksjon | ca. 27,8 år | ca. 9,3 år |

Tidligere tabelloverskrift "for t=2 (ensidig 95 %)" var feil: tallene 10,83/2,71 bruker z=1,645, ikke t=2 (som gir 16/4 år); begge sto på naboplass uten forklaring.

- 10,8 år er lengden der det *forventede* estimatet akkurat treffer kritisk verdi, altså ca. 50 % styrke (EMPIRICAL, egen simulering: n=2000, iid normal daglig, sann SR=0,5, 10,83 år gir forkastningsrate 0,488). Det er en nedre grense for en myntkast-test, ikke en tilstrekkelig lengde. Korrekt formulering: "Sharpe 0,5 kan ikke bekreftes med rimelig styrke på BTC/ETH-historikk; ca. 11 år er myntkast-terskelen, ca. 25 år gir 80 % styrke (alt under iid)". "Kan ikke valideres" som kategorisk utsagn er trukket tilbake; ca. 12 år BTC-data er et grensetilfelle for 50 % styrke, men utilstrekkelig for 80 % styrke.
- Hurdel SR*=0,5 med sann SR=1,0: 10,84 år (normal), 11,19 år (fete haler), samme 50 %-styrke-konvensjon; en parvis test mot BH kan bli kortere eller lengre fordi estimatene er korrelerte.
- Tosidig 5 % krever (1,96/1,645)^2 = 1,42x mer (PROOF).
- Annualisert Sharpe-SE inkluderer ledd `1 + SR^2/2`: ved SR=1 er SE 1,22 (1 år), 0,87 (2), 0,71 (3), 0,55 (5), 0,43 (8). Tidligere tabell (1,00 / 0,71 / 0,58 / 0,45 / 0,35) brukte nullhypotese-SE `1/sqrt(Y)` og er rettet; den er riktig bare under H0 (SR=0). Tilsvarende "(2/S)^2"-regelen er en tilnærming som utelater `S^2/2`-leddet (S=1,5: 1,8 år uten, ca. 3,8 år med).
- Autokorrelasjon øker kravet: AR(1) med rho=0,05 gir faktor `(1+rho)/(1-rho)` på varians, ca. 1,105 på år (PROOF for AR(1)-middelverdi; anvendbarhet ASSUMPTION). Vol-klynging og regimeskift gjør det verre. Daglige fete haler endrer lite (PROOF av formelen gitt de oppgitte skjev/kurtosis; de er ASSUMPTION, ikke estimert fra BTC/ETH). En kontroll viste at PSR-testens størrelse er ca. 5,3 % på iid t4 (EMPIRICAL, n=2000, 3 år); gjelder ikke avhengige avkastninger.
- Historikk: BTC har ca. 12 år og ETH ca. 9-10 år rimelig børsdata (ASSUMPTION fra hukommelse, ikke kontrollert mot datasett i repoet; den tidlige perioden 2014-17 er illikvid og regimene er ikke stasjonære). Alt avhenger av at samme ene sti ikke også er brukt til å velge strategien.


DSR (kryss-forsøk SR-std 0,5, skjev -0,5, kurtosis 12). SR0 er 0 (N=1), 0,787 (N=10), 1,265 (N=100) og 1,628 (N=1000).

| Observert SR / år | N=1 | N=10 | N=100 | N=1000 |
|---|---|---|---|---|
| 1,0 / 3 år | 0,956 | 0,641 | 0,326 | 0,143 |
| 1,0 / 5 år | 0,986 | 0,680 | 0,280 | 0,084 |
| 1,5 / 3 år | 0,994 | 0,885 | 0,654 | 0,415 |
| 2,0 / 3 år | 1,00 | 0,978 | 0,889 | 0,732 |

Forbehold (ASSUMPTION): kryss-forsøk-std er fastsatt til 0,5 og N er "effektivt" antall uavhengige forsøk (uobserverbart). Under nullhypotesen krymper den med ca. 1/sqrt(år). En kontroll med `v = 1/år` gir SR0 = 0,909 / 1,461 / 1,879 ved 3 år og 0,704 / 1,132 / 1,456 ved 5 år, mot tabellens 0,787 / 1,265 / 1,628 for begge. Tabellens 3-årskolonner undervurderer altså SR0 og 5-årskolonnene overvurderer den; tabellen er **ikke rettet** og skal leses som illustrasjon. DSR ved N=1 er bare PSR mot 0 (ingen deflatering). Approksimasjonen `emax` stemmer med simulert maks av N gaussiske SR innen ca. 0,02 (N=10: 0,787 mot 0,770 MC; EMPIRICAL, 4000 trekk), og er svakt oppjustert ved lav N.

Forventet maks årlig SR blant N rene støy-strategier over 3 år (modell-EMPIRICAL, simulert; uavhengige normale forsøk, sann SR 0): 0,94 (N=10), 1,44 (N=100) og 1,85 (N=1000) (ny kjøring ga 0,89 / 1,45 / 1,87). Over 4 år: 0,77 / 1,26 / 1,61 (stabilt over frø). En backtest-Sharpe på ca. 1,4 er det som tilfeldigheter alene gir **i gjennomsnitt** ved 100 **uavhengige** forsøk. For korrelerte forsøksfamilier er verdien mye lavere (K=100, rho=0 / 0,5 / 0,9: 1,25 / 0,89 / 0,39), så 1,4 er en øvre referanse, og det er et snitt, ikke en grense (maks har spredning).

PBO: enkeltverdier er svært frøavhengige. Egne kjøringer på ren iid-støy (T=1600, N=20, frø 1/2/3) ga PBO 0,23 / 0,57 / 0,88 (EMPIRICAL, 3 frø), og tidligere kjøring varierte 0,12-0,62; forventet verdi under null er ca. 0,5. Bruk ingen enkelt-PBO som bevis. Rapporter snitt og spredning over mange frø, og bruk alltid sammen med DSR. Implementasjonen gir NaN/PBO=1,0 stille for en konstant (aldri-handlende) strategi og er meningsløs ved N=1; de 12 870 kombinasjonene er sterkt avhengige.

Bootstrap-eksempel (iid-serie, sann SR 0,8, observert 0,78, 5 år): 95 % KI ca. [-0,1, 1,64]. Dette er i praksis normalteori-intervallet (SE ca. 0,45 gir ca. [-0,1, 1,66]) og gir ingen uavhengig evidens; serien er iid, så blokklengden har liten effekt og fordelen med blokker er ikke demonstrert. Blokk-koden er circular block bootstrap med fast L (ikke Politis-Romano), bruker global rng og ddof=0.

Holm-eksempel: p = [0,001, 0,01, 0,02, 0,04, 0,3] ved alfa 0,05 forkaster bare de to første.

### 3.3 Detekterbarhet for IC og hit rate

- `T = (2/IC)^2` uavhengige observasjoner for t=2 (PROOF under iid, tosidig ca. 5 %, ingen styrke): IC 0,02 gir 10 000, IC 0,05 gir 1 600, IC 0,10 gir 400. Overlappende fremtidsavkastninger reduserer effektivt T med omtrent horisonten.
- Hit rate mot IC (korrigert, kontinuerlig gaussisk signal og avkastning, **ubetinget** fortegnstreff over alle barer): `hit = 0,5 + arcsin(rho)/pi` (PROOF, Sheppard; bekreftet med 2M trekk). Selekterte handler (bare store signaler) har høyere treffrate enn den ubetingede: ved IC 0,10 og bare |x|>1,5 (13 % av barene) var treffraten 0,579 mot 0,532 ubetinget (EMPIRICAL, simulering). Derfor kan ikke break-even-treffprosent fra handelsnivå oversettes direkte til krevd IC.

  | IC | Hit rate (korrigert) | Gammel, feil formel |
  |---|---|---|
  | 0,02 | 50,6 % | 51,25 % |
  | 0,05 | 51,6 % | 53,1 % |
  | 0,10 | 53,2 % | 56,3 % |

  Den gamle formelen `0,5 + IC/(2 sqrt(2/pi))` var feil for kontinuerlig signal og overdrev ca. 2x (simulert: 0,5065 / 0,5157 / 0,5324 stemmer med arcsin). Merk: `research_code/prob_patterns.py` linje 8 bruker fortsatt den gamle formelen og må oppdateres til arcsin.
- Krevd rho for break-even-hit rate [PROOF-aritmetikk, men med ubetinget-mapping, se over, og c=1,4 %]: 64 % krever rho ≈ 0,43 og 73 % krever rho ≈ 0,67. Ved lavere kost (0,8 %) kreves for 5/5-handel p*=58 % og rho ≈ 0,25. Tallene overvurderer krevd IC for selektive strategier, så "langt over realistisk" er et ASSUMPTION-basert skjønn (realistisk IC 0,02-0,05 er ikke målt), ikke et bevis.
- Gaussisk mutual information: `-0,5 log2(1-IC^2)`, som gir 0,0003 / 0,0018 / 0,0072 bit per observasjon for IC 0,02 / 0,05 / 0,10.
- Utvalgsstørrelse for å oppdage hit rate p mot 0,5 (ensidig 5 %, styrke 80 %): p=0,52 krever ca. 3 860 handler, 0,55 krever ca. 616, 0,60 krever ca. 153 og 0,65 krever ca. 67.
- Bayesiansk hit rate-posterior fra 17 av 30 vinnere (Beta(1,1)): P(p>0,5)=0,76 og P(p>0,64)=0,19. Tretti handler forteller nesten ingenting.
- Shrinkage av IC med prior N(0, tau^2) (PROOF for normal-normal, var(IC_hat)=1/T iid): faktor `tau^2/(tau^2 + 1/T)`. For tau=0,05 er den 0,38 ved T=250 og 0,71 ved T=1000. For tau=0,02 er den 0,09 og 0,29. Hårkuttet er dermed 29-91 % (ikke "60-90 %") og avhenger helt av den antatte priorverdien tau (ASSUMPTION).
- Effektiv bredde: `N_eff = n/(1+(n-1)rho)` (PROOF, kun ekvikorrelert). Med rho=0,7 (ASSUMPTION; ikke målt) gir 10 coins 1,37 og 20 coins 1,40. Bredde for alpha bør måles på alpha-prognosenes korrelasjon, ikke avkastningenes, så N_eff er trolig pessimistisk. Panel-/tverrsnitts-pooling over coins kan øke effektiv bredde.

---

## 4. Trend, momentum og regimer

### 4.1 Formler

- Forventning per handel: `E = W*A - (1-W)*L`. I R-enheter: `E_R = W*P - (1-W)`, der P er snitt-gevinst delt på snitt-tap. Profit factor: `PF = W*P/(1-W)`. Break-even-treffprosent: `1/(1+P)`. Payoff 2 gir 33 % og payoff 3 gir 25 %.
- Eksempler: W=40 % og P=2,5 gir E=+0,40R og PF 1,67. W=35 % og P=3 gir +0,40R og PF 1,62. W=45 % og P=1,8 gir +0,26R og PF 1,47.
- Kelly for binær handel: `f* = W - (1-W)/P`. Bruk 25-50 % av dette.
- Variance ratio (Lo-MacKinlay): `VR(q) = 1 + 2 sum_{k=1}^{q-1}(1 - k/q) rho_k`. VR>1 betyr positiv autokorrelasjon (trend), VR<1 betyr mean reversion.
- Varians av VR under iid: `Var(VR(q)) ≈ 2(2q-1)(q-1)/(3qn)`.
- Hurst: `Var(sum av m avkastninger) ~ m^(2H)`. H=0,5 er random walk. Hurst er sterkt skjev på korte utvalg (EMPIRICAL, iid-simulering: snitt-H 0,27 ved n=90, 0,46 ved n=250, 0,49 ved n=1000), så "støy ±0,03-0,05" gjelder bare n >= 1000; ved n <= 250 overstiger skjevheten signalet. VR er mer pålitelig, men også skjev: snitt VR(10) under iid er 0,886 ved n=90, 0,962 ved n=250 (uten Lo-MacKinlay-bias-korreksjon).
- Ornstein-Uhlenbeck: `dX = -theta(X - mu)dt + sigma dW`. Diskret `dX_t = a + b X_{t-1} + e` med `halveringstid = ln2/theta = -ln2/ln(1+b)`. Simuleringen brukte diskret phi=0,95, altså kontinuerlig theta=0,0513 og halveringstid 13,51 dager. Estimert halveringstid var 13,45 (5 000 punkter). Kryptopriser feiler vanligvis ADF-testen (enhetsrot ikke forkastet).
- TSMOM (Moskowitz-Ooi-Pedersen 2012): `posisjon = sign(r_12m) * (0,40/sigma_t)`.
- EWMAC (Carver): forecast = (EMA_rask - EMA_treg) / prisvol, skalert til snitt |forecast| = 10 og begrenset til ±20. Par (rask, treg) = (2,8), (4,16), (8,32), (16,64), (32,128), (64,256). Skalarer: 10,6 / 7,5 / 5,3 / 3,75 / 2,65 / 1,87.
- Vol-skalert long/flat: `w_t = min(1, max(0, forecast/20) * vol_mål / sigma_t)`.
- Donchian: long hvis `close_t > max(high_{t-N..t-1})`, ut hvis `close_t < min(low_{t-M..t-1})`, med M<N.

### 4.2 Simuleringsresultater (modell-EMPIRICAL; 8 år daglig, 60 % vol, 100-dagers SMA, long/flat, 1 bars forsinkelse, 0,25 % per side, 60 stier, en enkelt delt rng uten fast frø per rad)

| Prosess | BH Sharpe | Trend Sharpe | maxDD BH / trend | Vinnerandel | PF (snitt av ratioer) |
|---|---|---|---|---|---|
| GBM (drift ca. 40 %) | 0,61 | 0,31 | -76 % / -71 % | 18 % | 1,79 |
| GBM, t(4) *(ikke reproduserbar fra repo, generator mangler)* | 0,70 | 0,41 | -75 % / -70 % | 19 % | 2,02 |
| AR(1) phi=+0,05 | 0,73 (rerun 0,61) | 0,51 | -76 % / -67 % | 19 % | 2,46 |
| AR(1) phi=+0,15 **(se under: raden trekkes tilbake som "trend slår BH")** | 0,65 | 0,71 | -81 % / -61 % | 23 % | 3,02 |
| AR(1) phi=-0,10 | 0,67 | 0,14 | -70 % / -76 % | 15 % | 1,43 |
| Regimebytte (konstruert for å favorisere trend) | 0,44 (rerun 0,24-0,37) | 0,64 | -88 % / -65 % | 18 % | 3,36 |
| Negativ drift + krasjhopp *(ikke reproduserbar fra repo, generator mangler)* | -0,01 | -0,16 | -89 % / -80 % | | 0,91 |
| Ren OU | 0,30 | -1,47 | **ca. -46 % (min -55 %)** / ca. -100 % | 6 % | 0,06 |

Tabellen er én 60-stiers trekning og er ikke frø-stabil (rerun seed 1 ga BH-Sharpe 0,61 for både AR(.05) og AR(.15)). Bruk **parvise forskjeller** (samme sti for BH og trend), som er den riktige størrelsen: GBM -0,30 til -0,33; AR(.05) -0,21 til -0,24; AR(.15) -0,02 til -0,065 (se 0,02-0,03); AR(-0,10) -0,47 til -0,51; regime +0,21 til +0,33; OU ca. -1,75 (200 stier, frø 1-3). Rettelse: BH maxDD i ren OU er ca. -46 %, ikke -100 % (stasjonær log-pris gjør -100 % umulig); bare trend-benet går mot ca. -100 %. OU-BH-Sharpe 0,30 er ren konveksitet (0,5*sigma_dag*sqrt(365)), ikke drift; det samme gjelder BH-Sharpe i regimeprosessen. Selv ved null gebyr er trend minus BH Sharpe -0,19 til -0,23 i GBM med positiv drift (kostnaden er å sitte utenfor et aktivum med positiv drift), og -0,31 til -0,35 ved 0,25 %. 0,25 % per side er om lag en tredjedel av Firi-nivået (0,70 % per side) og gjør tabellen optimistisk for Firi.


Trend med SMA(100) ga ca. 8-11 runder per år (OU: ca. 18,6; regime: 7,5-10) i denne simuleringen (EMPIRICAL). Et turnover-budsjett på 1-4 runder per år betyr derfor mye tregere signal (EWMAC 32/128, 64/256) eller hysterese, og er ikke testet i `trend_math.py`. Forventning per handel er positiv i GBM (middel ca. +2,8 %, men median -3,2 %; PF-snitt 1,79 mot median 1,67), men det betyr ikke at strategien slår buy-and-hold. Åpne handler ved slutt telles som lukkede.


Korrigert tolkning:

- **AR(1) phi=+0,15:** påstanden "trend slår BH" er trukket tilbake. Parvise forskjeller var -0,049 (se 0,019) og -0,038 (se 0,020) på to frø (200 stier), og egen rerun ga -0,02 til -0,065. Trend ligger omtrent likt eller litt under på Sharpe og kutter maxDD fra ca. -81 % til ca. -61 %. phi=+0,15 daglig autokorrelasjon er langt over det BTC daglig viser (typisk ca. 0 til +0,05, ASSUMPTION), så den eneste trend-vennlige AR-raden er et ekstremt parametervalg og kan ikke generaliseres.
- **Regimebytte:** drift er ±0,30 %/dag, omtrent ±110 %/år, med 120 dagers oppholdstid. Det er bygget for å favorisere trend. Resultatet er antakelsesdrevet, ikke bevis for ekte krypto.
- **"Krasjhopp"-verdenen** (ikke reproduserbar fra repo) har netto drift på ca. -22 %/år, 0,8x vol og 12 % hopp med sannsynlighet 1/60 per dag. Trend taper mot BH med ca. 0,07-0,10 Sharpe (parvis), men verdenen viser ikke bare gap-risiko.
- Tabellens PF og payoff er snitt av ratioer per sti (snitt-PF 1,79 mot median 1,67 i GBM; 3,16 mot 2,32 i regime), skjevt oppad; stier uten vinnere eller tap er ikke beskrevet. Vinnerandelen 15-25 % er et resultat av 100-dagers SMA, 60 % vol og positiv drift (mange whipsaws, få store vinnere), ikke en egenskap ved trendfølging generelt.
- Trend og mean reversion er ikke gjensidig utelukkende; de kan sameksistere på ulike horisonter. Boten må likevel velge en regimeantakelse (ASSUMPTION), og regimebytte er ikke estimerbart nøyaktig (se VR/Hurst-skjevhet over).
- Litteraturanslag for diversifiserte trendsystemer er 30-45 % vinnerandel (ikke verifisert). Enkeltaktiva med SMA(100) ga 15-25 % i *disse simuleringene*; ikke forvent det som universelt tall. Boten er mer et drawdown-overlegg: maxDD-kuttet var små i GBM (-76 til -71 %), og store bare i prosesser konstruert eller valgt for å favorisere trend (regime -88 til -65 %); dårligere i AR(-0,10) og OU. Det er modell-EMPIRICAL på antatte prosesser, ikke på BTC-data.

### 4.3 Litteratur (ikke verifisert på nett)

Moskowitz-Ooi-Pedersen (JFE 2012), Fung-Hsieh (RFS 2001, trendfølgere ligner lookback straddles), Liu-Tsyvinski (RFS 2021, momentum på 1-8 ukers horisont), Lo-MacKinlay (RFS 1988), Carver (Systematic/Leveraged Trading).

Krypto-trendfaktoren CTREND (JFQA) er ifølge arXiv 2611.01951 (Wang og Pang) svakere etter korreksjon. Abstraktnivå: ukentlig brutto avkastning 4,07 % -> 4,25 % og Sharpe 2,08 -> 1,48 etter første korreksjon, og momentum-fordelen blir negativ etter full korreksjon. Tallene "Sharpe 0,01, alpha -1,38 %, avkastning 0,05 %" er **ikke verifisert** og må leses i fulltekst før de siteres.

---

## 5. Monte Carlo: drawdown og stopp

Oppsett: sigma=60 %, 365 dagssteg per år, 3 år, 40 000 stier. Aritmetisk Sharpe gir logdrift = SR*sigma - sigma^2/2.

### 5.1 Drawdown over 3 år

| Sharpe | P(maxDD>30 %) normal | P(maxDD>30 %) t4 | Median maxDD | P(maxDD>50 %) aritm. | P(maxDD>50 %) logdrift |
|---|---|---|---|---|---|
| 0,0 | 1,000 | 1,000 | 75,5 % | 95,1 % | 89,9 % |
| 0,5 | 0,999 | 0,999 | 64,2 % | 84,0 % | 74,1 % |
| 1,0 | 0,997 | 0,994 | 55,0 % | 65,2 % | 51,6 % |

Dette gjelder iid og konstant 60 % vol (ASSUMPTION), daglige close (intradag-drawdown undervurderes), seed 1, N=40 000 (binomial SE ca. 0,0025), og er en modellverdi (modell-EMPIRICAL), ikke en prognose. Antakelsen om vedvarende Sharpe 1,0 er optimistisk. Anbefalt planleggingsintervall er Sharpe 0-0,5 (ASSUMPTION). Median maxDD for alltid-investert er ca. 50-75 % på tvers av Sharpe, konvensjon og haler (log-konvensjon 50-69 %, aritmetisk 55-76 %). P(maxDD>30 %) er 0,986-1,000 i modellen (ikke "over 99 %" uten forbehold: log-konvensjon, Sharpe 1, t4 gir 0,986).

Geometrisk CAGR for buy-and-hold ved 60 % vol: -16,5 % (SR 0), +12,7 % (SR 0,5) og +52,2 % (SR 1,0). Volatilitetsdrag er 0,5 sigma^2 = 18 prosentpoeng per år.

### 5.2 P(tap over 3 år) for buy-and-hold (korrigert)

Med `ln W_3 ~ N(3(SR*sigma - sigma^2/2), sigma^2 * 3)` (PROOF, bare GBM): **SR 0 gir 69,8 %, SR 0,5 gir 36,5 % og SR 1,0 gir 11,3 %.** Tallet "ca. 60 %" i delrapporten var feil. Det tilhører "stopp uten re-entry"-strategien.

### 5.3 Drawdown-stopp (t df=4, 3 år, 4 000 stier)

Kolonner: mean-CAGR / geometrisk CAGR / median terminalmultiplum / P(sluttverdi<1) / snitt antall stopp. Rentestopper "cool" betyr re-entry etter 90 dager.

| Sharpe | Stopp | cool | never (mean / geom) |
|---|---|---|---|
| 0,5 | 15 % | 12,7 / 4,6 / 1,10 / 43,9 % / 8,2 | 1,3 / 0,3 |
| 0,5 | 25 % | 21,2 / 7,0 / 1,16 / 42,8 % / 5,1 | 4,7 / 1,3 |
| 0,5 | 35 % | 34,1 / 9,4 / 1,25 / 40,3 % / 3,1 | 10,1 / 2,3 |
| 1,0 | 15 % | 28,9 / 17,3 / 1,54 / 26,5 % / 7,8 | 3,6 / 2,1 |
| 1,0 | 25 % | 55,3 / 32,1 / 2,16 / 18,9 % / 4,5 | 13,2 / 5,7 |
| 1,0 | 35 % | 68,9 / 39,7 / 2,61 / 16,7 % / 2,4 | 38,4 / 14,6 |

Buy-and-hold ved SR 1,0 gir geometrisk 52,2 % og median ca. 4,9x. Mean-CAGR-kolonnen er **støydominert** (N=4000, t4 har uendelig kurtosis; BH-kontroll ga mean-CAGR 36,9 % mot eksakt 35,0 %; kolonnen er til dels ikke-monoton) og bør ikke leses; kjør >= 20 000 stier med flere frø før den siteres. Geometrisk CAGR, median og P(tap) er mer stabile (SE for P(<1) ca. 0,8 prosentpoeng). Simuleringen antar stopp ved daglig close uten gap/slippage, null gebyr, null skatt og null rente på kontanter; "cool"-modus er et rent drawdown-utløst flatt vindu uten signal, og "antall stopp" er ikke runder/år (8,2 stopp på 3 år ved 15 %). "never"-modus er nær en optimal-stopping-artefakt og ikke sammenlignbar med "cool".

Korrigert tolkning: med positiv Sharpe og iid avkastning reduserer strammere stopp avkastning monotont. Med null eller negativ edge løfter stopp geometrisk og median-utfall (SR 0: geometrisk -5 % til -12 % mot -16,5 % uten stopp), men skaper ikke positiv forventning. Stopp er forsikring mot et regime uten edge, betalt med forventet avkastning når edge er reell. Stopp uten re-entry gjør aktivaet om til nær-nullavkastning.

### 5.4 Teori

- Treffsannsynlighet for BM med drift m og vol s over [0,T] (PROOF, kontinuerlig overvåkning): `P(max >= a) = 1 - Phi((a-mT)/(s sqrt T)) + exp(2ma/s^2) Phi((-a-mT)/(s sqrt T))`. Ved m=0 er dette `2(1 - Phi(a/(s sqrt T)))`. For daglig overvåkning er den en øvre grense (kontroll med 20k stier: MC 0,670 / 0,379 / 0,162 mot formel 0,677 / 0,391 / 0,170 for SR 0 / 0,5 / 1; gap 0,7-1,2 prosentpoeng). `p_hit` og `es_normal` er definert men ikke kalt i scriptet.
- Log-avstand for 30 % drawdown er `-ln(0,7) = 0,3567`. Ved sigma=60 % og 1 år er det bare 0,6 sigma av årlig støy.
- E[MDD] for m=0: `≈ 1,2533 s sqrt(T)`. Dette er **asymptotisk** og gjelder null logdrift. Aritmetisk SR 0 er et negativ-drift-tilfelle der E[MDD] vokser omtrent lineært, så formelen (som ville gitt ca. 53 % over 3 år) skal ikke brukes til å kontrollere 3-års-simuleringene (simulert snitt 74 %). For m>0 vokser E[MDD] omtrent logaritmisk i T.
- Gaussisk ES: `ES_a = -mu + sigma phi(z_a)/(1-a)`. Faktoren ved 97,5 % er 2,338. Student-t gir tyngre ES, og EVT/GPD eller Cornish-Fisher bør brukes for haler.
- Korrelasjonsbrudd (litteratur/stilisert fakta, ikke beregnet): alt-coin mot BTC stiger mot 0,8-0,95 i krasj. Bruk korrelasjon 1 i stress.

---

## 6. Hva matematikken forteller oss om prosjektet

### 6.1 Break-even per handel med Firi-gebyr

| Situasjon | Break-even (brutto bevegelse for å gå i null) |
|---|---|
| Firi, 0,70 % per side (maker og taker, kun gebyr; forutsetter fyll) | 1,415 % |
| Firi + 0,3 % spread (ASSUMPTION; observert spread var 3-8 %, se 2.1) | 1,722 % |
| Firi markedsordre (inntil 3 % per side, øvre grense) | opptil ca. 6,3 % |
| Kraken starter maker/maker, maker+taker, taker/taker | 0,805 % / 1,211 % / 1,619 % |
| Kraken $10k/30d maker/maker, taker/taker | 0,441 % / 0,764 % |

- Etter 22 % skatt (per inntektsår på netto resultat, se 2.4): skatten rammer bare netto gevinst, så fortegnet for break-even er uendret i et gevinstår. For å tjene netto x trengs brutto ca. `x/0,78` pluss kostnader. I et tapsår er skatteverdien av tapet avhengig av annen inntekt (ASSUMPTION).
- Inngangsregel (ASSUMPTION/heuristikk): forventet brutto bevegelse skal være minst 3x break-even, altså ca. 4-5 % på Firi ved kun-gebyr-break-even. Med observert Firi-spread på 3-8 % blir den effektive taker-break-even mye høyere (2.1); regelen forutsetter fyll som maker.
- Krevd treffprosent med 1,4 % rundkost (PROOF-aritmetikk, fast +W/-L, forutsetter fyll): `p* = (L + c)/(W + L)`. Nivået 1,4 % er Firi-gebyr alene; ved c=0,8 % blir kravet lavere (5/5: 58 %).

  | W / L | Krevd treffprosent |
  |---|---|
  | 3 % / 3 % | 73,3 % |
  | 5 % / 5 % | 64,0 % |
  | 10 % / 10 % | 57,0 % |
  | 10 % / 5 % | 42,7 % |
  | 20 % / 10 % | 38,0 % |
  | 5 % / 2,5 % | 52,0 % |

- Net Sharpe for W=L=5 % etter 1,4 % kost (illustrativ per-handel-iid-barrieremodell, ikke en prognose: handler iid, sqrt(n)-skalering, 100 % kapital per handel, kost trukket fra snittet): treff 50 % gir -0,69 (6 handler/år) til -1,98 (50/år). 60 % er fortsatt negativ (-0,2 til -0,58). 65 % gir ca. +0,05 til +0,15. 70 % gir +0,32 (6) til +0,93 (50). Netto EV per handel er -1,4 % (50 %), -0,4 % (60 %), +0,1 % (65 %) og +0,6 % (70 %).
- Maks runder per år: se tabell 2.3. Budsjettet skalerer med G/c: for G=10-20 % og c=1,4-1,7 % gir tommelfingerregelen `0,25*G/c` ca. 1,5-3,6 runder per år (ASSUMPTION; G er ukjent og ikke målt). "1-4 runder per år" er ikke et resultat, og må utledes på nytt med målt kost og et edge-estimat. Dette er en tommelfingerregel, ikke en teorem: lavere omløp er ikke bedre i seg selv.
- Break-even IC for long-only på BTC (formelen `c/(sigma_dag * sqrt(h) * sqrt(2/pi))` er PROOF; inndata er ASSUMPTION: daglig sigma 3 % ≈ 57 % årlig (avviker fra 60-70 % andre steder), c=1,4 %, gaussisk signal, IC uavhengig av horisont, iid sqrt(h)-skalering, en full rundtur hver h dag): 1 dag 0,585, 7 dager 0,221, 30 dager 0,107, 90 dager 0,062. Sigma 2,75 % / 4 % flytter 1-dagers-verdien til 0,638 / 0,439. Lange hold (30-90+ dager) er derfor den eneste horisonten der kravet ikke er svært høyt, under disse antakelsene.
- Forventet brutto meravkastning betinget på positivt signal er `IC*sigma_h*0,798` (samme antakelser) og ligger under kost: 7 dagers hold gir 0,13 / 0,32 / 0,63 % for IC 0,02 / 0,05 / 0,10, og 30 dager gir 0,26 / 0,66 / 1,31 %. Kost er 1,4 % (kun gebyr). Tallene gjelder ferdighet utover drift og beta.

### 6.2 Nødvendig datalengde for signifikans

- Maks horisont er ca. 12 år BTC og 9-10 år ETH, ikke-stasjonære (ASSUMPTION, ikke kontrollert mot datasett).
- Sharpe 0,5 kan ikke bekreftes med rimelig styrke på BTC/ETH alene. Under iid, kjent konstant sigma og sann SR=0,5: ca. 11 år gir 50 % styrke (ensidig 5 %), ca. 16 år ved t=2, ca. 15 år tosidig 5 %, og ca. 25 år gir 80 % styrke (se 3.2 for konvensjoner). Sharpe 1,0 trenger ca. 2,7 år (50 % styrke) mot null, og ca. 11 år mot en hurdel på 0,5 (50 % styrke; ca. 6,2 år mot null med 80 % styrke).
- Mot BH som hurdel (BTC-Sharpe ca. 0,8-1,0 historisk, selektert) blir kravet strengere, selv om en parvis test kan avvike.

- Med 10 000 / 1 600 / 400 observasjoner for IC 0,02 / 0,05 / 0,10 er IC på 0,02-0,05 vanskelig å verifisere for ett aktivum med daglig test (iid, t=2). Pooling over flere coins (panel/tverrsnitt) kan øke effektiv bredde, delvis motvirket av høy korrelasjon.
- Med sigma=70 %: se(mu_hat) er 0,49 (2 år), 0,35 (4), 0,25 (8) og 0,17 (16) (PROOF). Edge-krav for t=2: 196 år (mu 10 %), 49 år (20 %) og 12 år (40 %). Volatiliteten kansellerer i en Sharpe-test og betyr bare noe for deteksjon av gjennomsnittlig avkastning.
- Illustrasjon (ikke et faktum om boten): med 100 effektivt uavhengige varianter, kryss-forsøk-std 0,5 og 3 års data er Sharpe 1,0 ikke bevis for edge (DSR 0,33; med std skalert 1/sqrt(3) er SR0 høyere og DSR enda lavere). Tallet avhenger av antatt N og std (ASSUMPTION).
- Konsekvens: velg få, økonomisk begrunnede parametre. Logg alle forsøk. Bruk 5-10 forhåndsregistrerte konfigurasjoner og rund-tall-parametre.

### 6.3 Posisjonsstørrelse

- Med sigma 70 % og Sharpe 0,3 (modell-ASSUMPTION; egentlig 0,286) er f* ≈ 0,41. Kvart til halvt Kelly gir f ≈ 0,10-0,20 av egenkapital (volatilitetsekvivalent). P(noen gang -50 % fra start) er 0,8-12,5 % som **uendelig-horisont-øvre grense** (eksakt 5 år: 0,0001 % ved c=0,25 og 0,97 % ved c=0,5, PROOF under GBM/kjent mu), og median 5-års maxDD 14-26 % (modell-EMPIRICAL, iid t4, daglige close; virkelige data har klynging og gap, så drawdowns er trolig dypere).
- Bruk shrunket Sharpe: `f = c * S_shrunk / sigma_prognose`, med c ≤ 0,25-0,5. Prior Sharpe 0,2-0,3, shrinkage mot null og et drawdown-budsjett.
- Med edge-estimering fra 2-4 år (modell, se 1.4): kvart og halvt Kelly er omtrent like ved mu=0,20 og T=4 (1,78 mot 1,83 %); kvart er tryggere når mu er mindre eller T=2. Rangeringen avhenger av ukjent sann mu og er ikke regimeuavhengig.
- Cap på 1,0 (spot, ingen leverage). Fullt investert er likevel over-Kelly ved høy vol.
- Rebalanseringsbånd: bare juster hvis `|f_mål - f_nå| > ca. 25 % av f_mål` eller 5 % av egenkapital.
- Sigma-gulv og sakte vol-estimat (maks av 30d og 90d EWMA).
- Drawdown-bryter (forslag): halver risiko ved -15 % fra topp og gå flat ved -25 %, og skaler c ned når realisert drawdown overstiger simulert p90.

### 6.4 Drawdown-sannsynligheter

- 30 % drawdown på 3 år er nær sikkert for alltid-investert i en iid-modell med 60 % vol (0,986-1,000 for Sharpe 0-1, modell-EMPIRICAL, ASSUMPTION om konstant vol). Median maxDD ca. 50-75 % i modellen; ikke en prognose. Påstanden at 30 % drawdown er "normaltilfellet" for BTC/ETH i virkeligheten må støttes med historiske drawdown-data (se crypto-kunnskapsbasen 2.3), ikke med denne modellen.
- P(maxDD>50 %) over 3 år er 95 % / 84 % / 65 % for Sharpe 0 / 0,5 / 1,0 (aritmetisk) og 90 / 74 / 52 % (logdrift).
- Fra posisjonsstørrelse: over 5 år er P(maxDD>50 %) = 0 / 2 / 17 / 42 % ved c = 0,25 / 0,5 / 0,75 / 1.
- P(tap over 3 år) for BH: 70 / 36,5 / 11 % ved Sharpe 0 / 0,5 / 1,0.
- Sharpe-estimat med 5 års data og punkt-Sharpe 0,78 har 95 % KI på ca. [-0,1, 1,6] (null-SE) eller ca. [-0,2, 1,8] med Lo-SE; autokorrelasjon og ikke-stasjonaritet gjør det bredere.
- Gap-risiko: bruk dagstap på 30-40 % som krasj-antakelse (2020-03, Luna, FTX). Stopp på spot kan gli, særlig på Firi.

### 6.5 Hva IC og treffprosent må være

- Realistisk krypto-IC for ett kostnadsbevisst, out-of-sample-signal: 0,02-0,05, sjelden opptil 0,10 før kost. Dette er et skjønnsmessig anslag, ikke målt.
- Hit rate ved disse IC-ene er 50,6-53,2 % (korrigert formel).
- Symmetriske småhandler (3 % eller 5 %) krever 64-73 % treff og rho 0,43-0,67 ved c=1,4 % (PROOF-aritmetikk, med ubetinget treff-mapping, se 3.3). Dermed er høyfrekvent mønstergjenkjenning (candlesticks, korte ML-horisonter) **ikke lønnsom etter kost under disse antakelsene** (Firi-gebyr 1,4 % rundtur, IC 0,02-0,10, symmetriske 3-5 %-handler; ASSUMPTION), og kan ikke testes på tilgjengelige data. Dette er ikke bevist umulig: lønnsomhet etter kost må testes. Selektive strategier får høyere treffrate enn arcsin-mappingen, lavere avgifter (Kraken maker 0,805 % rundtur) reduserer kravet (5/5: ca. 58 %), og asymmetriske utfall krever bare 38-43 %.
- Asymmetriske trend-handler krever bare ca. 38-43 % treff (W 10 % / L 5 % gir 42,7 %, W 20 % / L 10 % gir 38 %).
- Fundamental lov: `Sharpe = IC*sqrt(BR)`, før kost og TC.

  | IC | 4 | 12 | 52 | 250 | 1000 bets/år |
  |---|---|---|---|---|---|
  | 0,02 | 0,04 | 0,07 | 0,14 | 0,32 | 0,63 |
  | 0,05 | 0,10 | 0,17 | 0,36 | 0,79 | 1,58 |
  | 0,10 | 0,20 | 0,35 | 0,72 | 1,58 | 3,16 |

  Eksempel: 12 uavhengige bets per år med IC 0,05 gir brutto IR ≈ 0,17, og med TC 0,5 ca. 0,09. Under den fundamentale loven (en tilnærming: uavhengige bets, konstant IC, TC=1; ASSUMPTION IC 0,02-0,10) gir prediksjonsferdighet alene lav Sharpe ved lav omsetning. Avkastning må da komme fra beta (BTC/ETH-drift) og drawdown-unnvikelse.

### 6.6 Skatteeffekt

- 22 % på netto realisert resultat per inntektsår (2.4). Utsettelse er verdifull: ved 30 % brutto gir BH med skatt til slutt 27,07 % netto CAGR mot 23,4 % ved årlig realisering. Ved 15 % brutto er det 12,94 % mot 11,7 % (PROOF, deterministisk modell).
- Hver handel utløser både gebyr og tap av utsettelse. Frekvent handel kombinerer begge. Frekvent systematisk handel kan dessuten klassifiseres som virksomhet (2.4).
- Krypto-til-krypto er skattbart (realisasjon), så hold deg til BTC/ETH <-> NOK/stablecoin. Skattemodellen skal følge 2.4: skatt per inntektsår på netto resultat inkl. realiserte tap, utsettelse, og latent skatt ved slutt. Rapporter netto-CAGR etter betalt skatt og etter betalt + latent skatt, for både strategi og buy-and-hold.
- "Boten trenger ca. +10 % til +30 % alpha for å slå BH etter skatt" er trukket tilbake som alpha-krav: tallene inkluderer ca. 15 poeng eksponeringshandikap (60 % eksponering, vilkårlig potensskalering). Isolert gebyr + skatt (e=1,0, c=1,4 %, g=30 %) er ca. +7 til +17 % for 2-8 runder per år (modell-EMPIRICAL, deterministisk). Realistisk verdi er trolig drawdown-kutt, for eksempel fra ca. -75 % til ca. -35 % (ASSUMPTION; store kutt sees i simuleringer bare for trend-vennlige prosesser).
- Skatteetaten krever ikke FIFO/FIFU; spesifikk identifikasjon er tillatt hvis den kan dokumenteres. Tax-loss harvesting (salg og gjenkjøp) er ikke verifisert mot omgåelsesregelen (sktl. 13-3); bygg ingen botlogikk på den.

---

## 7. Samlet beslutningsliste

1. **Ikke bruk full Kelly.** Maks 0,25-0,5 av shrunket Kelly (ASSUMPTION/designvalg; rangeringen halv vs kvart avhenger av ukjent mu og T, se 1.4). Ved usikker edge og 2-4 års data er 0,25 et forsiktig valg. Verdi økes bare etter akkumulert out-of-sample-bevis.
2. **Ingen leverage.** Spot-cap 1,0. Fullt investert er allerede over-Kelly i høyvol-regimer.
3. **Prior og shrinkage:** bruk Sharpe-prior 0,2-0,3, krymp mot null, og bruk nedre grense på blokk-bootstrap-KI for sizing.
4. **Turnover-budsjett (tommelfingerregel, ASSUMPTION):** `N_max = 0,25 * G/c` gir ca. 1-4 runder per år bare hvis en brutto edge G på 10-20 % finnes og c=1,4-1,7 %. Utled på nytt med målt kost og edge-estimat. Treg signal (EMA 32/128 eller 64/256) med hysterese (for eksempel ±5 % rundt MA) og kombinasjon av trege og raske signaler.
5. **Inngangsgate:** forventet brutto bevegelse minst 3x break-even (ca. 4-5 % Firi). Standard er å ikke handle.
6. **Foretrekk limit-ordre** (post-only på Kraken; Firi har bare limit). Ikke anta at de fylles: mål fyllrate, ikke-fyll-kost og adverse selection. Aldri Firi instant eller direkte kjøp (3,9 % + 0,7 % + 1-3 % påslag). Logg faktisk slippage og regn om c fra live-fyll, med komponentene fra 2.1 hver for seg.
7. **Børsvalg:** Kraken starter er 0,40/0,80 % (0,22/0,38 % ved $10k/30d), men krever trolig EUR-finansiering (NOK ikke i valutalisten; FX-kost ikke målt) og spread er ikke målt. Kraken er billigere enn Firi bare hvis maker-fyll er pålitelig; Firi har observert spread på 3-8 %. Bekreft kontonivå, Norge-tilgjengelighet og regulering.
8. **Boten er trolig et risikooverlegg** (trend/regime-filter 100-200 dager), ikke en prediksjonsmotor (ASSUMPTION støttet av simuleringer). Vurder på drawdown, Calmar og Sharpe mot BH etter skatt, ikke på treffprosent. I simuleringene ga enkeltaktiva-trend 15-25 % vinnerandel (avhenger av SMA-lengde og vol); ikke "fiks" det med stramme stopp.
9. **Høyfrekvent mønstergjenkjenning er ikke støttet under de antatte kostnadene og IC-nivået** (Firi 1,4 % rundtur, IC 0,02-0,10; ASSUMPTION), og kan ikke testes på tilgjengelige data. Ikke bevist umulig; lønnsomhet etter kost må testes før noe slikt bygges.
10. **Drawdown-regler (forslag, ASSUMPTION):** bryter halv risiko ved -15 % og flat ved -25 % fra topp, med re-entry-regel (nedkjøling eller gjenvunnet trend). Aldri "stopp uten re-entry". Brede stopp (30-35 %) som katastrofevern, ikke tette 15 %-stopp (8 trigges på 3 år i modellen).
11. **Vol-targeting:** bruk som eksponeringsbegrensning, ikke som lovet Sharpe-løft. Nullresultatet i simuleringen er modellspesifikt og ikke reprodusert, og skal ikke siteres som evidens mot vol-targeting.
12. **Regimegate (variance ratio):** ikke bruk rullerende VR på 90-250 dager. SE er 0,36 ved n=90, 0,21 ved n=250 og 0,11 ved n=1000, større enn avvikene. Bruk vinduer på 500 dager eller mer, eller dropp og stol på trege signaler pluss vol-skalering. Ingen mean reversion på kryptospot long-only (OU-trend-tapet var katastrofalt).
13. **Validering:** logg alle forsøk. Krev DSR over 0,95 med effektivt N, CPCV/purged walk-forward med embargo, og PBO over mange frø som tilleggsindikator. Minimer parametre (5-10 forhåndsregistrerte). Test mot BH som hurdel.
14. **Skatt (Skatteetaten, primærkilde):** modeller 22 % på netto NOK-resultat per inntektsår inkl. realiserte tap, utsettelse og latent skatt ved slutt (2.4). Unngå krypto-til-krypto. Før per-lot-kostnadsbasis og dokumenter lot-valget: FIFO/FIFU er **ikke** påkrevd, men valget må kunne dokumenteres. Omgåelsesregel og tapsframføring er ikke verifisert; vurder virksomhetsrisiko ved høy frekvens.
15. **Brukerforventning:** 30 % drawdown må forventes for alltid-investert BTC/ETH (historiske drawdown-episoder i crypto-kunnskapsbasen 2.3; i iid-modellen er det nær sikkert). Forventet geometrisk vekst i referansescenarioet er lav (g* ≈ 4 %/år ved mu 20 % og 70 % vol før gebyr og skatt; ASSUMPTION). Ikke lov avkastning.
16. **Ting som må verifiseres før bruk i dokumentasjon:** alle litteraturhenvisninger, Firi maker/taker-fyll på ekte ordre, Kraken-spread og FX-kost (NOK-EUR), skattefakta som er markert uverifisert i 2.4 (tapsframføring, omgåelse, kurskilde), CTREND-replikasjonens eksakte tall, og Baker-McHale-tilnærmingen.

---

## 8. Python-kode-oversikt

Rekkefølgen under er funksjon, formål og delrapport. Kodeutdragene er forenklede versjoner og er **ikke identiske** med skriptene i `research_code/` (tidligere påstand trukket tilbake: tabellene i 1.3 avvek med opptil ca. 1 prosentpoeng fra scriptutdata, og er nå refreshet). Kjør fullversjon (numpy, scipy, pandas) før tall siteres, med eksplisitt rng per kall og MC-standardfeil.

### 8.1 Kelly og risiko (`k.py`)

```python
import numpy as np
rng = np.random.default_rng(1)
sig = 0.70; days = 365
def g(f, mu, s): return f*mu - 0.5*f*f*s*s
for c in [0.25, 0.5, 0.75, 1, 1.5, 2]:
    print(c, c*(2-c), 0.5**(2/c-1), 0.3**(2/c-1))   # vekst, P(-50 %), P(-70 %) fra start
def sim(mu, f, T=5, n=10000, df=4):
    N = int(T*days); dt = 1/days
    z = rng.standard_t(df, size=(n, N))/np.sqrt(df/(df-2))
    r = mu*dt + sig*np.sqrt(dt)*z
    w = np.log1p(np.clip(f*r, -0.999, None)); cum = np.cumsum(w, axis=1)
    dd = 1 - np.exp(cum - np.maximum.accumulate(cum, axis=1))
    return cum[:, -1], dd.max(axis=1)
fs = 0.2/sig**2
for c in [0.25, 0.5, 0.75, 1, 1.5, 2]:
    lw, md = sim(0.2, c*fs); cagr = np.exp(lw/5) - 1
    print(c, np.median(cagr), np.percentile(cagr, 5), np.mean(lw < 0),
          np.median(md), np.percentile(md, 95), np.mean(md > .5))
def est(mu, Test, c, n=200000):                    # edge-estimeringsfeil
    mh = mu + sig/np.sqrt(Test)*rng.standard_normal(n)
    f = np.clip(c*mh/sig**2, 0, 1)
    return np.mean(g(f, mu, sig))
for mu in [0, 0.1, 0.2, 0.4]:
    for Test in [2, 4, 8, 16]:
        print(mu, Test, [round(est(mu, Test, c)*100, 1) for c in (1, 0.5, 0.25)])
def c_for(D, p): return 2/(1 + np.log(p)/np.log(1-D))   # c for P(fall til 1-D fra start)=p
print(c_for(0.4, 0.05))                                  # ca. 0,29
```

### 8.2 Gebyr, break-even og skatt (`fees`)

```python
import numpy as np, pandas as pd
from scipy.optimize import brentq
def breakeven(f, spread=0.0):
    f = f + spread/2
    return 1/(1-f)**2 - 1
def sim(g_bh, years, e, alpha, N, c, t, tax=True):
    G = (1+g_bh)**e*(1+alpha)               # årlig brutto vekst
    k = N if N > 0 else 1
    per = G**(1/k); W, basis = 1.0, 1.0
    for _ in range(int(round(k*years))):
        W *= per
        W *= (1-c/2)*(1-c/2)               # kjøp + salg
        gain = W - basis
        if tax and gain > 0: W -= t*gain
        basis = W
    return W**(1/years) - 1
def bh(g, years, t, tax):
    W = (1+g)**years
    if tax: W -= t*(W-1)
    return W**(1/years) - 1
for name, f in [("Firi", .007), ("Firi+0,3% spread", .007+.0015),
                ("Kraken 0,40/side (maker)", .004), ("Kraken 0,80/side (taker)", .008),
                ("Kraken 0,25/side (ubekreftet)", .0025)]:
    print(name, breakeven(f))   # NB: 0,80 % per side = Kraken taker; scriptfilen research_code/fees_breakeven.py har fortsatt gammel etikett (0,40 % kalt taker)
# Tabeller: sim(g, 10, 0.6, alpha, N, c, 0.22) for N i [1,2,4,8,12,26]
# Krevd alpha: brentq(lambda a: sim(g,10,0.6,a,N,c,0.22)-bh(g,10,.22,True), -0.5, 3)
```

Merk: modellen skatter hver syklus (effekt <= 1 poeng på krevd alpha vs skatt én gang per år i denne deterministiske modellen), har ingen tap-år, trekker kost på hele formuen, og N=0 mappes stille til 1. Se 2.4 for skattemodellen som skal brukes i stedet.

### 8.3 Statistisk validering

```python
import numpy as np, itertools
from scipy.stats import norm
g = 0.5772156649
def psr(sr, sr0, T, sk, ku):
    return norm.cdf((sr-sr0)*np.sqrt(T-1)/np.sqrt(1 - sk*sr + (ku-1)/4*sr**2))
def mintrl(sr, sr0, sk, ku, a=0.05):
    return 1 + (1 - sk*sr + (ku-1)/4*sr**2)*(norm.ppf(1-a)/(sr-sr0))**2
def emax(N, v):
    return np.sqrt(v)*((1-g)*norm.ppf(1-1/N) + g*norm.ppf(1-1/(N*np.e)))
P = 365   # per-periode SR = årlig/sqrt(P); MinTRL i observasjoner, del på P for år
def holm(p, a=.05):
    p = np.array(p); o = np.argsort(p); m = len(p); rej = np.zeros(m, bool)
    for i, j in enumerate(o):
        if p[j] <= a/(m-i): rej[j] = True
        else: break
    return rej
def cscv(M, S=16):                                    # PBO
    T, N = M.shape; T = T//S*S; M = M[:T]; blocks = np.split(M, S); cnt = tot = 0
    sr = lambda X: X.mean(0)/X.std(0)
    for c in itertools.combinations(range(S), S//2):
        tr = np.vstack([blocks[i] for i in c]); te = np.vstack([blocks[i] for i in range(S) if i not in c])
        n = np.argmax(sr(tr)); r = (sr(te).argsort().argsort()[n]+1)/(N+1)
        cnt += np.log(r/(1-r)) <= 0; tot += 1
    return cnt/tot
def cbb(x, L, B=2000, rng=np.random.default_rng(1)):  # circular block bootstrap, fast L
    n = len(x); k = int(np.ceil(n/L)); out = []
    for _ in range(B):
        st = rng.integers(0, n, k); idx = ((st[:, None]+np.arange(L)) % n).ravel()[:n]
        y = x[idx]; out.append(y.mean()/y.std()*np.sqrt(365))
    return np.percentile(out, [2.5, 97.5])
```

Merk: DSR-tabellen bør bruke kryss-forsøk-std som funksjon av datalengde (ca. 1/sqrt(år)) i stedet for fast 0,5. Kjør cscv over mange frø.

### 8.4 Trend og regimer (`q.py`, fullversjon i scratchpad)

Full fil: `/tmp/claude-0/-home-user-SBL/511211e8-075d-54c5-bbf1-3788c48e7f31/scratchpad/q.py` (numpy, ca. 2 sekunder). Nøkkelfunksjoner:

```python
import numpy as np
rng = np.random.default_rng(1)
T = 365*8; sig = 0.60/np.sqrt(365); mu = 0.40/365
def gbm(): return mu - 0.5*sig**2 + sig*rng.standard_normal(T)
def ar1(phi): ...                 # AR(1) med drift; phi = +0,05, +0,15, -0,10
def regime(trend=0.0030): ...     # persistent ±0,30 %/dag, oppholdstid 120 d
def ou(theta=0.05): ...           # NB: diskret phi=0,95 => theta=0,0513
def sma_sig(r, n):                # long/flat, signal forsinket 1 bar
    p = np.exp(np.cumsum(r)); ma = np.convolve(p, np.ones(n)/n, 'full')[:T]; ma[:n] = np.nan
    s = (p > ma).astype(float); s[:n] = 0
    return np.r_[0, s[:-1]]
def stats(r, pos, fee=0.0025):    # Sharpe, maxDD, CAGR
    c = np.abs(np.diff(np.r_[0, pos]))*fee
    sr = pos*(np.exp(r)-1) - c
    eq = np.cumprod(1+sr); dd = (eq/np.maximum.accumulate(eq)-1).min()
    return sr.mean()/sr.std()*np.sqrt(365), dd, eq[-1]**(365/T)-1
def hurst(r): ...                 # aggregert varians-helning/2
def vr(r, q=10): ...              # variance ratio
# OU halveringstid: b = np.polyfit(x[:-1], np.diff(x), 1)[0]; hl = np.log(2)/-np.log(1+b)
```

Merk: "krasjhopp"-generatoren er et negativ-drift-regime (ca. -22 %/år). For å teste trendens verdi, kjør parvise stier (samme sti for BH og trend) med minst 200 stier og flere frø.

### 8.5 Monte Carlo: drawdown og stopp

```python
import numpy as np
from scipy.stats import norm
rng = np.random.default_rng(1)
vol = 0.6; T = 3; n = 365*T; dt = 1/365; N = 40000
def paths(sr, df=None, conv='arith'):
    mu = sr*vol; ml = mu - vol**2/2 if conv == 'arith' else mu
    z = rng.standard_normal((N, n)) if df is None else rng.standard_t(df, (N, n))/np.sqrt(df/(df-2))
    return np.cumsum(ml*dt + vol*np.sqrt(dt)*z, axis=1)
def mdd(x):
    x = np.concatenate([np.zeros((x.shape[0], 1)), x], 1)
    return 1 - np.exp((x - np.maximum.accumulate(x, 1)).min(1))
def stop(sr, dd, mode, df=4, cool=90, yrs=3, N=4000):   # bruk >=20000 stier for mean-CAGR
    mu = sr*vol - vol**2/2; n = 365*yrs
    z = rng.standard_t(df, (N, n))/np.sqrt(df/(df-2)); r = mu*dt + vol*np.sqrt(dt)*z
    out = []; trades = []
    for i in range(N):
        eq = 1; pk = 1; inn = True; c = 0; k = 0
        for t in range(n):
            if inn:
                eq *= np.exp(r[i, t]); pk = max(pk, eq)
                if eq < pk*(1-dd): inn = False; c = cool; k += 1
            else:
                c -= 1
                if c <= 0 and mode == 'cool': inn = True; pk = eq
        out.append(eq); trades.append(k)
    o = np.array(out)
    return o.mean()**(1/yrs)-1, np.exp(np.log(o).mean()/yrs)-1, np.median(o), (o < 1).mean(), np.mean(trades)
def p_hit(a, m, s, T):                                   # P(max av BM >= a)
    st = s*np.sqrt(T)
    return 1 - norm.cdf((a-m*T)/st) + np.exp(2*m*a/s**2)*norm.cdf((-a-m*T)/st)
def es_normal(mu, sig, a=.975): return -mu + sig*norm.pdf(norm.ppf(a))/(1-a)
def p_loss(sr, vol=0.6, T=3):                            # P(tap over T år), BH
    return norm.cdf(-(T*(sr*vol - vol**2/2))/(vol*np.sqrt(T)))   # 0,698 / 0,365 / 0,113
```

### 8.6 IC, break-even-hit rate og shrinkage

```python
import numpy as np
from scipy import stats
c = 0.014
for ic in (0.02, 0.05, 0.10):
    print(ic, [(n, round(ic*np.sqrt(n), 2)) for n in (4, 12, 52, 250, 1000)])   # fundamental lov
    print(ic, 'hit', round(0.5 + np.arcsin(ic)/np.pi, 4))                       # KORRIGERT mapping
for W, L in [(0.03,0.03), (0.05,0.05), (0.10,0.05), (0.10,0.10), (0.2,0.1)]:
    print(W, L, 'p*=', round((L+c)/(W+L), 3))
def sharpe(p, W, L, n):
    mu = p*W - (1-p)*L - c
    var = p*W**2 + (1-p)*L**2 - (p*W - (1-p)*L)**2
    return mu/np.sqrt(var)*np.sqrt(n)
for h in (1, 7, 30, 90): print(h, round(c/(0.03*np.sqrt(h)*0.798), 3))   # break-even IC
for ic in (0.02, 0.05, 0.10): print('T for t=2', ic, int((2/ic)**2))
for S in (0.3, 0.5, 1, 1.5): print('år for t=2', S, round((2/S)**2, 1))
a, b = 18, 14; print(1-stats.beta.cdf(.5, a, b), 1-stats.beta.cdf(.64, a, b))   # 0,76 / 0,19
for T in (250, 1000):
    for tau in (0.02, 0.05): print(T, tau, round(tau**2/(tau**2 + 1/T), 2))
for q in (1e-4, 1e-3, 1e-2):                                                      # Kalman steady-state gain
    P = 0.5*(q + np.sqrt(q*q + 4*q)); print(q, round(P/(P+1), 3))
for n, rho in [(10, .7), (20, .7)]: print(n, round(n/(1+(n-1)*rho), 2))           # effektiv bredde
```

Merk: IC-til-hit-rate bruker her arcsin-mappingen (korrigert). Den opprinnelige koden hadde `0.5 + ic/(2*np.sqrt(2/np.pi))`, som er feil for kontinuerlig signal.

### 8.7 Kjente begrensninger i all kode

- Alle simuleringer antar konstant sann mu og sigma, iid (eller t4) avkastning, ingen gebyr (unntatt der oppgitt), ingen skatt (unntatt 8.2), og daglig overvåkning (intradag-drawdown undervurderes). Fete haler er symmetrisk t4 uten skjevhet eller vol-klynging.
- Mange scripts bruker en global rng (resultater avhenger av kallerekkefølge), rapporterer ikke MC-standardfeil, og prøver ikke shrinkage.
- Vol-klynging, autokorrelasjon og regimeskift er stort sett ikke simulert, men er det som avgjør om stopp og trendfilter virker.
- Ingen NOK/USD-effekt, innskudds- og uttaksgebyrer, nettverksavgifter eller staking-skatt.
- Ingen av de nevnte kodene er kjørt mot ekte BTC/ETH-data i denne omgangen; alle "EMPIRICAL"-merkede tall i denne filen er modell-EMPIRICAL (simulering) med mindre kilden eksplisitt er markedsdata.
- `prob_patterns.py` linje 8 (gammel IC-til-hit-formel) og `fees_breakeven.py` (feil Kraken-etikett) er utdaterte i forhold til dokumentet.