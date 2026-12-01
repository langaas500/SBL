# DSR-masseundersøkelse: 87 838 konfigurasjoner, null finalister

Dato: 2026-12-01. Kjøring: `MASTER_search` (prereg sha256 `6fb8bf5d...5bc`, uendret siden første registrering). Rådata: `experiments/results/MASTER_search.md` og `.json`. Skeptikernes skript: `experiments/skeptic/`.

Merking: **[PROOF]** = matematisk/definisjonsmessig, **[EMPIRICAL]** = målt på én historisk bane, **[ASSUMPTION]** = antakelse.

Forbehold: Forskning, ikke finansiell rådgivning. Du kan tape hele innsatsen.

---

## 1. Konklusjon

**Ingen strategi overlever.** Den forhåndsdeklarerte beslutningsregelen ga **null finalister**. Ingen konfigurasjon av 87 838 nådde DSR > 0,95. Både White RC (p = 0,575) og Hansen SPA (p = 0,508) er langt fra 0,05. TEST-perioden (2024-01-01 og utover) ble **ikke åpnet**, og ingen TEST-lås er registrert for denne kjøringen. [EMPIRICAL]

Tre uavhengige skeptikere (statistisk metode, lekkasje/data, kostnad/skatt/realisme) fant ingen feil som endrer konklusjonen (`errors_that_change_conclusion = false` for alle tre). Ingen amendering av beslutningsregelen er gjort, og forsøkstallet er uendret.

Dette er et gyldig nullresultat, ikke bevis for at ingen edge finnes. Regelen har lav styrke mot små effekter, og dataene er én historisk bane med to sykluser. Skeptikerne peker dessuten på at begrunnelsen "DSR = 0 overalt" er svakere enn rapporten først hevdet (se kapittel 6). Nullresultatet står på RC/SPA og bootstrap, ikke på DSR alene.

---

## 2. Hva ble undersøkt

Alle søkerader er hard-avkortet til <= 2023-12-31 (analysevindu 2018-01-01 til 2023-12-31, T = 2191 dager). Kostnad i søket: Firi 0,70 % per side pluss spread og slippage (totalt 0,90 % per side, `cre/costs.py`). Referanser: buy-and-hold, kontant, vol-matchet BTC buy-and-hold (Sharpe 0,62; BTC B&H Sharpe 0,63, CAGR 20,6 %, maks DD 81,2 %).

| familie | N konfig. | beste Sharpe | median Sharpe | slår vol-matchet B&H | PBO i familien |
|---|---|---|---|---|---|
| trend | 9 831 | 1,79 | 0,47 | 3 845 | 0,40 |
| momentum_vol | 9 072 | 1,46 | 0,54 | 3 542 | 0,70 |
| mean_reversion | 13 419 | 0,87 | -0,48 | 45 | 0,36 |
| vol_regime | 15 094 | 1,75 | 0,23 | 2 926 | 0,39 |
| derivs_signals | 8 720 | 1,43 | 0,10 | 1 199 | 0,33 |
| onchain_macro | 5 540 | 1,57 | 0,46 | 1 770 | 0,45 |
| cross_section | 12 000 | 1,54 | 0,35 | 3 121 | 0,41 |
| calendar_flow | 3 411 | 1,61 | -2,88 | 171 | 0,00 (degenerert) |
| ml_combo | 8 748 | 1,32 | -0,08 | 400 | 0,36 |
| allocation_overlays | 2 003 | 1,53 | 0,51 | 770 | 0,51 |
| **Sum** | **87 838** | **1,79** | | **17 789** | |

Hver evaluert konfigurasjon teller som forsøk. Ingen er droppet; 1 762 feilede konfigurasjoner (blant annet 1 022 i mean_reversion og 603 i ml_combo) ligger i matrisen. [EMPIRICAL]

**N og N_eff:**
- N_raw = 87 838. Etter fjerning av konstante og duplikate serier er det ca. 81 000 unike aktive serier (skeptiker). [EMPIRICAL]
- N_eff (ONC) falt tilbake til rå N (86 077): silhuett 0,145 er under regelens minimum 0,15. Dette er den deklarerte mekaniske oppførselen.
- N_eff (egenverdi, deltakelsesratio) = 10,9 som sensitivitet. Skeptikerne påpeker at dette tallet ikke er et gyldig forsøksantall: det teller en felles faktor som ett forsøk og undervurderer den idiosynkratiske søkingen.

---

## 3. Ærlig DSR, PBO, RC/SPA

**DSR (regelens versjon).** V (tverrsnittsvarians av Sharpe) = 0,0204 per dag. Forventet beste Sharpe under null: 11,90 (N_raw), 11,89 (N_eff ONC), 4,41 (N_eff 10,9), alle annualisert. Beste observerte er 1,79 (`trend:04278`). Alle DSR er praktisk talt 0; ingen konfigurasjon over 0,95. [PROOF under iid, EMPIRICAL på tall]

