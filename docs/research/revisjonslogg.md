# Revisjonslogg: kunnskapsbasene (2026-11-27)

Gjelder `crypto-kunnskapsbase.md` (C) og `matematikk-kunnskapsbase.md` (M). Revisjonen bygger på en uavhengig gjennomgang av kode og tekst, og på primærkilder (firi.com/no/priser, kraken.com/pro/fees, Skatteetaten Skatte-ABC V-13). Ingen ekte handler og ingen autentiserte API-nøkler er brukt. Ingen tall er justert for å se bedre ut; negative og betingede resultater er beholdt.

Merking innført i begge filer: **PROOF** (matematisk, gyldig bare gitt forutsetningene), **EMPIRICAL** (observert i data eller navngitt simulering; "modell-EMPIRICAL" = simulert, ikke markedsdata), **ASSUMPTION** (antakelse/tommelfingerregel).

## A. Tilbaketrukne påstander

| # | Påstand (opprinnelig) | Hvor | Status | Grunn |
|---|---|---|---|---|
| 1 | FIFO er (muligens) påkrevd; "kilder er uenige" | M 2.4, 6.6, 7.14 | **Trukket tilbake** | Skatteetaten V-13-3.4.5: ikke noe FIFU-prinsipp; lot-valg tillatt hvis dokumentert. Gjennomsnittsmetode ikke angitt (uverifisert). |
| 2 | Høyfrekvent mønstergjenkjenning er "utelukket" / "matematisk utelukket" | M 6.5, 7.9 | **Myknet** | Betinget av Firi 1,4 % rundtur, IC 0,02-0,10 (skjønn), symmetriske handler og ubetinget treff-mapping. Nå: lønnsomhet etter kost må testes; ikke støttet under antakelsene. |
| 3 | "Trend og mean reversion utelukker hverandre" | M 4.2 | **Trukket tilbake** | Regimeantakelse, ikke bevis; kan sameksistere på ulike horisonter. |
| 4 | "Sharpe 0,5 kan ikke valideres, ca. 11 år" som universelt tall | M 0, 3.2, 6.2 | **Omformulert** | 10,8 år er 50 % styrke (ensidig 5 %, iid, kjent sann SR). 15-16 år tosidig/t=2, ca. 25 år for 80 % styrke. Simulering: styrke 0,488 ved 10,83 år. |
| 5 | "Sharpe under ca. 0,6 uidentifiserbar på 10-12 år" | M 0 | **Omformulert** | Betinget (t=2, iid); nå "påvisbar bare med lav styrke". |
| 6 | "1-4 runder per år er målet" / "maks 2-4" (inkonsistent) | M 0, 2.3, 6.1, 7.4; C 6.3 | **Trukket som universelt krav** | Tommelfingerregel `0,25*G/c` med antatt G=10-20 % og c=1,4-1,7 %; ved c=0,8 % eller G=40 % gir den 3-12. Ensrettet formulering, antakelser oppgitt. |
| 7 | Tabelloverskrift "for t=2 (ensidig 95 %)" (3.2) | M 3.2 | **Rettet** | Tallene 10,83/2,71 bruker z=1,645; t=2 gir 16/4. Konvensjonstabell innført. |
| 8 | Annualisert Sharpe-SE ved SR=1: 1,00/0,71/0,58/0,45/0,35 | M 3.2 | **Rettet** | Mangler `1+SR^2/2`: riktig 1,22/0,87/0,71/0,55/0,43. |
| 9 | Kraken taker-break-even 1,613 % | M 2.2, 6.1 | **Rettet til 1,619 %** | Transkripsjonsfeil. Scriptfilen `fees_breakeven.py` har i tillegg feil etikett (0,40 % kalt taker); ikke endret her. |
| 10 | Kraken-nivåer 0,25/0,40 og 0,16/0,26 som scenario | M 2.1, 2.2, 7.7; C 5.2 | **Trukket tilbake** | Ikke bekreftet av kraken.com/pro/fees. Erstattet av verifisert trapp. |
| 11 | Firi-gebyr fra sekundærkilde, "kan hende maker/taker-skille" | M 2.1; C 5.1 | **Erstattet** | firi.com/no/priser: flatt 0,70 %, ingen skille; antatt maker = taker (ASSUMPTION). |
| 12 | "Full Kelly gir ca. 0 vekst med reell edge på 2-4 år" (universelt) | M 0, 1.4 | **Myknet** | Gjelder modellen (mu=0,20, N(mu, sigma^2/T), ingen shrinkage, klipp [0,1]); ved mu=0,40 ca. 11-12 %/år. |
| 13 | "Kvart Kelly er eneste regime som beholder noe av g*" | M 1.4, 6.3 | **Trukket tilbake** | Mot egen tabell: ved mu=0,20, T=4 er halv 1,83 vs kvart 1,78; halv vinner ved T=8-16. |
| 14 | "Kvart Kelly beholder ca. 44 % av g*" som simuleringsresultat | M 1.4 | **Omformulert** | Er `c(2-c)`=0,4375 (PROOF uten estimeringsfeil). |
| 15 | "Overestimering er mye dyrere enn underestimering" | M 1.4 | **Trukket tilbake** | g(f) er kvadratisk, tapet er symmetrisk (PROOF); asymmetrien kommer fra klipp [0,1]. |
| 16 | "P(noen gang -50 % fra start) 0,8-12,5 %" lest som 5-årstall | M 1.2, 6.3 | **Omformulert** | Uendelig-horisont øvre grense; eksakt 5 år: 0,0001 % / 0,97 % (c=0,25 / 0,5). |
| 17 | Optimal f 0,41 (df 3/4/6) vs 0,39 (normal) | M 1.5 | **Trukket tilbake som funn** | Ikke produsert av script; kontroll ga 0,376-0,422 = MC-støy. |
| 18 | Tabell 1.3 "identisk med scriptet" (median CAGR 4,1 m.fl.) | M 1.3, 8 | **Tabell erstattet** | Avvek opptil ca. 1 pp fra seed 1; 4,1 var teoriverdien. Ny tabell reprodusert med seed og MC-SE oppgitt. |
| 19 | "Kodene er identiske med reproduserte versjoner" | M 8 | **Trukket tilbake** | Utdrag er forenklede; script og dok avviker. |
| 20 | AR(1) phi=+0,15: "Trend 0,71 vs BH 0,65" (trend slår BH) | M 4.2 | **Trukket tilbake** | Parvis -0,02 til -0,065; phi=0,15 er urealistisk høy for BTC daglig. |
| 21 | OU buy-and-hold maxDD -100 % | M 4.2 | **Rettet til ca. -46 %** | Stasjonær log-pris gjør -100 % umulig. |
| 22 | Rader "GBM t(4)" og "negativ drift + krasjhopp" | M 4.2 | **Merket ureproduserbare** | Generator mangler i repo. |
| 23 | "Realistisk win-rate 15-25 %"; "forvent -75 % til -35 % drawdown-kutt" | M 4.2, 7.8 | **Myknet** | Avhenger av SMA-lengde, vol, drift; store kutt bare i trend-vennlige prosesser. |
| 24 | "30 % drawdown er normaltilfellet / > 99 %" | M 0, 6.4, 7.15 | **Myknet** | Modell: 0,986-1,000 (iid, 60 % vol). Historisk påstand må bygge på historiske data (C 2.3). |
| 25 | "Median maxDD 55-75 %" | M 5.1, 6.4 | **Rettet** | 50-75 % på tvers av konvensjon og haler. |
| 26 | "Boten trenger +10-30 % alpha for å slå BH" / "alpha" i tabell 2.5 | M 2.5, 6.6 | **Omformulert** | Ca. 15 poeng er eksponeringshandikap (e=0,6, vilkårlig potensskalering). Med e=1,0: +7,0/+10,3/+16,9 % ved c=1,4 %, g=30 %. |
| 27 | "Gebyrer dominerer" | M 0 | **Myknet** | Ved N >= 4; ved N <= 2 dominerer skatt og eksponering. |
| 28 | Per-syklus-skatt "overdriver skattebyrden for N>1" | M 2.5, 8.2 | **Kvantifisert** | <= 1 poeng i den deterministiske modellen. |
| 29 | "Hårkutt 60-90 %" for IC-shrinkage | M 3.3 | **Rettet til 29-91 %** | Avhenger av antatt tau. |
| 30 | Krevd rho 0,43/0,67 ("langt over realistisk") | M 3.3, 6.5 | **Myknet** | Ubetinget arcsin-mapping brukt på handelsnivå; selektive strategier får høyere treffrate (0,579 vs 0,532); ved c=0,8 % kreves p*=58 %. |
| 31 | "Sharpe ca. 1,4 er det tilfeldighet gir ved 100 forsøk" | M 3.2 | **Myknet** | Snitt for uavhengige forsøk; lavere for korrelerte; ikke en grense. |
| 32 | "DSR 0,33 ved 100 varianter" | M 6.2 | **Merket illustrasjon** | Fast kryss-forsøk-std 0,5 og antatt N. |
| 33 | PBO-spenn 0,12-0,62 | M 3.2 | **Utvidet** | Egne kjøringer 0,23/0,57/0,88. |
| 34 | Hurst-støy "±0,03-0,05"; VR uten skjevhet | M 4.1 | **Rettet** | Gjelder bare n >= 1000; skjevhet ved n=90/250. |
| 35 | Mean-CAGR i stopp-tabell (5.3) | M 5.3 | **Merket støydominert** | N=4000 t4; ikke monoton. |
| 36 | p_hit "eksakt" for daglige data | M 5.4 | **Myknet** | Øvre grense; 0,7-1,2 pp gap. |
| 37 | CTREND-tall "Sharpe 0,01, alpha -1,38 %" | M 4.3 | Uendret (allerede merket uverifisert) | Ikke lest i fulltekst. |
| 38 | Skatt "[U] ikke researchet" | C 5.4 | **Erstattet** | Primærkilde lest; uverifiserte punkter listet. |
| 39 | Binance og børs-dataavhengigheter uten tilgjengelighetsdata | C | **Utvidet** | Ny seksjon 7. |

