# Kunnskapsbase: kryptomarkedet for spot long/flat trendbot (Firi/Kraken)

Status per 2026-11-27 (revidert, se `revisjonslogg.md`). Alt under bygger på research-materialet og revisjonens korreksjoner. Kildemerking: [V] = verifisert (reprodusert mot live data/primærkilde), [S] = sekundærkilde/medierapportert, [U] = uverifisert, [H] = heuristikk/designvalg som må tunes (ikke utledet resultat). Påstandsmerking brukes der en påstand er regnet eller tolket: **PROOF** (matematisk, gyldig bare innenfor oppgitte forutsetninger), **EMPIRICAL** (observert i data eller navngitt simulering; utvalg oppgitt), **ASSUMPTION** (antakelse eller tommelfingerregel). Grovt: [V] svarer til EMPIRICAL, [H] til ASSUMPTION. Alle simuleringer (Kelly, Monte Carlo, Sharpe-datalengde) er modell-EMPIRICAL og hviler på forutsetningene i matematikk-kunnskapsbasen: iid avkastning, konstant kjent sigma, null kostnad og skatt med mindre annet er oppgitt.

---

## 1. Markedsstruktur

### 1.1 Volatilitet, korrelasjon og beta (Kraken daglige close, 2024-12-07 til 2026-11-26, n=720) [V]
- Annualisert vol: BTC 44 %, ETH 68 %, SOL 76 %, XRP 75 %.
- Korrelasjon mot BTC: ETH 0,85, SOL 0,82, XRP 0,81. Alt-alt 0,78-0,83.
- Beta mot BTC (full): ETH 1,34, SOL 1,43, XRP 1,39. Siste 90 dager: 1,18 / 1,26 / 1,32.
- Down-beta vs up-beta: ETH 1,42/1,33, SOL 1,43/1,24, XRP 1,42/1,41. Korrigert tolkning: forskjellene ligger innenfor støy (SE ca. 0,06-0,08, og regresjon på fortegnsavkuttede delutvalg er skjev). Det som er støttet er at alts ikke gir nedsidebeskyttelse (down-beta godt over 1), ikke at nedside-beta er asymmetrisk høyere.
- P(ETH < -5 % | BTC < -3 %) = 61 % (n=56, 95 % KI ca. 48-72 %), mot ubetinget P(ETH < -5 %) på ca. 6,5 %. Løftet (ca. 9x) er det reelle beviset på at krasj deles. Diversifisering på tvers av majors svikter når den trengs.
- Lengre BTC-historikk (CoinMetrics) viser sekulær volnedgang: periodevol 2013-16 94 %, 2017-19 83 %, 2020-22 74 %, 2023-26 46 %. ETF-æraen ligger på ca. 42-52 %. ETH vol er typisk 1,3-1,5x BTC.

### 1.2 Fete haler [V, delvis påvirket av tidlige datafeil]
- BTC daglig persentiler 1/5/50/95/99: -11,1 / -5,6 / +0,14 / +6,0 / +11,0 %. ETH 1 %: -15,1 %, 99 %: +15,9 %.
- Fullsample-kurtose (26) er oppblåst av glitcher i tidlige data (f.eks. -66 % på en dag i 2013). Ignorer tidlige ekstremhaler.
- Student-t (df=3) simulering: P(|dagsbevegelse| > 10 %) = 1,6 % (ca. 6 dager/år) vs 0,43 % under normalfordeling, altså ca. 3,7x hyppigere. Stopper dimensjonert på normalantakelser blir truffet og gappet gjennom oftere. [Illustrasjon, antatte parametre]

### 1.3 Oktober 2025-kaskaden [S, medierapportert]
- 10-11. okt 2025: ca. 19 mrd USD likvidasjoner (CoinGlass-basert), ca. 16,7 mrd longs vs 2,5 mrd shorts. Perp open interest ned ca. 43 % (217 til 123 mrd). Venue-fordeling (Hyperliquid ca. 10,2, Bybit ca. 4,6, Binance ca. 2,4 mrd) er ikke sammenlignbar på tvers av børser. Tallene er pålydende verdi av tvangslukkede posisjoner, ikke realiserte tap.
- Trigger: tariff-nyhet oppå rekord-OI og overfylte longs. Orderbøker tynnet kraftig, børsspesifikke sikkerhets-/prisingsproblemer forsterket. Børs-API-er fikk latens og feil akkurat da volatiliteten toppet. "9x tidligere daglig rekord" og skyld på market makere (Wintermute avviser) er [U]. Ingen primær børs-post-mortem funnet.
- Mekanikk: likvidasjonskaskader er raske (minutter), overshooter og mean-reverter delvis.

### 1.4 Dominans og altseason [S, lav autoritet, kilder er uenige]
- Altcoin Season Index ca. 47-49 (under 75-terskelen). BTC-dominans rapportert ca. 57-61 %. Store alts (ETH, SOL, XRP, BNB) rapportert å ligge etter BTC i 2026. Behandles som omtrentlig.
- ETH/BTC 0,0279 vs 2025-topp 0,0422 og post-2018-bunn 0,0164 (2019-09) [V fra CoinMetrics].

### 1.5 Mikrostrukturprinsipper [generelle, ikke målt her]
- Maker: lavere avgift og tjener spread, men adverse selection og risiko for ikke-fill. Taker: spread pluss avgift.
- Perp-funding baseline ca. 0,01 % per 8t (ca. 11 %/år) [U, generell kunnskap]. Funding og basis signaliserer belåningstrengsel.
- Tynnere bøker i helger og asiatiske timer gir bredere spreads og større gap. BNB er knyttet til Binance-spesifikk risiko. XRP har idiosynkratiske juridiske/nyhetshopp.
- Markedspåvirkning: kvadratrot-modell kost ≈ Y·σ_dag·√(Q/ADV). Med antatt ADV 3e8 USD gir den 0,4 / 1,2 / 3,7 bps for 1k / 10k / 100k USD ordre. Dette er helt avhengig av antatt ADV og Y=1 [H]. For Firi/Kraken NOK/EUR-bøker og alts kan ADV være 10-100x lavere, og kosten tilsvarende titalls bps. Konklusjonen "avgifter og spread dominerer over impact" er derfor kun støttet for Firi (se kapittel 5), der spreaden er enorm, og må ikke generaliseres. ADV og dybde må måles fra API.

