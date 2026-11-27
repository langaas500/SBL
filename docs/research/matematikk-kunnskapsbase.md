# Matematikk-kunnskapsbase for krypto-boten (spot, long/flat, Firi/Kraken, norsk skatt)

Dato: 2026-11-27. Alt under bygger på de fem delrapportene og skeptikernes korreksjoner. Der skeptikerne har rettet noe, står den rettede versjonen. Litteraturhenvisninger er hentet fra hukommelsen og er ikke verifisert på nett. Det gjelder også gebyr- og skattefakta, som kommer fra sekundærkilder. Alle simuleringer er modellresultater, ikke markedsdata.

---

## 0. Kort sammendrag

1. Boten har liten dokumenterbar edge. Ved 70 % vol er en edge med Sharpe under ca. 0,6 statistisk uidentifiserbar på 10-12 års kryptodata.
2. Gebyrer dominerer. Break-even per runde er 1,4-1,7 % på Firi. Maks ca. 2-4 runder per år er fornuftig.
3. Aldri full Kelly. Bruk 1/4 til 1/2 av en skrinn (shrunket) Kelly. Med 2-4 års data gir full Kelly ca. 0 i vekst selv med reell edge.
4. 30 % drawdown er normaltilfellet for en alltid-investert BTC/ETH-posisjon, ikke et halerisiko.
5. Botens realistiske verdi er drawdown-kontroll, ikke høyere CAGR enn buy-and-hold. Standardvalget er "ikke handle".
6. Skatt: 22 % på realisert gevinst. Hver realisering mister utsettelsesverdien (deferral).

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

Formelen `P(noen gang W_t/W_0 <= x) = x^(2/c - 1)` gjelder fall til andel x av **startkapitalen**. Den gjelder ikke drawdown fra løpende toppunkt. Over uendelig horisont inntreffer en peak-drawdown av enhver størrelse med sannsynlighet 1, så peak-drawdown er horisontavhengig. "Full Kelly har 50 % sjanse for å falle til halv startkapital" er riktig. "50 % sjanse for 50 % drawdown fra topp" er ikke riktig.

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

### 1.3 Simulert peak-drawdown over 5 år

Oppsett: sigma=70 %, mu=20 % (aritmetisk), Student-t med df=4, daglig rebalansering, 10 000 stier, f*=0,408 og g*=4,08 %/år.

| c | f | Median CAGR | p5 CAGR | P(tap over 5 år) | Median maxDD | p95 maxDD | P(maxDD>50 %) |
|---|---|---|---|---|---|---|---|
| 0,25 | 0,10 | 1,8 % | -3,4 % | 29 % | 14 % | 25 % | 0 % |
| 0,5 | 0,20 | 3,1 % | -7,1 % | 32 % | 26 % | 45 % | 2 % |
| 0,75 | 0,31 | 4,1 % | -11,3 % | 34 % | 37 % | 61 % | 17 % |
| 1 | 0,41 | 4,1 % | -15,6 % | 38 % | 47 % | 72 % | 42 % |
| 1,5 | 0,61 | 3,1 % | -24,4 % | 44 % | 63 % | 86 % | 82 % |
| 2 | 0,82 | ca. 0-0,5 % | -35,1 % | 50 % | 76 % | 94 % | ca. 96-97 % |

Fast andel f, med sann mu=0,2 og sigma=0,7:

| f | Vekst g |
|---|---|
| 0,10 | 1,8 % |
| 0,20 | 3,0 % |
| 0,41 | 4,1 % |
| 0,60 | 3,2 % |
| 0,82 (=2f*) | -0,1 % |
| 1,0 (fullt investert) | -4,5 % |

Selv f=1 er 2,4x Kelly ved Sharpe 0,3. Fullt investert er over-Kelly med mindre mu >= sigma^2 (ca. 49 % drift ved 70 % vol).

### 1.4 Edge-estimering ødelegger Kelly

Forventet sann vekst (%/år) når boten bruker `f = clip(c * mu_hat / sigma^2, 0, 1)` og `mu_hat ~ N(mu, sigma^2/T_est)`. Kolonner er T_est = 2 / 4 / 8 / 16 år, og se(mu_hat) er 0,49 / 0,35 / 0,25 / 0,17.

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

Konklusjon: med 2-4 års data gir full Kelly ca. 0 vekst selv med reell 20 % edge. Kvart Kelly beholder ca. 44 % av g* (1,8 av 4,1). Overestimering av mu er mye dyrere enn underestimering.

### 1.5 Fete haler og vol-targeting