## B. Endringer per fil

### matematikk-kunnskapsbase.md
- Header: merkingsforklaring, standardforutsetninger.
- 0 Sammendrag: alle seks punkter omskrevet med forutsetninger og PROOF/EMPIRICAL/ASSUMPTION.
- 1.2: 5-årseksakte verdier; uendelig-horisont-grense markert. 1.3: forutsetninger, seed, ny reprodusert tabell, teori-median 4,17 %, MC-SE. Eksponeringsavsnitt: Sharpe 0,286, scenario uten edge over BH. 1.4: forutsetninger (ingen shrinkage, klipp, kjent sigma), konklusjoner omskrevet. 1.5: optimal-f-påstand og vol-targeting-forbehold.
- 2.1: ny kostnadsseparasjon (maker, taker, spread, slippage, FX, annet), verifiserte Firi- og Kraken-satser, ikke-fyll. 2.2: ny break-even-tabell (Firi, Kraken starter og $10k, maker/taker/blandet). 2.3: N*-forutsetninger. 2.4: skatt fra Skatteetaten (ingen FIFU, tap fradragsberettiget, gebyrkapitalisering, realisasjon, FX, formue, virksomhetsrisiko, uverifiserte punkter) og ny skattemodell per inntektsår med realiserte tap, utsettelse og latent skatt ved slutt. 2.5: forbehold omskrevet (alpha-feilbetegnelse, kost på hele formuen, skatt per år, deterministisk, BH uten kost).
- 3.2: konvensjonstabell for datalengde, SE-korreksjon, autokorrelasjon, DSR-forbehold med korrigerte SR0, PBO, bootstrap. 3.3: arcsin-forbehold, selektive handler, shrinkage-spenn, effektiv bredde.
- 4.1-4.2: Hurst/VR-skjevhet, ny tabell (rader merket), parvise forskjeller, OU-rettelse, PF/payoff-forbehold, softer trend-kommentarer.
- 5.1-5.4: konvensjoner, SE, stopp-forbehold, p_hit-grense.
- 6.1-6.6: break-even-tabell oppdatert, 1-4-regel som tommelfingerregel, datalengde, posisjonsstørrelse, drawdown, IC/hit-rate, skatteeffekt.
- 7: punkt 1, 4, 6, 7, 8, 9, 10, 11, 14, 15, 16 omskrevet.
- 8: 8.0-intro, 8.2-merknader, 8.7-begrensninger (rng, SE, utdaterte scripts).