---

## 2. Sykluser og regimer med tall

### 2.1 Datagrunnlag og forbehold
CoinMetrics daglige referansepriser (BTC fra 2013, ETH fra 2015-08) [V, kode reprodusert]. Avviker 1-5 % fra børs-close og intradag-bunner. Tidlige data (2013-15, ETH 2015-16) har glitcher; ETH 2015-tall (vol 193 %) er upålitelige.

### 2.2 Nåtilstand (2026-11-26) [V for CoinMetrics-tall, S for nyheter]
- BTC ca. 60,4k (CoinMetrics), ca. 61,8k i presse. ATH 124,8k daglig close (2025-10-06; intradag ca. 126,1k). Drawdown -51,6 % på close. Close-bunn hittil 58,5k (2026-06-30, -53,1 %). Presse oppgir intradag-bunn ca. 55,1-55,6k 21. nov (ca. -56 %). Skill alltid close-basert (-53 %) fra intradag-basert (-56 %). 200d SMA ca. 71,9k (BTC ca. 16 % under). YTD 2026 ca. -31 %. 30d realisert vol ca. 48 %. 416 dager siden toppen.
- ETH ca. 1685 vs ATH 4831 (2025-08-22), -65 %. Close-bunn 1565 (2026-06-06, -67,6 %). YTD ca. -43 %.
- Makro [S, svakt verifisert]: Fed hevet renten i september 2026 (første heving siden juli 2023), holdt 3,75-4,00 % 28. okt (10-2, to dissenter for heving), ca. 83 % odds for desemberheving (sene oktober-data, kan ha endret seg). ETF-utstrømning i november (ca. -1,9 mrd), ca. 2 mrd likvidasjoner, regulatorisk frykt etter midterm-valg. ETF-flyt 2026 YTD oppgis fra ca. -2,5 til -4,5 mrd avhengig av aggregator; IBIT-beholdning 784k vs 806k BTC. ETF-æraen forhindret ikke en bear på 53-56 %.

### 2.3 BTC drawdown-episoder (daglige close) [V]
| Topp | Dybde | Dager topp til bunn | Gjenvinning |
|---|---|---|---|
| 2013-04 | -71 % | 88 | 122 d |
| 2013-12-04 | -84,5 % | 406 | 771 d |
| 2017-12-16 | -83,8 % | 364 | 716 d |
| 2021-04 (midt i bull) | -53 % | 98 | 91 d |
| 2021-11-08 | -76,7 % | 366 | 481 d |
| 2025-10-06 | -53,1 % (hittil) | 267 | ikke gjenvunnet |

ETH: 2018 -94,0 % (gjenvinning 766 d), 2021-22 -79,4 % (1161 d), 2025-26 -67,6 % (ikke gjenvunnet).
Ved dag 417 etter toppen var BTC-drawdown -78 % (2013), -83 % (2017), -75 % (2021) mot -52 % nå. Enten en mye mildere syklus, eller siste ben gjenstår. Ikke avgjørbart; bunnen er ikke bekreftet.

### 2.4 Halvering og fireårssyklus
- Halvering til topp: 525, 546 og 534 dager. Multipler 30,1x, 7,9x, 1,9x. Bunn kom 364-406 dager etter topp i de tre klassiske bearene.
- Forbehold: n=3. Dempet amplitude er delvis mekanisk (større basispris), ikke bevis for en lov. Både "syklusen er død" og "syklusen lever" er ubevist. Prognoser om bunn okt 2026-jan 2027 på 42-55k er lavkvalitets mønsterprognoser [U].

### 2.5 Årlige avkastninger og vol (BTC) [V]
2013 +5373 %, 2014 -56 %, 2015 +34 %, 2016 +126 %, 2017 +1337 %, 2018 -73,5 %, 2019 +94 %, 2020 +305 %, 2021 +60 %, 2022 -64 %, 2023 +156 %, 2024 +121 %, 2025 -6,3 %, 2026 YTD -31 %. ETH: 2018 -82 %, 2020 +475 %, 2021 +399 %, 2022 -68 %, 2023 +91 %, 2024 +46 %, 2025 -11 %, 2026 YTD -43 %.

### 2.6 Holdeperiode-statistikk BTC [V, men overlevelsesskjev]
P(tap): 1 mnd 43 %, 3 mnd 40 %, 1 år 28 % (verste -84 %), 2 år 18 %, 4 år 0 %. Skjev av BTCs historiske vekst; ikke bruk som fremtidsforventning.

### 2.7 Makro og likviditet [S, blogg-nivå]
Langsiktig korrelasjon BTC vs global likviditet ca. 0,94, men rullerende 12 mnd ca. 0,51; sammenhengen brøt etter okt 2025. 60-80 dagers M2-lead er kommentatorpåstand, ikke fagfellevurdert. Konklusjon: kontekst, ikke handelssignal.

---

## 3. Indikatorer: edge vs folklore

### 3.1 Trend (prisbasert) er den eneste med dokumentert nytte, og nytten er drawdown-reduksjon
Backtest-tabell (daglige close, signal t gir posisjon t+1, 0,25 % per enhet omsetning (om lag en tredjedel av Firis 0,70 % per side, så tabellen er optimistisk for Firi), oppvarming ca. 370 d, BTC fra ca. 2014, ETH fra ca. 2016) [V, EMPIRICAL, in-sample]:

BTC: Buy&hold CAGR 38,5 %, vol 67 %, Sharpe 0,82, MDD -84 %. SMA50 56,7 % / Sharpe 1,20 / MDD -64 % / 9,2 handler/år. SMA100 51 % / -64,5 %. SMA200 41,7 % / 0,94 / -68 % / 3,3 handler/år. SMA200 med 5 % hysterese 43,7 % / -67,6 % / 1,2 handler/år. Kryss 50/200 31,8 % / -73 %. Donchian 50/20 46 % / Sharpe 1,15 / MDD -55 %. Donchian 100/50 39,5 % / MDD -51 %. SMA200 + 40 % vol-target: CAGR 31,5 %, vol 32 %, MDD -47,5 %.
ETH: B&H CAGR 62 %, MDD -94 %. SMA50 100 % / 1,37 / -63 %. SMA200 85 % / -79 %. Donchian 50/20 82 % / 1,30 / -65,5 %. SMA200 + vol-target: CAGR 44 %, Sharpe 1,25, MDD -36 %, Calmar 1,22.

Regimeoppdeling BTC (kumulativ i perioden, B&H / SMA200 / Donchian100/50): 2018-bear -74 / -55 / -23 %. 2021-11 til 2022 -75 / -33 / -20 %. 2025-10 til 2026-11 -52 / -19 / -17 %. Bull 2023-25: +655 / +246 / +88 %.
Korrigert sammendrag: reduksjon av bear-tap per regel er SMA200 ca. 26 % (2018), 55 % (2022), 63 % (2025-26); Donchian 100/50 ca. 69 / 73 / 67 %. Trege filtre (SMA200, 50/200) kan underbeskytte (2018: -55 %). Bull-fangst i logaritmiske termer er for SMA200 ca. 55-60 %, mindre dramatisk enn kumulative prosenter antyder; Donchian 100/50 sterkt varierende.

### 3.2 Hvor sterkt er beviset? Svakt på avkastning, rimelig på drawdown
- Blokk-bootstrap (sirkulær fast 30d-blokk, ikke "stasjonær"; 2000 trekk, 2015+): Sharpe(SMA200) minus Sharpe(B&H) = +0,13, 90 % KI [-0,18, +0,46], P(>0) = 75 %. Ikke signifikant.
- Etter 2018/2020/2024 er CAGR-fordelen borte: fra 2020 SMA200 31 % vs B&H 36 % (MDD -63 vs -77 %); fra 2024 14 % vs 13 % (MDD -33 vs -53 %). Avkastningsforbedring er konsentrert i 2013-17-æraen. Funnet er drawdown-reduksjon, basert på 3-4 bear-episoder (MDD er én ekstremverdi uten KI).
- Alle rangeringer er in-sample, utvalgt blant ca. 15 varianter (selection bias, ingen korreksjon), dominert av 2014-17. "Beste" regler (SMA50, Donchian 50/20) er ikke bootstrappet. SMA100 til 200 gir omtrent samme resultat på BTC, men ikke for ETH (plateau-krav svikter).
- Tilleggsfunn: BTC over 200d SMA har annualisert logavkastning +77 % vs -5 % under (2015+), men gapet krymper til +44 % vs +13 % for 2023+. Variance ratio VR(30d)=1,30 og VR(90d)=1,60 (2013+), men 1,11 og 1,34 for 2018+ og ca. 1,1 for 2023+. 90d momentum mot neste 30d avkastning: korrelasjon bare +0,05 til +0,09. Momentum finnes på uke-til-måned-horisont, men er svakt og avtagende.
- Kostnadsfølsomhet (BTC SMA200, 2015+ CAGR): 0 % avgift 58,8 %, 0,25 % 56,4 %, 0,5 % 54,1 %, 1 % 49,5 %, 2 % 40,6 % per enhet omsetning.

### 3.3 On-chain og derivater: honest prior er ingen robust timing-edge
- 141-variabel prediktivitetsscreening for BTC (2014-2025) [S, videreformidlet]: 67 med in-sample verdi, 29 med out-of-sample gevinst på noe horisont, bare 4 slo benchmark.
- MVRV/NUPL: eneste sammenligning (Grobys) har ca. 3 handler per spesifikasjon og ingen ren OOS-splitt; sykluslignende anekdote. Realized cap er et lagret prisgjennomsnitt, så MVRV er mekanisk prisavledet. MVRV-Z må beregnes med ekspanderende vindu (std over full historie gir look-ahead).
- SOPR: ingen OOS-studie funnet, behandles som folklore til testet [U].
- Børs-netflow: én studie (arXiv 2411.06327) finner prediksjon bare på 4-timershorisont; irrelevant for lavfrekvent bot.
- Funding/OI/basis: blandet. Funding signifikant før 2024 (t=-2,04), ikke etter (t=0,69), konsentrert i haler [S]. Basis komprimert fra 20-40 % annualisert tidlig 2024 til ca. 3-5 % i 2026 [S]. Bare ca. 40 % av topp-funding-arb var lønnsomme etter kost [S]. Data gjelder venues norske kunder ikke kan handle på.
- Fear & Greed: Granger-test 2018-2025 viser at indeksen ikke forårsaker avkastning; avkastning forårsaker indeksen. Ekstrem frykt gir ikke pålitelig beste rebound. Lagging, prisdrevet; mulig nytte for volatilitetsforventning.
- Opsjonsskew/IV: ingen brukbar evidens funnet [U].
- Konklusjon: prisavledede indikatorer (MVRV, F&G, SOPR) gir lite utover trend. Bruk eventuelt kun som vetoer/størrelsesreduksjon, aldri som inngangstriggere.

### 3.4 Statistiske feller (egne simuleringer, syntetiske)
- Overlappende 90d-fremtidsavkastning og persistent signal (AR 0,98): naiv t>2 forkaster en sann null 76 % av gangene (empirisk 95 %-grense for |t| ca. 15). Korrigert: med Newey-West (lag ≥ horisont) faller forkastelsesraten til ca. 12 % (fortsatt over 5 %) og kritisk |t| er ca. 2,3. Budskapet er å bruke HAC eller blokk-bootstrap, ikke at 15 er en generell terskel. Effektivt N ≈ T/h (ca. 32 uavhengige 90d-observasjoner på 8 år) er en tommelfingerregel.
- Data-mining: forventet beste in-sample long/flat Sharpe fra rene støysignaler er ca. 0,2-0,3 (K=1), 0,8-0,9 (K=10), 1,0-1,1 (K=50) (større MC-kjøring; opprinnelige to-desimaltall var støyete). Simuleringen har positiv drift (ca. 29 %/år), så K=1-verdien er delvis drift. Poenget står: en Sharpe nær 1 fra et sveip over ca. 50 varianter er hva støy produserer. Bailey-LdP-formelen (uavhengige forsøk, gaussisk, 3 år) gir forventet maks-Sharpe 0,91 (N=10), 1,39 (N=72), 1,76 (N=500), 2,13 (N=5000); effektivt N er lavere for korrelerte grid, mens fete haler øker Sharpe-variansen, så tabellen er en grov veileder [H].