- Fete haler endrer optimal f lite under daglig rebalansering. Empirisk optimum er 0,41 for df=3, 4 og 6, og 0,39 for normal. Teori gir 0,41. Hakene kommer fra gap større enn rebalanseringsintervallet, vol-klynging og leverage.
- Enkeltbar-tap for spot med f<=1 er maks f av egenkapitalen. Totalt ruin skjer bare ved f=1 og et -100 %-trekk i aktiva.
- Vol-targeting: `f_t = min(1, sigma_mål / sigma_hat_t)`, med EWMA `v_t = lambda v_{t-1} + (1-lambda) r_t^2` og lambda=0,94.
- Simuleringen av vol-targeting (to regimer 45 %/100 % vol, Sharpe 0,3, t4) viste ingen drawdown-gevinst:

  | Strategi | CAGR | p5 CAGR | Median maxDD | p95 maxDD |
  |---|---|---|---|---|
  | Fast f=0,4 | 4,2 % | -16,3 % | 49,5 % | 73,6 % |
  | Vol-mål 28 % | 4,9 % | -16,8 % | 50,1 % | 75,1 % |

  Dette tallet er **ikke reprodusert** av skeptikeren (v.py mangler). Det er modellspesifikt og gjelder bare denne EWMA-estimatoren og dette målet. Det er ikke generelt bevis mot vol-targeting.
- Litteratur: Moreira & Muir (2017) og Harvey et al. (2018) finner gevinster i aksjer og risikofaktorer. Cederburg, O'Doherty, Wang og Yan (2020) finner at gevinstene ikke er robuste out-of-sample. Gevinst i krypto er ikke dokumentert.

---

## 2. Gebyrer, break-even og skatt

### 2.1 Gebyrfakta (sekundærkilder, må sjekkes mot egen konto)

- **Firi:** flat 0,7 % per side for kjøp og salg, uten maker/taker-skille. Direkte kjøp har 1-3 % påslag. Markedsordre kan avvike opptil 3 % per side. Bare limit-ordre i ordreboken gir ca. 0,7 %.
- **Kraken Pro basis (AU/CA/UK-sider):** 0,40 % maker og 0,80 % taker. Tier 2 (fra $2,5K i 30-dagers volum): 0,30 % / 0,60 %. Instant Buy/Sell: 1 % (1,5 % egendefinert) pluss spread.
- **Kraken 0,25 % / 0,40 %** er ubekreftet som Pro spot for Norge. Bruk det kun som beste tilfelle.
- **Spread** på Firi er ikke oppgitt. 0,3 % er en antakelse.

### 2.2 Break-even per runde (eksakt)

Formel: `r* = 1/(1-f)^2 - 1 ≈ 2f`, der f er kostnad per side. Spread s legges til som `f -> f + s/2`.

| Scenario | Kostnad per side | Break-even runde |
|---|---|---|
| Firi, limit | 0,70 % | **1,415 %** |
| Firi + 0,3 % spread | 0,85 % | **1,722 %** |
| Kraken maker (Pro basis) | 0,40 % | **0,805 %** |
| Kraken taker (Pro basis) | 0,80 % | **1,613 %** |
| Kraken 0,25 % (ubekreftet, beste tilfelle) | 0,25 % | 0,502 % |

Rettelse: 0,40 % per side er Krakens **maker**-sats, ikke taker. Med taker-fyll er Kraken-basis (1,61 %) ikke billigere enn Firi (1,42 %). Kraken er bare billigere hvis boten pålitelig får maker-fyll via post-only, og kontoens faktiske nivå må bekreftes.

Firi-markedsordre med inntil 3 % per side gir inntil ca. 4x break-even sammenlignet med limit. Det er en øvre grense, ikke typisk verdi.

### 2.3 Maks antall runder per år

`N* = G / c`, der G er brutto årlig edge og c er kostnad per runde. Dette er nullpunktet. En nyttig strategi bør ligge godt under halvparten av N*.

| G (brutto edge) | c=0,8 % | c=1,4 % (min. hold) | c=1,7 % |
|---|---|---|---|
| 10 % | 12,5 | 7,1 (ca. 51 d) | 5,9 |
| 20 % | 25 | 14,3 (ca. 26 d) | 11,8 |
| 40 % | 50 | 28,6 (ca. 13 d) | 23,5 |

### 2.4 Skatt (22 %, sekundærkilder)

- Krypto-gevinst beskattes som kapitalinntekt med 22 % (inntektsår 2025). Tap er fradragsberettiget.
- Ingen skjermingsfradrag og ingen oppjustering (1,72) for krypto, og krypto kan ikke ligge i aksjesparekonto.
- Krypto-til-krypto-bytte er realisasjon. Skatten er på NOK-gevinst, så USD/NOK påvirker.
- FIFO: kilder er uenige om det er påkrevd. Primærkilden skatteetaten.no er ikke lest.
- Verifiser mot Skatteetaten før boten bygges på dette. Gjelder særlig FIFO, tapsrealisering (tax-loss harvesting) og eventuelle omgåelsesregler.

Utsettelsesverdi (10 år, null kostnader):

| Brutto CAGR | Skatt kun ved slutt | Skatt realisert hvert år |
|---|---|---|
| 30 % | 27,07 % | 23,4 % |
| 15 % | 12,94 % | 11,7 % |

Skatt hvert år gir netto CAGR lik 0,78 x brutto. Hver realisering mister rentes rente på betalt skatt.