### crypto-kunnskapsbase.md
- Header: PROOF/EMPIRICAL/ASSUMPTION-tolkning av [V]/[H].
- 4.3: Kelly- og Monte Carlo-linjer tagget og forutsetninger oppgitt.
- 5.1: Firi-gebyr [V] fra firi.com/no/priser (0,70 % maker og taker, ASSUMPTION for split), kostnadskomponenter adskilt.
- 5.2: Kraken-trapp verifisert, API-grenser, NOK/EUR-FX, MiCA-forbehold.
- 5.4: skatt omskrevet fra Skatteetaten (ingen FIFU, m.m.).
- 6.3: limit-ordre fylles ikke alltid, 1-4 som tommelfingerregel, Kraken-linje. 6.6: backtest-krav inkl. skatt og datalengde. 6.7: oppfølgingspunkter oppdatert. 3.1: kostnadsforbehold (0,25 % mot 0,70 %).
- Ny seksjon 7: datatilgjengelighet.

## C. Åpne punkter (ikke utbedret her)
- `research_code/prob_patterns.py` linje 8 bruker fortsatt gammel IC-til-hit-formel; `fees_breakeven.py` har feil Kraken-etikett; `trend_math.py` mangler generatorer og fast rng. Scriptene er ikke endret (kun docs).
- DSR-tabellen (3.2) er ikke regenerert med 1/sqrt(år)-skalert std; korrigerte SR0 er oppgitt i tekst.
- Ikke verifisert: Firi faktisk maker/taker-fyll, spread over tid, Kraken NOK-EUR-FX og spread, tapsframføring, omgåelsesregel, kurskilde, formuesskatt-detaljer, BTC/ETH-historikklengde mot data.