---

## 4. Feilcaser og ingeniørlærdom

### 4.1 Case-oversikt
- Knight Capital (1. aug 2012): ny kode på bare 7 av 8 servere, gjenbrukt flagg aktiverte utdatert "Power Peg"-kode på den 8. Tap ca. 440 mill USD (8-K), ca. 461 mill senere, på ca. 45 min [S, SEC-8-K]. Rotårsaker: manuell delvis utrulling, død kode i prod, flaggbruk på nytt, ingen automatisk kill switch/posisjonstak, ignorerte varsler. Datoene for død kode (2003 vs 2005) er trolig to ulike hendelser (siste bruk vs senere kodeendring), ikke nødvendigvis motstrid; SEC-ordren er ikke lest [U].
- 3AC: utlånere ga ca. 3,5 mrd USD (beløp utlånt, ikke tap); Teneo desember 2023: 154 krav på 3,4 mrd mot eiendeler ca. 1,16 mrd [S]. Årsak: belåning pluss konsentrerte korrelerte veddemål (Luna/GBTC), marginkall, tapt motpartstillit. Luna-eksponering omstridt (200 vs ca. 560 mill). Flere kilder er lavautoritets SEO-sider.
- Terra/UST (mai 2022): algoritmisk peg uten hard sikkerhet, subsidiert Anchor-rente, refleksiv dødsspiral; 80 394 BTC i reserver stoppet den ikke. Tap ca. 45-60 mrd USD (kildene spriker) [S].
- Bybit (feb 2025): ca. 1,5 mrd USD stjålet av Lazarus (FBI-attribusjon) via kompromittert Safe{Wallet}-utviklermaskin og ondsinnet JS som skjulte transaksjonen for signererne. Forsyningskjede- og signeringsgrensesnitt-feil, ikke balansefeil [S].
- FTX/Alameda og Mt. Gox: ikke researchet i denne runden. Ingen kildebelagte tall; kun generell kunnskap (blanding av kundemidler; ca. 850k BTC tapt 2014), la være å sitere som fakta uten oppfølging. En påstått 6,3 mrd USD Binance-hack okt 2026 kommer fra én lavautoritets kilde og skal ikke brukes [U].
- Grid-bot: short-volatilitet/short-gamma; akkumulerer beholdning mot fallende pris. Ingen grid-post-mortem funnet; dette er ingeniørslutning. Korrigert: en fullt lastet long spot-grid taper omtrent (snittinngang − pris)/snittinngang ved nedre grense, delvis motvirket av realisert svingningsgevinst; tapet er begrenset til -100 %, ikke "ubegrenset".

### 4.2 Overfitting
Forsvar: Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014) og PBO via CSCV (2017). Naboparametre er korrelerte, så et grid på 72 varianter oppfører seg som færre uavhengige forsøk. Et vectorbt-eksempel fant at søk på blandede priser ga bedre resultat 15 % av gangene [S]. Negativ skjevhet og fete haler (trend, grid) øker Sharpe-estimatets varians.

### 4.3 Matematikk for risiko og størrelse
- Gjenvinning etter drawdown d: R = 1/(1−d) − 1. -20 % krever +25 %, -33 % +49 %, -50 % +100 %, -70 % +233 %, -80 % +400 %, -90 % +900 %. Drawdown-kontroll veier tyngre enn avkastningsfangst.
- Vol-drag: g ≈ μ − σ²/2. Tilnærmingen er dårlig i data med tidlige glitcher (BTC 2013+: geo ca. 61 % vs faktisk 83 %); fungerer greit post-2018 (geo ca. 17 % vs faktisk 18 %).
- Kelly f* = μ/σ² (PROOF, lognormal GBM, iid, kjent μ og σ, kontinuerlig/daglig rebalansering, null kost, r=0): BTC 2018+ ca. 0,91, 2021+ ca. 0,89, ETH 2018+ ca. 0,64 (EMPIRICAL, historiske tall). 2023+ gir 2,06 (bull-overfit). Estimatfeilen er stor (SE på årlig snitt ca. 21 prosentpoeng), så f* har KI ca. 0,3-1,5. Fete haler og vol-klynging gjør sann optimal andel trolig lavere (ASSUMPTION). f* > 1 betyr gearing, som ikke passer spot. Over-betting 2x Kelly gir null vekst (PROOF: g(2f*)=0; μ=15 %, σ=60 %: full-Kelly-andel 0,42). Vekst som andel av maks er c(2-c): halv Kelly 75 %, kvart Kelly 43,75 % (PROOF, uten estimeringsfeil). Bruk kvart til halv Kelly som risikotak, ikke som optimum [H]. Hvilken brøkdel som er best under estimeringsfeil avhenger av ukjent sann μ og T (se matematikk-kunnskapsbasen 1.4); kvart og halv er omtrent like ved μ=0,20 og 4 års data. Illustrativ naiv Kelly μ=50 %/σ=60 % gir 1,39.
- Monte Carlo (t3, σ 3,5 %/dag, μ 0,05 %/dag, 20k stier, 3 år; modell-EMPIRICAL, ASSUMPTION: iid, null kost, ingen skatt): eksponering 25 % gir median sluttverdi 1,11 og P(DD>50 %) 1,3 %; 50 % gir 1,13 og 33,5 %; 100 % gir 0,93, 92 % og median MDD 73 %. Tolkning: dette er hva inputene impliserer (vol-drag 0,061 %/dag overstiger μ, Kelly-andel ca. 0,4), ikke empirisk funn. σ 3,5 %/dag (ca. 67 %/år) er pessimistisk for BTC. Ingen vol-klynging, ingen trendfilter, daglige close. 2x-raden er artefakt (klipping gir negativ egenkapital uten likvidasjonsmodell) og skal ikke brukes.
- Diversifisering: vol-forhold for N=5 likevektede: rho 0,9 gir 0,96; 0,6 gir 0,82; 0,3 gir 0,66; 0 gir 0,45. Krypto-rho ligger rundt 0,6-0,9, så fem mynter gir bare ca. 4-18 % volreduksjon.
- Uten gearing fjernes tvangslikvidasjon og negativ egenkapital, men ikke drawdown, motpart, forvaring eller API-risiko (spot kan fortsatt gå mot null).