Formel for buy-and-hold etter skatt: `W_T = (1+g)^T - t((1+g)^T - 1)`, og `CAGR = W_T^(1/T) - 1`.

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

Viktige forbehold, korrigert av skeptikeren:

- Tallene må tolkes som "alpha utover en eksponerings- og skattejustert baseline". Modellen gir strategien 60 % eksponering med `G = (1+g)^0,6 x (1+alpha)`, og det er en vilkårlig potensskalering.
- Allerede ved null kostnader og årlig skatterealisasjon trengs ca. +15 % alpha ved g=30 %. Det er omtrent to tredjedeler av de +22,6 % som er sitert for 4 runder per år på Firi. Resten (ca. 4-15 poeng, avhengig av N) er gebyreffekten.
- 60 % eksponering og bull-regime er antakelser, ikke kalibrert mot data.
- Modellen skatter hver syklus og trekker skatten umiddelbart. Norsk skatt gjelder årets netto resultat og betales etter året, og tap innen året motregnes. Det overdriver skattebyrden for N>1. Mangel på framføring av tap trekker motsatt vei. Bruk tabellene som størrelsesorden, og kjør en sensitivitet med skatt én gang per år.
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

Datalengde for t=2 (ensidig 95 % mot SR*=0, daglige data):

| Årlig SR | Normal | Fete haler (skjev -0,5, kurtosis 12) |
|---|---|---|
| 0,5 | 10,83 år | 10,99 år |
| 1,0 | 2,71 år | 2,80 år |

- Mot hurdel SR*=0,5 med sann SR=1,0: 10,84 år (normal) og 11,19 år (fete haler).
- Tosidig 95 % trenger ca. 1,4x mer, fordi (1,96/1,645)^2 = 1,42.
- Annualisert Sharpe-SE ved SR=1: 1,00 (1 år), 0,71 (2), 0,58 (3), 0,45 (5), 0,35 (8). Fete haler endrer lite på daglig frekvens.
- Enkel regel: år for t=2 er `(2/S)^2`. Sharpe 0,3 gir ca. 44 år, 0,5 gir 16, 1,0 gir 4 og 1,5 gir ca. 1,8.
- Historikk: BTC har ca. 12 år rimelig børsdata (2014+) og ETH ca. 9-10 år. 11 år er derfor grensetilfelle for BTC alene, og regimene er ikke stasjonære.

DSR (kryss-forsøk SR-std 0,5, skjev -0,5, kurtosis 12). SR0 er 0 (N=1), 0,787 (N=10), 1,265 (N=100) og 1,628 (N=1000).

| Observert SR / år | N=1 | N=10 | N=100 | N=1000 |
|---|---|---|---|---|
| 1,0 / 3 år | 0,956 | 0,641 | 0,326 | 0,143 |
| 1,0 / 5 år | 0,986 | 0,680 | 0,280 | 0,084 |
| 1,5 / 3 år | 0,994 | 0,885 | 0,654 | 0,415 |
| 2,0 / 3 år | 1,00 | 0,978 | 0,889 | 0,732 |

Forbehold: kryss-forsøk-std er fastsatt til 0,5. Under nullhypotesen krymper den med ca. 1/sqrt(år), omtrent 0,58 ved 3 år og 0,45 ved 5 år. SR0 skal derfor falle med lengre data. Påstanden "flere år hjelper ikke" er en artefakt, og 5-års-kolonnen er unøyaktig. DSR ved N=1 er bare PSR mot 0, altså ingen deflatering. N og kryss-forsøk-std er ikke observerbare, så tallene er illustrative.

Forventet maks årlig SR blant N rene støy-strategier over 3 år (simulert): 0,94 (N=10), 1,44 (N=100) og 1,85 (N=1000). Over 4 år: 0,77 / 1,26 / 1,61. En backtest-Sharpe på ca. 1,4 er altså det tilfeldigheter alene gir ved 100 forsøk.

PBO: enkeltverdier er svært frøavhengige (null ved N=100 varierte fra ca. 0,12 til 0,62 mellom frø). Bruk ingen enkelt-PBO som bevis. Rapporter snitt og spredning over mange frø, og bruk alltid sammen med DSR.

Bootstrap-eksempel (iid-serie, sann SR 0,8, observert 0,78, 5 år): 95 % KI ca. [-0,1, 1,64]. Serien er iid, så blokklengden har liten effekt. Fordelen med blokker er ikke demonstrert.

Holm-eksempel: p = [0,001, 0,01, 0,02, 0,04, 0,3] ved alfa 0,05 forkaster bare de to første.

### 3.3 Detekterbarhet for IC og hit rate