**Viktig forbehold (alle tre skeptikere):** Tallet 11,9 er et artefakt av V. V er blåst opp av kostnadsdominerte timesbaserte calendar_flow-konfigurasjoner (Sharpe ned til -83) og flate kolonner. MAD-robust V er ca. 20 ganger mindre (0,00102), og ren samplingsvarians er 1/(T-1) = 0,000457. Med V = 1/(T-1) og N_raw er E[max] = 1,78, nesten lik beste Sharpe 1,79, og DSR(beste) blir ca. 0,51, ikke 0,00. Med samplings-V og N_eff = 10,9 blir DSR(beste) 0,998 (skeptiker 1) eller 0,956 med trimmet V (skeptiker 2). Setningen i den opprinnelige rapporten om at konklusjonen er uavhengig av N_eff-metoden er derfor for sterk og er mykt omformulert her. Regelen ble ikke endret.

**RC og SPA** (stasjonær bootstrap, blokk 10, B = 2000, null: ingen konfigurasjon slår sin vol-matchede B&H): RC p = 0,575; SPA p = 0,361 / 0,508 / 0,589 (lav/konsistent/høy). Krav: begge < 0,05. Ikke oppfylt. [EMPIRICAL]

**Uavhengig bootstrap (skeptiker 1)**: felles blokk-bootstrap av demeanede avkastninger (H0: alle sanne SR = 0, kryss-korrelasjon bevart, 81 026 kolonner med >= 100 aktive dager). Null-maks Sharpe: snitt 2,02, q95 3,43; observert 1,79; **p = 0,54**. Bonferroni på beste (iid t = 4,38): p = 0,515. Tre uavhengige veier gir samme svar: ingen evidens for edge. [EMPIRICAL]

**PBO (CSCV, S = 16, 12 870 splitter).** Rapportert 0,385 (20 000 av 87 838 kolonner, subsample). Skeptikerens fullmatrise: **0,399**; subsample-spredning 0,30 til 0,39. Under 0,5, men ikke langt unna. IS-beste har gjennomsnittlig IS-Sharpe 2,2 til 2,3 mot OOS 0,2: kraftig utvalgsforfall, som i seg selv er tegn på overtilpasning. momentum_vol har familie-PBO 0,70 (feiler). [EMPIRICAL]

**Autokorrelasjon.** Beste konfigurasjon har lag-2 autokorrelasjon 0,12; Newey-West langtidsvarians er 1,42 ganger iid. Topp-10 t-verdi faller fra 4,1 til 4,4 (iid) til 3,5 til 3,8 (NW). PSR/DSR er derfor optimistiske, i retning av nullen. [EMPIRICAL]

---

## 4. Nullkalibrering

Nullstrategier med samme T (`MASTER_search.md`):
- iid uavhengig (N = 300): beste Sharpe snitt 1,15 mot teori 1,18. GARCH uavhengig: 1,15 mot 1,18. Formelen er kalibrert for uavhengige trekk med kjent V. [EMPIRICAL]
- iid-kloner (10 uavhengige blant 300): 0,87 mot teori 1,09 (konservativt). Faktor-korrelert (rho 0,3): 0,97 mot 0,99.
- Hele beslutningsregelen på ren støy (N = 200, 10 replikasjoner): familievis falsk-positiv-rate 0,00, snitt SPA p 0,65, snitt PBO 0,50.
- Innebygde nullfamilier (tilfeldig inngang, stokket label, tilfeldige features, tilfeldig score): beste Sharpe ligger under teoretisk E[max] (forhold 0,06 til 0,82). Ingen av dem nådde DSR > 0.

Skeptikerens innvending: kalibreringen bekrefter E[max]-formelen bare for uavhengige trekk med V = sann samplingsvarians, ikke for V estimert på tvers av heterogene konfigurasjoner, som er nettopp feilen som oppstod i hovedkjøringen. Nullkalibreringen gir altså en nedre grense for teorien, ikke en bekreftelse av V-valget.

---

## 5. De beste konfigurasjonene og hvorfor de ikke overlever

Topp 10 etter Sharpe er alle SOL (trend: Donchian, EWMAC, ATR-kanal; vol_regime: Keltner). `trend:04278` (Donchian, SOL, 1d): Sharpe 1,79 mot vol-matchet B&H 0,62. Etter familie: trend 1,79, vol_regime 1,75, calendar_flow 1,61 (`03293`), onchain_macro 1,57, cross_section 1,54, allocation_overlays 1,53.

Hvorfor de ikke er funn:

1. **Statistisk.** Sharpe 1,79 er omtrent det tilfeldig utvalg gir som maksimum blant ca. 88 000 konfigurasjoner (bootstrap-p 0,54). [EMPIRICAL]
2. **Eiendelsutvalg (ex post).** Alle topp-10 er SOL, den beste av 20 håndplukkede standardaktiva. Skeptikerens test på 343 aktiva i point-in-time-universet (inkl. 8 som døde i vinduet): samme trendregler gir median Sharpe 0,41 / 0,52 / 0,16 / 0,33 mot median buy-and-hold 0,43. SOL er maksimum av alle 343 for Donchian (1,56) og EWMAC (1,72). Bare 1 til 9 % av aktiva overstiger Sharpe 1. Kanten er SOLs 2020-21-beta, ikke signalet. [EMPIRICAL]
3. **Regimekonsentrasjon.** Topp-konfigurasjonene er flate 2018-19 (SOL finnes ikke) og har Sharpe ca. 2,6 til 3,0 i 2020-21 (BTC 1,59), men synker i 2022-23. Effektivt uavhengig vindu er ca. 1 460 dager, hovedsakelig 2020-21. Topp-10 dager står for 34 % av P&L. Spearman-rangkorrelasjon av Sharpe 2018-19 mot 2022-23 over alle konfigurasjoner er 0,39; de 100 beste fra 2018-19 har median 0,08 i 2022-23.
4. **SOL-prissplitsing.** Før Binance-notering 2020-08-11 stammer SOL-kurser fra CoinMetrics' referansepris (tynt, praktisk talt ikke handlebart). Ca. 22 % av `trend:04278`s kumulative P&L tjenes i 2020-04 til 2020-08-10. Uten dette faller Sharpe fra 1,79 til 1,55 (vol_regime:08780: 1,75 til 1,49). [EMPIRICAL]
5. **Forgreningsstier.** De 1 018 tidligere registerkjøringene (528 utforsking) og at familier og aktivaliste ble designet etter å ha sett tidligere resultater er ikke med i N. Reelt N er større, og straffen for multippel testing er undervurdert. [EMPIRICAL/ASSUMPTION]
6. **Ingen kostnadsforklaring.** Kostnadsmultiplikatorer (0,45 % til 2,7 % per side) endrer beste Sharpe bare mellom 1,75 og 1,80. Nullen skyldes ikke kostnader eller skatt.

Nabo-stabilitet er høy (median nabo-Sharpe 0,64 til 0,97, 85 til 100 % positive), men det speiler felles SOL-eksponering, ikke et uavhengig signal.

---

## 6. Skeptikernes funn

**Statistisk metode.** Reproduserte T, N, V, E[max], PBO og RC/SPA nøyaktig. Hovedfunn: V-artefakten (kapittel 3), at DSR-konklusjonen avhenger av N og V, at egenverdi-N_eff ikke er et gyldig forsøksantall, sparsomme kolonner (1 648 kolonner med < 30 aktive dager, 5 050 med < 100) som ikke følger normalfordelte Sharpe-antakelser, og at PBO, bootstrap og Bonferroni er den robuste evidensen. Anbefaling: oppgi bootstrap-p (0,54) og Bonferroni-p (0,52) sammen med RC/SPA som hovedevidens; karakteriser resultatet som lav styrke og grensetilfelle-null.

**Lekkasje og data.** 22 konfigurasjoner i 10 familier ble re-implementert uavhengig fra prereg-teksten og reproduserer lagrede avkastninger eksakt (maks differanse 2e-8; topp-Sharpe 1,7887 til 6 desimaler). ml_combo ble ikke bygget på nytt (bare enhetstester, 9 bestått). Trunkering og TEST-isolasjon holder; ingen TEST-lås registrert. Én ekstra dags utsettelse av 47 068 enkeltaktiva-konfigurasjoner endrer ikke Sharpe (median +0,005, rangkorrelasjon 0,93), så samme-close-utførelse driver ikke vinnerne. Funn: `calendar_flow:03293` bruker halveringsgate uten 1-dagers lag (uvesentlig for Sharpe, og konfigurasjonen er i praksis én hendelse); overlevelsesskjevhet i faste Kraken/Firi-lister; SOL-selection og -splitsing (kapittel 5); `assert_causal`-status er ikke lagret i resultatfilen (`status = {}`); første-gangs sha256-oppføringer i registeret mangler for 6 av 10 familie-preregs (vol_regime, derivs_signals, onchain_macro, calendar_flow, cross_section, ml_combo), selv om filene finnes på disk med tidligere tidsstempel enn kjøringene. vol_regime-feil (shape-bug) ble rekjørt med uendret konfigurasjonssett.