### 4.4 Ingeniørlærdommer
Kill switch utenfor strategiprosessen; harde pre-trade-grenser; atomisk versjonert utrulling og ingen gjenbruk av flagg; fjern død kode; oppstartsselvtest; canary med liten størrelse; idempotent ordrehåndtering og avstemming; ingen blind retry av ordre etter timeout; antagelse om at børs-API svikter når volatiliteten topper; fallback til enkel trendregel ved manglende data.

---

## 5. Børsfakta

### 5.1 Firi (primærkilde: OpenAPI-spec og live API 2026-11-27) [V]
- Base: https://api.firi.com/. Offentlige endepunkter uten auth: GET /time (epoke-sekunder), /v2/markets, /v2/markets/{market}, /ticker, /v2/markets/tickers, /depth, /history.
- Private: /v2/orders (GET/POST/DELETE), /v2/orders/{market}, historikk, /v2/order/{id}, /v2/balances, /v2/history/transactions og /orders, innskuddshistorikk og adresser. Ingen endepunkt for opprettelse av uttak i spec.
- Auth: enten statisk nøkkel (header firi-access-key), eller HMAC: headers firi-access-key, firi-user-clientid, firi-user-signature, og query-parametre timestamp og validity. Signatur = hex HMAC-SHA256(secret, JSON-streng av {timestamp, validity, ...ordrefelter}), alle verdier som strenger, byte-identisk med det som sendes. Validity 1000 = 1 s. Dokumenterte feil: ApiKeyNotFound, Expired Signature, Invalid Signature, SecurityLevelTooLow. JSON-formatering (mellomrom) er uklar; dokumentets Kotlin-eksempel har mellomrom, så test mot serveren [U]. Plassering av timestamp/validity for POST er bare delvis tydelig.
- Ordre: POST /v2/orders {market, type, price, amount}; kun "bid" og "ask" støttes, altså kun limit-ordre. Ingen dokumentert market-ordre, post-only, IOC/FOK, stop eller time-in-force. Respons 201 {id}.
- Ratebegrensninger, 429-dokumentasjon og WebSocket er ikke i spec [U]. Uoffisiell firipy bruker 1 s mellom kall (sekundær).
- Markeder med aktivitet: ADANOK, XRPNOK, ETHNOK, SOLNOK, BTCNOK, USDCNOK. LTCNOK og DOTNOK har tomme bøker.
- Live bid/ask (øyeblikksbilde, kan variere): BTCNOK 586 060 / 604 999,99, 24t-volum bare ca. 0,28 BTC. Spread vs mid: BTC 3,18 %, ETH 7,74 %, XRP 3,84 %, ADA 6,23 %, SOL 4,02 %, USDC 5,48 %.
- Eksakt taker-rundtur = 1 − (bid/ask)·(1−fee)². Med 0,7 % fee: BTC 4,48 %, ETH 8,74 %, XRP 5,11 %, ADA 7,35 %, SOL 5,28 %, USDC 6,65 %. (Lineær formel 2·fee + spread/mid overvurderer litt, f.eks. BTC 4,6 %.)
- **Avgifter** (firi.com/no/priser, hentet 2026-11-27, siden oppgir sist oppdatert 1. okt 2026) [V, EMPIRICAL]: ett flatt gebyr "Handel (kjøp og salg)" på **0,70 %**, ingen maker/taker-skille og ingen volumtrapp på siden. Vi behandler 0,70 % som både maker og taker (ASSUMPTION inntil et ekte fyll er sjekket; API-et har `isMaker` i handelshistorikk, men det krever autentisert konto, ikke gjort). Rundtur i gebyr: 1,4 %. Vipps/kort/Apple Pay 3,9 % innskudd/kjøp pluss 0,7 % handel; direktekjøp har 1-3 % påslag; markedsordre-pris kan avvike "opptil 3 %". NOK-innskudd via bank/Open Banking gratis; NOK-uttak 69 NOK (min. 70); uttaksgrense 300 000 NOK/24t; krypto-innskudd gratis; krypto-uttaksgebyrer BTC 0,0001, ETH 0,0025, SOL 0,05, XLM 30.
- **Kostnadskomponenter, holdt adskilt** (ASSUMPTION der ikke målt): (1) maker-gebyr 0,70 %; (2) taker-gebyr 0,70 %; (3) spread: 3-8 % i ett snapshot (n=1, tynne bøker, tidsfordeling ukjent, krever logger over mange dager); (4) slippage/markedspåvirkning: ukjent, beste BTC-bid var 0,001 BTC dyp; (5) FX: ingen på Firi, men NOK-EUR på Kraken (ikke målt); (6) annet: kortgebyr, uttaksgebyr, ikke-fyll (se 6.3). Firi-gebyret på 0,70 % er derfor bare én av komponentene og ikke den dominerende.
- Regulatorisk [S]: Firi AS rapportert MiCA CASP-godkjent 22. mai 2026; ikke bekreftet i Finanstilsynets register.