- `T = (2/IC)^2` uavhengige observasjoner for t=2: IC 0,02 gir 10 000, IC 0,05 gir 1 600, IC 0,10 gir 400.
- Hit rate mot IC (korrigert, kontinuerlig gaussisk signal): `hit = 0,5 + arcsin(rho)/pi`.

  | IC | Hit rate (korrigert) | Gammel, feil formel |
  |---|---|---|
  | 0,02 | 50,6 % | 51,25 % |
  | 0,05 | 51,6 % | 53,1 % |
  | 0,10 | 53,2 % | 56,3 % |

  Den gamle formelen `(2p-1) sqrt(2/pi)` overdrev med omtrent faktor pi/2. Den hører til en annen konvensjon (binært signal) og er ikke konsistent med E[r|long] under.
- Krevd rho for break-even-hit rate: 64 % krever rho ≈ 0,43 og 73 % krever rho ≈ 0,67. Konklusjonen "langt over realistisk" blir sterkere.
- Gaussisk mutual information: `-0,5 log2(1-IC^2)`, som gir 0,0003 / 0,0018 / 0,0072 bit per observasjon for IC 0,02 / 0,05 / 0,10.
- Utvalgsstørrelse for å oppdage hit rate p mot 0,5 (ensidig 5 %, styrke 80 %): p=0,52 krever ca. 3 860 handler, 0,55 krever ca. 616, 0,60 krever ca. 153 og 0,65 krever ca. 67.
- Bayesiansk hit rate-posterior fra 17 av 30 vinnere (Beta(1,1)): P(p>0,5)=0,76 og P(p>0,64)=0,19. Tretti handler forteller nesten ingenting.
- Shrinkage av IC med prior N(0, tau^2): faktor `tau^2/(tau^2 + 1/T)`. For tau=0,05 er den 0,38 ved T=250 og 0,71 ved T=1000. For tau=0,02 er den 0,09 og 0,29. Hårkutt på 60-90 % på små backtester.
- Effektiv bredde: `N_eff = n/(1+(n-1)rho)`. Med rho=0,7 gir 10 coins 1,37 og 20 coins 1,40. Diversifisering over krypto gir nesten ingen uavhengig bredde.

---

## 4. Trend, momentum og regimer

### 4.1 Formler

- Forventning per handel: `E = W*A - (1-W)*L`. I R-enheter: `E_R = W*P - (1-W)`, der P er snitt-gevinst delt på snitt-tap. Profit factor: `PF = W*P/(1-W)`. Break-even-treffprosent: `1/(1+P)`. Payoff 2 gir 33 % og payoff 3 gir 25 %.
- Eksempler: W=40 % og P=2,5 gir E=+0,40R og PF 1,67. W=35 % og P=3 gir +0,40R og PF 1,62. W=45 % og P=1,8 gir +0,26R og PF 1,47.
- Kelly for binær handel: `f* = W - (1-W)/P`. Bruk 25-50 % av dette.
- Variance ratio (Lo-MacKinlay): `VR(q) = 1 + 2 sum_{k=1}^{q-1}(1 - k/q) rho_k`. VR>1 betyr positiv autokorrelasjon (trend), VR<1 betyr mean reversion.
- Varians av VR under iid: `Var(VR(q)) ≈ 2(2q-1)(q-1)/(3qn)`.
- Hurst: `Var(sum av m avkastninger) ~ m^(2H)`. H=0,5 er random walk. Hurst er skjev på korte utvalg (støy ca. ±0,03-0,05), og VR er mer pålitelig.
- Ornstein-Uhlenbeck: `dX = -theta(X - mu)dt + sigma dW`. Diskret `dX_t = a + b X_{t-1} + e` med `halveringstid = ln2/theta = -ln2/ln(1+b)`. Simuleringen brukte diskret phi=0,95, altså kontinuerlig theta=0,0513 og halveringstid 13,51 dager. Estimert halveringstid var 13,45 (5 000 punkter). Kryptopriser feiler vanligvis ADF-testen (enhetsrot ikke forkastet).
- TSMOM (Moskowitz-Ooi-Pedersen 2012): `posisjon = sign(r_12m) * (0,40/sigma_t)`.
- EWMAC (Carver): forecast = (EMA_rask - EMA_treg) / prisvol, skalert til snitt |forecast| = 10 og begrenset til ±20. Par (rask, treg) = (2,8), (4,16), (8,32), (16,64), (32,128), (64,256). Skalarer: 10,6 / 7,5 / 5,3 / 3,75 / 2,65 / 1,87.
- Vol-skalert long/flat: `w_t = min(1, max(0, forecast/20) * vol_mål / sigma_t)`.
- Donchian: long hvis `close_t > max(high_{t-N..t-1})`, ut hvis `close_t < min(low_{t-M..t-1})`, med M<N.

### 4.2 Simuleringsresultater (8 år daglig, 60 % vol, 100-dagers SMA, long/flat, 1 bars forsinkelse, 0,25 % per side, 60 stier)