**Kostnad, skatt og realisme.** Finalistregelen ble reprodusert mekanisk fra lagrede matriser (null finalister, lagret `dsr_raw` stemte til 1e-24). Kostnad er 0,009 per side i alle familier, ingen droppede konfigurasjoner. Ett lite gap: drift-rebalanseringskostnad for konstante brøkvekter er ikke belastet (snitt -0,022 Sharpe, verst -0,093, eksakt 0 for lang/flat-toppkonfigurasjonene). Firi-spreaden er reelt dårligere enn antatt (SOL ca. 34 bp halv spread mot 15 antatt, SOLNOK ca. 193k NOK omsatt per dag, realistisk kapasitet 10 til 50k NOK per handel; ett øyeblikksbilde, [ASSUMPTION]). NOK-konvertering endrer Sharpe med under 0,05. Skatt (22 %, FIFO, tapsfremføring) fjerner ca. 41 % av terminalformuen for topp-konfigurasjonene (typisk 0,57 til 0,71 av før-skatt), og de slår likevel vol-matchet BTC B&H etter skatt, men først og fremst ved å unngå SOL-fallet 2021-22, ikke gjennom uavhengig signal. SOL buy-and-hold (kontroll) når 81x etter skatt mot median 207x for toppene. Uverifisert: om Firi hadde SOLNOK i 2020-21. Udeklarert kodeparameter: `min_silhouette = 0,15` står ikke i prereg-JSON.

---

## 7. TEST-utfall

**TEST forble låst.** Null finalister betyr at ingenting kvalifiserte for TEST-åpning, så TEST ble ikke kjørt, verken med Firi- eller Kraken-kostnader og ikke med skattesimulering. Ingen "se hva som skjedde"-kjøring ble gjort.

---

## 8. Hva betyr dette for å tjene penger, og for tidligere anbefaling

- **Den tidligere anbefalingen i `docs/research/hvordan-tjene-penger.md` står.** Aktiv handel har ikke vist netto edge for norsk retail, og kapittel 1 der (passiv, liten, langsiktig BTC/BTC-ETH-posisjon eller kontantinnskudd) er styrket av 87 838 flere forsøk, ikke svekket. Forsøksantallet der (ca. 514, ærlig 700+) er nå overskygget av dette søket.
- Den eneste tilsynelatende kanten (SOL-trend 2020-21) er et eiendels- og regimefunn: en bull-run-vinner valgt i ettertid. En trend-regel gir ikke kanten selv; på 343 aktiva er medianen på nivå med buy-and-hold eller lavere.
- Selv om en konfigurasjon hadde overlevd: skatt (ca. 41 % lavere sluttformue for aktiv handel), Firi-spreader og kapasitet (10 til 50k NOK per handel) ville spist en stor del.
- Praktisk: ikke bygg strategi på topp-konfigurasjonene i denne matrisen. Hvis noe skal følges videre, er det som i den tidligere rapporten en liten forward-papirtest med forhåndsregistrerte regler, målt mot vol-matchet B&H, med faktiske Firi-spreader.

---

## 9. Begrensninger

- **To regimer, én historie.** Bull 2020-21 og bjørn/gjenoppgang 2022-23, to sykluser, effektivt uavhengig vindu ca. 1 460 dager. [EMPIRICAL]
- **Reviderte data.** On-chain, DefiLlama, Fear and Greed og CoinMetrics-vintager kan inneholde uoppdagbar fremtidsinformasjon; Binance USDT brukes som USD og som proxy for Firi. Forfatteren deklarerer dette som oppadgående skjevhet, som gjør nullen mer robust. [ASSUMPTION]
- **Overlevelsesskjevhet** i aktivaliste og venue-filtre (Kraken 195 mynter, Firi), ikke fanget av noe forsøkstall.
- **Lav styrke** mot små, reelle effekter; PSR/DSR er optimistiske under autokorrelasjon, volatilitetsklynging og sparsomme kolonner. Ingen minimumsaktivitetsfilter var deklarert på forhånd (en endring nå ville være en amendering).
- **Kostnadsmodell er et scenario** (markedsordrer, lump-sum maker/taker, én Firi-orderbok-snapshot, ingen sqrt-impact, ingen Kraken NOK-EUR FX). Limit orders kan mangle fill.
- **ml_combo** er ikke uavhengig replikert.
- **Ingen amendering** av regel, prereg eller trial-tall er gjort etter første kjøring; skeptikernes forslag til endret V eller filter er anbefalinger for rapportering, og ville telle som ekstra forsøk om de ble innført.

---

## 10. Test

`pytest` ble kjørt over hele repoet: **387 passed, 0 failed** (410 s; 30 advarsler, hovedsakelig Pandas4Warning om concat-sortering).