### 5.2 Kraken
- **Avgifter (kraken.com/pro/fees, hentet 2026-11-27) [V, EMPIRICAL]:** spot, 30d volum, maker/taker: $0+ 0,40/0,80 %; $2,5K+ 0,30/0,60; **$10K+ 0,22/0,38**; $25K+ 0,20/0,35; $50K+ 0,15/0,30; $100K+ 0,12/0,25; $250K+ 0,10/0,22; $500K+ 0,08/0,20; $1M+ 0,06/0,18. Markedsordre betaler alltid taker; ikke-fylte kansellerte ordrer koster ingenting. Retail-bot starter på 0,40/0,80 % og når 0,22/0,38 % først ved $10k 30d-volum. Tidligere motstridende tall (0,25/0,40, 0,16/0,26, "juli 2026-reprising") er ikke bekreftet av offisiell side og er trukket tilbake. Instant Buy/Sell 1 % pluss spread. Break-even rundtur (PROOF): starter maker/maker 0,805 %, taker/taker 1,619 %; $10k-nivå 0,441 % / 0,764 %.
- API: REST-teller per nøkkel, Starter maks 15 og -0,33/s; Intermediate 20 og -0,5/s; Pro 20 og -1/s (ledger/historikk koster 2, andre 1). AddOrder/CancelOrder har egen begrenser (verdier ikke hentet). Offentlig markedsdata uten nøkkel.
- NOK er ikke i Krakens bank-finansieringsvalutaer (USD, EUR, CAD, GBP, AUD, BRL, ARS, COP, MXN, CHF, PLN) [V]; finansiering er trolig EUR via SEPA, så NOK-EUR-konvertering kommer som ekstra kostnad (størrelse ikke målt, SEPA-gebyr ikke funnet). En tredjepartsside som hevdet NOK-støtte og 0,16/0,26 % er upålitelig.
- Kraken har MiCA-lisens fra Central Bank of Ireland (juni 2025) og skal betjene alle 30 EØS-land via MiCA-enheten; Norge er ikke navngitt eksplisitt i kildene jeg fant (kun sammendrag, bloggteksten ikke åpnet) [S/U]. Norsk støtte finnes på support.kraken.com/no. Norge-onboarding og -finansiering må bekreftes. BNB ikke på Kraken.
- Kraken OHLC-API fungerer offentlig og ga datagrunnlaget for kapittel 1.

### 5.3 Binance
Sekundærkilde (26. juni 2026): Binance stopper betjening av EU/EØS inkl. Norge fra 1. juli 2026 (ingen nye spot-ordre/innskudd; uttak åpne); annen tracker sier kontolukking 31. des 2026. Ikke bekreftet fra primærkilde; datoer motstridende. Behandle som utilgjengelig/upålitelig for norsk bruker.

### 5.4 Norsk skatt (primærkilde: Skatteetaten, Skatte-ABC V-13, hentet 2026-11-27) [V]

- **Sats og tap:** 22 % på inntekt fra virtuelle eiendeler (2026); tap ved realisasjon er fradragsberettiget til samme sats (sktl. 6-2, V-13-3.4.1). Ingen 1,72-oppjustering (gjelder aksjer).
- **Ikke FIFO/FIFU.** V-13-3.4.5: skattyter må selv avgjøre hvilket objekt som er solgt; "det er ikke noe krav om at det objektet som er kjøpt først må selges først. Det gjelder altså ikke noe FIFU-prinsipp." Lot-valg (spesifikk identifikasjon) er tillatt, men må kunne dokumenteres, så boten må føre per-lot-kostnadsbasis. Om gjennomsnittsmetode godtas er ikke angitt i det som er lest [U]. (Tidligere påstand om at FIFO er påkrevd er trukket tilbake.)
- **Verdsettelse:** gevinst/tap = utgangsverdi - inngangsverdi; handelsgebyrer legges til inngangsverdi og trekkes fra utgangsverdi (V-13-3.1.3, 3.3, 3.4.4).
- **Realisasjon:** krypto-til-krypto, konvertering, betaling for varer, bridging/wrapping og pool-innskudd er realisasjon. Staking/mining er kapitalinntekt til markedsverdi ved mottak (blir inngangsverdi).
- **Valuta:** sammenslåingsprinsippet (V-13-3.4.6): kursendring inngår i NOK-resultatet; kurskilde per dato er ikke angitt [U].
- **Formuesskatt:** beholdning teller til omsetningsverdi per 1. januar året etter inntektsåret; egen verdsettelse; sats/bunnfradrag ikke verifisert [U].
- **Virksomhetsrisiko:** hyppig systematisk korttidshandel kan regnes som virksomhet (V-13-3.5.1). Høyfrekvent bot har reell risiko; rådfør revisor. Lav omløpshastighet reduserer både skatt, bokføringsbyrde og denne risikoen.
- **Uverifisert:** tapsframføring for privatperson og innen-års-motregning (kun fradragsrett bekreftet), crypto-spesifikk wash-sale og generell omgåelsesregel (sktl. 13-3, T-10) for salg og gjenkjøp ved årsskifte, og kurskilde. Bygg ikke på tax-loss harvesting. Konkurstap fradragsberettiget først når endelig bekreftet (V-13-3.4.8), så børs-svikt gir ikke umiddelbart fradrag.
- **Modellkrav for backtest (se matematikk-kunnskapsbasen 2.4):** skatt per inntektsår på netto resultat inkl. realiserte tap, utsettelse (buy-and-hold betaler først ved salg), og latent skatt ved testens slutt; rapporter netto-CAGR både etter betalt skatt og etter betalt + latent skatt, for strategi og referanse på samme basis. Stablecoin som flat tilstand har depeg- og utstederrisiko (UST-lærdom).


---

## 6. Implikasjoner for botdesign

Tall merket [H] er designvalg som skal tunes, ikke utledede resultater.