| Prosess | BH Sharpe | Trend Sharpe | maxDD BH / trend | Vinnerandel | PF |
|---|---|---|---|---|---|
| GBM (drift ca. 40 %) | 0,61 | 0,31 | -76 % / -71 % | 18 % | 1,79 |
| GBM, t(4) | 0,70 | 0,41 | -75 % / -70 % | 19 % | 2,02 |
| AR(1) phi=+0,05 | 0,73 | 0,51 | -76 % / -67 % | 19 % | 2,46 |
| AR(1) phi=+0,15 | 0,65 | 0,71 | -81 % / -61 % | 23 % | 3,02 |
| AR(1) phi=-0,10 | 0,67 | 0,14 | -70 % / -76 % | 15 % | 1,43 |
| Regimebytte | 0,44 | 0,64 | -88 % / -65 % | 18 % | 3,36 |
| Negativ drift + krasjhopp | -0,01 | -0,16 | -89 % / -80 % | | 0,91 |
| Ren OU | 0,30 | -1,47 | -100 % / ca. -100 % | 6 % | 0,06 |

Sirkulært blokkpar: 8-10 runder/år med 100-dagers SMA. Forventning per handel er positiv i GBM (ca. +2,5 % til +3,3 %), men det betyr ikke at strategien slår buy-and-hold.

Korrigert tolkning:

- **AR(1) phi=+0,15:** "trend slår BH" gjelder ikke. Parvise forskjeller over 200 stier på to andre frø var -0,049 (se 0,019) og -0,038 (se 0,020). Trend ligger omtrent likt eller litt under på Sharpe, men kutter maxDD fra ca. -81 % til ca. -61 %.
- **Regimebytte:** drift er ±0,30 %/dag, omtrent ±110 %/år, med 120 dagers oppholdstid. Det er bygget for å favorisere trend. Resultatet er antakelsesdrevet, ikke bevis for ekte krypto.
- **"Krasjhopp"-verdenen** har netto drift på ca. -22 %/år, 0,8x vol og 12 % hopp med sannsynlighet 1/60 per dag. Trend taper mot BH med ca. 0,07-0,10 Sharpe (parvis, robust), men verdenen viser ikke bare gap-risiko.
- Tabellens PF og payoff er snitt av ratioer per sti. Payoff på 8-14x er skjev og oppadrettet bias.
- Trend og mean reversion utelukker hverandre. Boten må vite hvilket regime den tror på.
- Realistiske win-rates for diversifiserte trendsystemer er 30-45 % (litteraturanslag, ikke verifisert). Enkeltaktiva med treg SMA gir 15-25 % her.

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

Dette gjelder iid og konstant 60 % vol, og er en modellverdi, ikke en prognose. Antakelsen om vedvarende Sharpe 1,0 er optimistisk. Anbefalt planleggingsintervall er Sharpe 0-0,5. Median maxDD for alltid-investert er derfor ca. 55-75 %, ikke 50-70 %.

Geometrisk CAGR for buy-and-hold ved 60 % vol: -16,5 % (SR 0), +12,7 % (SR 0,5) og +52,2 % (SR 1,0). Volatilitetsdrag er 0,5 sigma^2 = 18 prosentpoeng per år.

### 5.2 P(tap over 3 år) for buy-and-hold (korrigert)

Med `ln W_3 ~ N(3(SR*sigma - sigma^2/2), sigma^2 * 3)`: **SR 0 gir 69,8 %, SR 0,5 gir 36,5 % og SR 1,0 gir 11,3 %.** Tallet "ca. 60 %" i delrapporten var feil. Det tilhører "stopp uten re-entry"-strategien.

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

Buy-and-hold ved SR 1,0 gir geometrisk 52,2 % og median ca. 4,9x. Mean-CAGR-kolonnen er støyete (hale-tung), med feil på flere prosentpoeng (en reprodusert kjøring ga f.eks. 11,9 og 27,5 mot 12,7 og 34,1). Stol på geometrisk CAGR, median og P(tap), som stemte innen 1-2 punkter. Kjør 20 000 stier eller flere før mean-CAGR siteres.

Korrigert tolkning: med positiv Sharpe og iid avkastning reduserer strammere stopp avkastning monotont. Med null eller negativ edge løfter stopp geometrisk og median-utfall (SR 0: geometrisk -5 % til -12 % mot -16,5 % uten stopp), men skaper ikke positiv forventning. Stopp er forsikring mot et regime uten edge, betalt med forventet avkastning når edge er reell. Stopp uten re-entry gjør aktivaet om til nær-nullavkastning.

### 5.4 Teori