### 6.1 Kjernelogikk
1. Long/flat trendfilter med formål drawdown-kontroll, ikke alfa. Ikke forvent å slå buy&hold på avkastning i bull-tunge vinduer (bootstrap-KI inkluderer 0).
2. Foretrukket: raskere, asymmetrisk exit (Donchian inngang 50-100d-høy, exit 20-50d-lav, eller SMA50-100 med hysterese). I bears begrenset disse tapet til -17 % til -23 % mot -33 til -55 % for SMA200 og 50/200. Unngå 50/200-kryss. Vurder ensemble av ca. tre signaler (f.eks. SMA100, Donchian 50/20, TSMOM 90d) med eksponering 0 / 0,33 / 0,67 / 1 for lavere parameterrisiko. Merk at "raskere er bedre" er in-sample-rangering (selection bias).
3. Hysterese 3-5 % eller 2-dagers bekreftelse. Tak ca. 2-6 regimeskift per år, minimumsholdetid [H].
4. Vol-targeting oppå (mål ca. 35-45 % annualisert, tak 1,0 for spot) [H]: ETH MDD -79 % til -36 %, BTC -68 % til -47,5 % (koster ca. 10 prosentpoeng CAGR). Re-estimer vol-mål per regime siden realisert vol har falt strukturelt (ca. 75 % til ca. 45 %).
5. Nåværende regime (nov 2026): BTC og ETH under SMA200, hawkish Fed, ETF-utstrømning. Alle trendfiltre ville være flate. Bot skal stå flat og ikke forsøke å fange bunnen; re-entry kun på signal, og aksepter å gå glipp av de første 20-40 % av en rebound.
6. Fireårssyklus: ikke hardkode som signal (n=3, dempet amplitude). Maksimalt mykt risikooverlegg, aldri overstyring av trendfilter.
7. Makro/Fed/likviditet: kontekst. Billig bruk: reduser vol-mål 25-50 % når Fed hever og pris er under SMA200 [H].

### 6.2 Univers og allokasjon
- Betrakt majors som én risikofaktor. Alts bare long når BTC-trend er opp og dominans faller; med altseason-indeks under 50 og dominans ca. 58-61 %, default BTC-tung allokasjon og flat som standard.
- BTC kjerne, ETH liten satellitt (vol 1,3-1,5x, drawdown opptil -94 %), XRP liten og eventdrevet, unngå BNB. Størrelse etter vol (w = σ_mål/σ_aktiv), ikke likevekt.
- Størrelsestak: kvart til halv Kelly som risikotak (ca. 35-50 % av risikokapital per eiendel i trend) [H]; samlet krypto-eksponering begrenset til hva brukeren tåler å tape 60-70 % på (filtrerte strategier hadde fortsatt -50 til -65 % MDD).

### 6.3 Kostnad og utførelse (Firi-realiteter)
- Firi: kun limit-ordre (bid/ask med pris og beløp som strenger). "Markedsordre" emuleres ved aggressiv pris og er da taker. Antatt gebyr 0,70 % per side, maker og taker (5.1; ASSUMPTION for maker/taker-splitt).
- Taker-rundtur er ca. 4,5 % på BTCNOK (5-9 % på øvrige par) på øyeblikksbildet (EMPIRICAL, n=1). Regelen "forventet edge per handel ≥ 3x rundturkost" [H] betyr dermed ca. 13 %+ per handel på Firi for taker-flyt, så en taker-strategi på Firi kan ikke bli lønnsom ved noen plausibel edge; en levedyktig tilnærming må være maker-only med hvilende limit-ordre innenfor spreaden. Det har egen risiko: limit-ordre **fylles ikke alltid** (tapt trend-inngang, opportunity cost) og fylles gjerne når kursen går mot oss (adverse selection); Firi har ingen dokumentert post-only. Fyllrate og ikke-fyll-kost må måles før noen break-even-regnestykke stoles på. Lav omløpshastighet er et designmål: ca. 1-4 rundturer/år er en tommelfingerregel (ASSUMPTION) som følger av `0,25*G/c` med antatt brutto edge G = 10-20 % og kost 1,4-1,7 %, ikke et resultat; unngå SMA50-lignende 9 handler/år på Firi med mindre netto edge er verifisert etter avgift, spread og skatt.
- Handlbart univers: BTCNOK, ETHNOK, SOLNOK, XRPNOK, ADANOK, USDCNOK; ekskluder LTCNOK og DOTNOK. BTC-volum ca. 0,28 BTC/døgn betyr at størrelse må være liten og slicet; sjekk /depth før dimensjonering. Hvis ordrer er over ca. 0,1 % av synlig 1 %-dybde [H], reduser.
- Kraken som valgfri andre venue for likviditet/prissjekk (EUR-finansiering og NOK-EUR-konvertering ikke målt; avgift 0,40/0,80 % starter, 0,22/0,38 % ved $10k 30d, 5.2). Bruk offentlig Kraken-API som referansepris. Hold børslaget abstrakt; bygg ikke på Binance.
- Bruk post-only/passive ordrer der signalet ikke haster der børsen støtter det (Firi dokumenterer ikke post-only).
- Spread/volumfilter: ingen kjøp ved candle-bevegelse over ca. 5 % per time eller spread over 3x rullerende median [H]; ingen stop-market inn i tynne bøker, bruk trinnvise limit-exits; ikke jag kaskadebunnen, vent på stabilisering. Unngå helgenetter og lavlikvide timer (UTC-vinduer avhenger av par) [H].

### 6.4 Valgfrie eksterne filtre (read-only, kun risikoreduksjon)
Ekstrem positiv funding + rekord-OI = reduser long-eksponering; MVRV-Z (ekspanderende vindu) høyt = tak på størrelse; F&G aldri som kontrarian kjøpssignal. Datagrunnlaget er ofte betalt/forsinket og for venues brukeren ikke handler på, så boten må falle trygt tilbake til ren trendregel ved manglende data.

### 6.5 Drift og sikkerhet
- Kill switch i separat watchdog-prosess (drawdown-grense, ordrerate, posisjonsavvik, gjentatte API-feil, utdaterte data). Strategien kan ikke slå av sin egen kill switch.
- Pre-trade-kontroller: maks ordre, maks eksponering (ingen gearing), maks ordre/minutt, maks daglig omsetning, pris-kollar mot referanse.
- Idempotens: klient-ordre-ID der mulig, avstem saldo og åpne ordrer mot lokal tilstand hver syklus, halt ved avvik. Aldri blind retry av POST /v2/orders (sjekk aktive ordrer først, ordren kan være fylt).
- Firi-auth: strengverdier, fast nøkkelrekkefølge, signer nøyaktig det som sendes, synk klokke via GET /time, test serialiseringen mot serveren. Nøkkel med minimalt sikkerhetsnivå, kun handel, ingen uttak, IP-allowlist, hemmeligheter utenfor repo.
- Rate limit er udokumentert: maks ca. 1 forespørsel/sekund, eksponentiell backoff på 429, REST-polling (ingen dokumentert WebSocket). Lavfrekvent daglig/ukentlig beslutningsloop unngår det meste.
- Utrulling: én atomisk versjon, ingen gjenbruk av flagg, versjonshash-sjekk ved oppstart, dry-run etter hver endring, canary med liten størrelse.
- Forvaring: kun arbeidssaldo på Firi/Kraken, 2FA/maskinvarenøkkel, uttaksadresse-hvitliste, langsiktig beholdning i selvforvaring, helst fordelt på to venues.
- Grid-boter: unngå i trend/krasj; om brukt, hard nedre grense med stopp og tak på kapital.

### 6.6 Validering
- Walk-forward per regime (2014-16, 2017, 2018, 2019, 2020-21, 2022, 2023-25, 2025-26); rapporter MDD, tid til gjenvinning, handler/år. Krev redusert MDD i minst 3 av 4 store bears. Sammenlign mot 50/50 månedlig rebalansert BTC/cash.
- Fiks indikator, terskel og antall parametre før testing; logg antall forsøk; rapporter Deflated Sharpe og PBO; HAC eller blokk-bootstrap-inferens; krev parameter-plateau, ikke topper; få parametre. Gi hovedvekt til 2018+/2020+-delutvalg og til MDD-reduksjon, ikke CAGR/Sharpe. Haircut backtest-Sharpe med minst 50 % ved live-prognose (tommelfingerregel [H]); forvent dårligere live enn backtest.
- Backtester bør bruke børsdata (Kraken/Firi) med avgift, spread, slippage, ikke-fyll og skatt etter 5.4 (per inntektsår, utsettelse, latent skatt ved slutt), ikke CoinMetrics-referansepris. Husk at 2-års Kraken-vinduet (Sharpe-SE ca. 0,7; ett bearish regime) ikke viser edge: trend long/flat netto 40 bp/switch ga Sharpe BTC 0,04, ETH 0,43, SOL -0,11, XRP -0,46 mot B&H -0,6 til -0,8; 20-28 posisjonsskifter (ca. 10-14 rundturer), første 99 dager flate, ETH/SOL/XRP valgt i etterkant (overlevelsesskjevhet). Illustrasjon, ikke bevis. Datalengde for å bekrefte en Sharpe på 0,5 er ca. 11 år (50 % styrke, ensidig 5 %, iid) til ca. 25 år (80 % styrke); se matematikk-kunnskapsbasen 3.2.
- Forhåndsforpliktet degraderingsregel (f.eks. pause hvis live drawdown > 1,5x backtest-maks-drawdown [H]) i stedet for å tweake parametre live.

### 6.7 Åpne oppfølgingspunkter
Verifiser faktisk Firi maker/taker-fyll (isMaker) og per-par-spread/dybde over mange dager via logger; mål ADV og dybde; Firi rate limits og ordretyper; Kraken-spread, NOK-EUR-FX og Norge-onboarding; MiCA-status i Finanstilsynets register; skattepunktene merket uverifisert i 5.4 (tapsframføring, omgåelse, kurskilde, formuesskatt); FTX/Mt. Gox-research; Knight SEC-ordren; primærkilder for 2026-makro/ETF-påstander.


---

## 7. Datatilgjengelighet for hypotesetesting (probe 2026-11-27, kun offentlige endepunkter) [V, EMPIRICAL]

Kun tilgjengelighet er testet; ingen ytelsespåstander. Lisenser/vilkår er ikke lest (ASSUMPTION).
- **Blokkert fra sandkassen:** api.binance.com og fapi.binance.com (HTTP 451), api.bybit.com (403). Binance nås bare via det statiske arkivet data.binance.vision. Coinglass krever nøkkel (ikke brukt).
- **Pris/OHLC:** Binance-arkivet (spot 1m/1h fra 2017-08, USD-M futures fra 2019-12/2020-01); Bitstamp daglig fra 2011-09; CoinMetrics community (daglig, ca. 6400 aktiva, BTC PriceUSD fra 2010-07, 26 community-metrikker; revidert vintage, så look-ahead-fare, lag minst 1 dag); Kraken OHLC gir bare siste 720 barer, dyp historikk må bygges fra Trades-endepunktet (BTC fra 2017-07); OKX daglig fra ca. 2018-06; Coinbase maks 350 candles per kall.
- **Derivater:** Binance fundingRate fra 2020-01, metrics (OI, long/short-ratio) fra 2020-09, premiumIndex fra 2020-01; Deribit funding fra 2019-04; Hyperliquid fra 2023-11. Opsjoner: BVOLIndex fra 2023-06.
- **Sentiment:** Fear & Greed fra 2018-02 (BTC-indeks, metodikk revidert).
- **Mangler/delvis:** ekte L2-orderbokhistorikk finnes ikke gratis; kun bookDepth-bånd (2023-01+) og bookTicker (2023-05 til 2024-04). Likvidasjoner: kun CM BTCUSD_PERP-snapshots (2023-06 til 2024-10). Bybit og aggregert likvidasjonshistorikk er blokkert.
- **Statistisk forbehold:** krypto siden 2017 har få uavhengige regimer (2018-krasj, 2020-21 bull, 2022 bear, 2024+), så timing/minutt-data multipliserer observasjoner, ikke regimer. Survivorship: arkivene dekker i hovedsak eksisterende symboler (kun BTCUSDT sjekket).