- Treffsannsynlighet for BM med drift m og vol s over [0,T]: `P(max >= a) = 1 - Phi((a-mT)/(s sqrt T)) + exp(2ma/s^2) Phi((-a-mT)/(s sqrt T))`. Ved m=0 er dette `2(1 - Phi(a/(s sqrt T)))`.
- Log-avstand for 30 % drawdown er `-ln(0,7) = 0,3567`. Ved sigma=60 % og 1 år er det bare 0,6 sigma av årlig støy.
- E[MDD] for m=0: `≈ 1,2533 s sqrt(T)`. Dette er **asymptotisk** og gjelder null logdrift. Aritmetisk SR 0 er et negativ-drift-tilfelle der E[MDD] vokser omtrent lineært, så formelen (som ville gitt ca. 53 % over 3 år) skal ikke brukes til å kontrollere 3-års-simuleringene (simulert snitt 74 %). For m>0 vokser E[MDD] omtrent logaritmisk i T.
- Gaussisk ES: `ES_a = -mu + sigma phi(z_a)/(1-a)`. Faktoren ved 97,5 % er 2,338. Student-t gir tyngre ES, og EVT/GPD eller Cornish-Fisher bør brukes for haler.
- Korrelasjonsbrudd (litteratur/stilisert fakta, ikke beregnet): alt-coin mot BTC stiger mot 0,8-0,95 i krasj. Bruk korrelasjon 1 i stress.

---

## 6. Hva matematikken forteller oss om prosjektet

### 6.1 Break-even per handel med Firi-gebyr

| Situasjon | Break-even (brutto bevegelse for å gå i null) |
|---|---|
| Firi limit, 0,7 % per side | 1,415 % |
| Firi limit + 0,3 % spread | 1,722 % |
| Firi markedsordre (inntil 3 % per side) | opptil ca. 6 % |
| Kraken maker/taker (basis) | 0,805 % / 1,613 % |

- Etter 22 % skatt: skatten rammer bare gevinster, så fortegnet for break-even er uendret. For å tjene netto x trengs brutto ca. `x/0,78` pluss kostnader.
- Inngangsregel: forventet brutto bevegelse skal være minst 3x break-even, altså ca. 4-5 % på Firi.
- Krevd treffprosent med 1,4 % rundkost: `p* = (L + c)/(W + L)`.

  | W / L | Krevd treffprosent |
  |---|---|
  | 3 % / 3 % | 73,3 % |
  | 5 % / 5 % | 64,0 % |
  | 10 % / 10 % | 57,0 % |
  | 10 % / 5 % | 42,7 % |
  | 20 % / 10 % | 38,0 % |
  | 5 % / 2,5 % | 52,0 % |

- Net Sharpe for W=L=5 % etter 1,4 % kost: treff 50 % gir -0,69 (6 handler/år) til -1,98 (50/år). 60 % er fortsatt negativ (-0,2 til -0,58). 65 % gir ca. +0,05 til +0,15. 70 % gir +0,32 (6) til +0,93 (50). Netto EV per handel er -1,4 % (50 %), -0,4 % (60 %), +0,1 % (65 %) og +0,6 % (70 %).
- Maks runder per år: se tabell 2.3. På Firi (c ≈ 1,4-1,7 %) er 1-4 runder per år målet.
- Break-even IC for long-only på BTC (daglig sigma 3 %, antatt): 1 dag 0,585, 7 dager 0,221, 30 dager 0,107, 90 dager 0,062. Bare hold på 30-90+ dager er plausibelt. Formelen er `c/(sigma_dag * sqrt(h) * 0,798)`.
- Forventet brutto meravkastning betinget på positivt signal er `IC*sigma_h*0,798` og ligger under kost: 7 dagers hold gir 0,13 / 0,32 / 0,63 % for IC 0,02 / 0,05 / 0,10, og 30 dager gir 0,26 / 0,66 / 1,31 %. Kost er 1,4 %. Tallene gjelder ferdighet utover drift og beta.

### 6.2 Nødvendig datalengde for signifikans

- Maks horisont er ca. 12 år BTC og 9-10 år ETH, ikke-stasjonære.
- Sharpe 0,5 kan ikke valideres out-of-sample på BTC/ETH alene (ca. 11 år behøves). Sharpe 1,0 trenger ca. 2,7 år mot null, men ca. 11 år mot en hurdel på 0,5.
- Mot BH som hurdel (BTC-Sharpe ca. 0,8-1,0 historisk, selektert) blir kravet enda strengere.
- Med 10 000 / 1 600 / 400 observasjoner for IC 0,02 / 0,05 / 0,10 er IC på 0,02-0,05 praktisk talt ikke verifiserbar for ett aktivum.
- Med sigma=70 %: se(mu_hat) er 0,49 (2 år), 0,35 (4), 0,25 (8) og 0,17 (16). Edge-krav for t=2: 196 år (mu 10 %), 49 år (20 %) og 12 år (40 %).
- Med 100 testede varianter og 3 års data er Sharpe 1,0 ikke bevis for edge (DSR 0,33).
- Konsekvens: velg få, økonomisk begrunnede parametre. Logg alle forsøk. Bruk 5-10 forhåndsregistrerte konfigurasjoner og rund-tall-parametre.

### 6.3 Posisjonsstørrelse

- Med sigma 70 % og Sharpe 0,3 er f* ≈ 0,41. Kvart til halvt Kelly gir f ≈ 0,10-0,20 av egenkapital (volatilitetsekvivalent), P(noen gang -50 % fra start) = 0,8-12,5 % og median 5-års maxDD 14-26 %.
- Bruk shrunket Sharpe: `f = c * S_shrunk / sigma_prognose`, med c ≤ 0,25-0,5. Prior Sharpe 0,2-0,3, shrinkage mot null og et drawdown-budsjett.
- Med faktisk edge-estimering fra 2-4 år er kvart Kelly eneste regime som beholder noe av g*.
- Cap på 1,0 (spot, ingen leverage). Fullt investert er likevel over-Kelly ved høy vol.
- Rebalanseringsbånd: bare juster hvis `|f_mål - f_nå| > ca. 25 % av f_mål` eller 5 % av egenkapital.
- Sigma-gulv og sakte vol-estimat (maks av 30d og 90d EWMA).
- Drawdown-bryter (forslag): halver risiko ved -15 % fra topp og gå flat ved -25 %, og skaler c ned når realisert drawdown overstiger simulert p90.

### 6.4 Drawdown-sannsynligheter

- 30 % drawdown på 3 år er så godt som sikkert for alltid-investert (over 99 %) ved 60 % vol, uansett Sharpe 0-1. Forventning til bruker: median maxDD ca. 55-75 %.
- P(maxDD>50 %) over 3 år er 95 % / 84 % / 65 % for Sharpe 0 / 0,5 / 1,0 (aritmetisk) og 90 / 74 / 52 % (logdrift).
- Fra posisjonsstørrelse: over 5 år er P(maxDD>50 %) = 0 / 2 / 17 / 42 % ved c = 0,25 / 0,5 / 0,75 / 1.
- P(tap over 3 år) for BH: 70 / 36,5 / 11 % ved Sharpe 0 / 0,5 / 1,0.
- Sharpe-estimat med 5 års data og punkt-Sharpe 0,78 har 95 % KI på ca. [-0,1, 1,6].
- Gap-risiko: bruk dagstap på 30-40 % som krasj-antakelse (2020-03, Luna, FTX). Stopp på spot kan gli, særlig på Firi.

### 6.5 Hva IC og treffprosent må være

- Realistisk krypto-IC for ett kostnadsbevisst, out-of-sample-signal: 0,02-0,05, sjelden opptil 0,10 før kost. Dette er et skjønnsmessig anslag, ikke målt.
- Hit rate ved disse IC-ene er 50,6-53,2 % (korrigert formel).
- Symmetriske småhandler (3 % eller 5 %) krever 64-73 % treff og rho 0,43-0,67, altså langt over realistisk. Høyfrekvent mønstergjenkjenning (candlesticks, korte ML-horisonter) er dermed utelukket.
- Asymmetriske trend-handler krever bare ca. 38-43 % treff (W 10 % / L 5 % gir 42,7 %, W 20 % / L 10 % gir 38 %).
- Fundamental lov: `Sharpe = IC*sqrt(BR)`, før kost og TC.

  | IC | 4 | 12 | 52 | 250 | 1000 bets/år |
  |---|---|---|---|---|---|
  | 0,02 | 0,04 | 0,07 | 0,14 | 0,32 | 0,63 |
  | 0,05 | 0,10 | 0,17 | 0,36 | 0,79 | 1,58 |
  | 0,10 | 0,20 | 0,35 | 0,72 | 1,58 | 3,16 |

  Eksempel: 12 uavhengige bets per år med IC 0,05 gir brutto IR ≈ 0,17, og med TC 0,5 ca. 0,09. Prediksjonsferdighet kan alene ikke gi meningsfull Sharpe ved lav omsetning. Avkastning må komme fra beta (BTC/ETH-drift) og drawdown-unnvikelse.

### 6.6 Skatteeffekt

- 22 % på realisert gevinst. Utsettelse er verdifull: ved 30 % brutto gir BH med skatt til slutt 27,07 % netto CAGR mot 23,4 % ved årlig realisering. Ved 15 % brutto er det 12,94 % mot 11,7 %.
- Hver handel utløser både gebyr og tap av utsettelse. Frekvent handel kombinerer begge.
- Krypto-til-krypto er skattbart, så hold deg til BTC/ETH <-> NOK/stablecoin. Skattemodell må inn i backtesten (22 % på NOK-gevinst per realisering med tapsmotregning).
- Rapporter netto-CAGR etter skatt mot BH med skatt ved slutt.
- Boten trenger ca. +10 % til +30 % per år alpha for å slå BH etter skatt på CAGR i bull-regime (kalibrering usikker, delvis antakelsesdrevet, se 2.5). Realistisk verdi er drawdown-kutt, for eksempel fra ca. -75 % til ca. -35 %.
- Tax-loss harvesting og FIFO-regler er ikke verifisert. Bygg ingen botlogikk på dem før Skatteetaten er lest.

---

## 7. Samlet beslutningsliste

1. **Aldri full Kelly.** Maks 0,25-0,5 av shrunket Kelly. Ved usikker edge og 2-4 års data er 0,25 å foretrekke. Verdi økes bare etter akkumulert out-of-sample-bevis.
2. **Ingen leverage.** Spot-cap 1,0. Fullt investert er allerede over-Kelly i høyvol-regimer.
3. **Prior og shrinkage:** bruk Sharpe-prior 0,2-0,3, krymp mot null, og bruk nedre grense på blokk-bootstrap-KI for sizing.
4. **Turnover-budsjett:** 1-4 runder per år på Firi. `N_max = 0,25 * G/c`. Treg signal (EMA 32/128 eller 64/256) med hysterese (for eksempel ±5 % rundt MA) og kombinasjon av trege og raske signaler.
5. **Inngangsgate:** forventet brutto bevegelse minst 3x break-even (ca. 4-5 % Firi). Standard er å ikke handle.
6. **Kun limit-ordre** (post-only på Kraken). Aldri Firi instant eller direkte kjøp. Logg faktisk slippage og regn om c fra live-fyll.
7. **Børsvalg:** Kraken er bare billigere hvis maker-fyll er pålitelig og kontoens nivå er bekreftet. Sjekk faktisk gebyrnivå (0,25/0,40-radens status er ubekreftet) og om bankoverføring og regulering passer.
8. **Boten er et risikooverlegg** (trend/regime-filter 100-200 dager), ikke en prediksjonsmotor. Vurder på drawdown, Calmar og Sharpe mot BH etter skatt, ikke på treffprosent. Forvent 15-25 % vinnerandel i enkeltaktiva-trend, og ikke "fiks" det med stramme stopp.
9. **Ingen høyfrekvent mønstergjenkjenning.** Krevd IC er urealistisk.
10. **Drawdown-regler:** bryter halv risiko ved -15 % og flat ved -25 % fra topp, med re-entry-regel (nedkjøling eller gjenvunnet trend). Aldri "stopp uten re-entry". Brede stopp (30-35 %) som katastrofevern, ikke tette 15 %-stopp (8 trigges på 3 år).
11. **Vol-targeting:** bruk som eksponeringsbegrensning, ikke som lovet Sharpe-løft. Nullresultatet i simuleringen er modellspesifikt og uverifisert.
12. **Regimegate (variance ratio):** ikke bruk rullerende VR på 90-250 dager. SE er 0,36 ved n=90, 0,21 ved n=250 og 0,11 ved n=1000, større enn avvikene. Bruk vinduer på 500 dager eller mer, eller dropp og stol på trege signaler pluss vol-skalering. Ingen mean reversion på kryptospot long-only (OU-trend-tapet var katastrofalt).
13. **Validering:** logg alle forsøk. Krev DSR over 0,95 med effektivt N, CPCV/purged walk-forward med embargo, og PBO over mange frø som tilleggsindikator. Minimer parametre (5-10 forhåndsregistrerte). Test mot BH som hurdel.
14. **Skatt:** modeller 22 % på NOK-gevinst i backtest. Unngå krypto-til-krypto. Før per-lot-kostnadsbasis og dokumenter FIFO/spesifikk identifikasjon. Les Skatteetaten primært før FIFO-, tapsrealiserings- og omgåelsesregler legges inn.
15. **Brukerforventning:** 30 % drawdown er normalt, ikke ekstremt. Forventet geometrisk vekst er lav (g* ≈ 4 %/år ved mu 20 % og 70 % vol før gebyr og skatt). Ikke lov avkastning.
16. **Ting som må verifiseres før bruk i dokumentasjon:** alle litteraturhenvisninger, Kraken-gebyrnivå, Firi-spread, skattefakta, CTREND-replikasjonens eksakte tall, og Baker-McHale-tilnærmingen.

---

## 8. Python-kode-oversikt

Rekkefølgen under er funksjon, formål og delrapport. Kodene er identiske med skeptikernes reproduserte versjoner, med de rettelsene som er nevnt. De må kjøres i fullversjon (numpy, scipy, pandas) før tall siteres.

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
    print(name, breakeven(f))
# Tabeller: sim(g, 10, 0.6, alpha, N, c, 0.22) for N i [1,2,4,8,12,26]
# Krevd alpha: brentq(lambda a: sim(g,10,0.6,a,N,c,0.22)-bh(g,10,.22,True), -0.5, 3)
```

Merk: modellen skatter hver syklus, så N>1-kolonnene overdriver skattebyrden. Kjør en variant med skatt én gang per år på netto gevinst og lossframføring før de brukes.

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

- Alle simuleringer antar konstant sann mu og sigma, iid (eller t4) avkastning, ingen gebyr (unntatt der oppgitt), ingen skatt (unntatt 8.2), og daglig overvåkning.
- Vol-klynging, autokorrelasjon og regimeskift er stort sett ikke simulert, men er det som avgjør om stopp og trendfilter virker.
- Ingen NOK/USD-effekt, innskudds- og uttaksgebyrer, nettverksavgifter eller staking-skatt.
- Ingen av de nevnte kodene er kjørt mot ekte BTC/ETH-data i denne omgangen.