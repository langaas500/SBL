# SBL

Dette repoet inneholder to separate deler:

1. **Nettside** (Vite + React, `src/`, `public/`, `api/`, `index.html`). Kjøres med `npm install` og `npm run dev`.
2. **Crypto Research Engine (CRE)**, et forskningsrammeverk i Python (`cre/`, `tests/`, `experiments/`, `docs/research/`). Resten av denne filen handler om CRE.

## Hva er Crypto Research Engine?

CRE er en forhåndsregistrert (pre-registered), kostnads- og skattebevisst forskningspipeline for å teste lang/flat-spotstrategier på krypto i NOK (BTC/ETH, delvis SOL/XRP). Den er **kun forskning**. Den kan ikke handle: `cre/exchange.py` er en abstrakt stub, og ingen nøkler eller kontoer brukes. Kun offentlige, skrivebeskyttede markedsdata.

Motoren modellerer maker/taker-gebyr, spread, slippage, valuta og faste kostnader (Firi- og Kraken-presets), norsk skatt (22 %, per inntektsår, latent skatt ved slutt), drawdown-struping, og beregner Sharpe, PSR, Deflated Sharpe og blokk-bootstrap. Detaljer om arkitektur og konvensjoner står i `cre/README.md`.

**Status (2026-11-27):** ni hypoteser (h01-h09) er testet. **Ingen lønnsom strategi er funnet** etter kostnader og skatt. TEST-perioden (2024 og senere) er ikke åpnet for noen av dem. Se `docs/research/forskningsrapport-runde3.md`.

## Regler (må følges)

* **Ingen live-handel.** Ingen ekte ordre, ingen autentiserte/handels-API-nøkler. Bare offentlige markedsdata. Ikke deaktiver TLS-verifisering.
* **Preregistrering først.** Skriv `experiments/prereg/<id>.md` (rasjonale, forventet fortegn, parameterrutenett, kriterier som JSON-blokk) *før* noe kjøres. sha256 logges ved første bruk; senere endringer flagges og gjør resultatet eksplorativt.
* **Låst testsett.** Splitt (UTC): TRAIN til 2021-12-31, VALIDATION 2022-01-01..2023-12-31, TEST fra 2024-01-01. TEST åpnes kun med `TestToken` via `Registry.acquire_test_lock(id)`, én gang per hypotese, og bare hvis VALIDATION-kriteriene er bestått. Dette er prosessdisiplin, ikke en sikkerhetsgrense.
* **Hvert rutenettpunkt er et forsøk** og telles mot Deflated Sharpe (`experiments/registry.jsonl`, append-only).
* **Ikke tune til resultatene ser bra ut.** Negative resultater er gyldige og skal rapporteres. Merk påstander **PROOF** / **EMPIRICAL** (med utvalg) / **ASSUMPTION**.
* **KI** kan foreslå hypoteser, være skeptiker og analysere, men skal aldri godkjenne egne strategier eller røre testsettet.

## Oppsett og kjøring

```bash
python3 -m pip install numpy pandas scipy pyarrow pytest scikit-learn

# alle tester
python3 -m pytest -q

# kjør én hypotese gjennom pipelinen (krever prereg-fil og cachet data i data/, git-ignorert)
python3 -m cre.runner h01_trend

# h05 bruker egen kjører (taker-flow-data)
PYTHONPATH=. python3 experiments/scripts/h05_run.py
```

Resultater skrives til `experiments/results/<id>.{json,md}`. Runneren konkluderer `NO_PROFITABLE_STRATEGY` når VALIDATION- eller TEST-kriterier feiler. Legge til ny hypotese: se "How to add a hypothesis" i `cre/README.md`.

## Struktur

| sti | innhold |
|---|---|
| `cre/` | motor: data, splitter, kost, skatt, backtest, statistikk, register, prereg, runner, risiko, `hypotheses/` |
| `tests/` | enhetstester, inkl. kausalitets-/look-ahead-tester per hypotese |
| `experiments/prereg/` | forhåndsregistreringer |
| `experiments/results/` | resultater og beskrivende sensitivitetsskript |
| `experiments/scripts/` | hjelpe- og sensitivitetsskript, L2-innsamler |
| `experiments/registry.jsonl` | append-only forsøkslogg (prereg, run, verdict, test_lock) |
| `docs/research/` | kunnskapsbaser, revisjonslogg og forskningsrapport (norsk) |

## Dokumenter

* `docs/research/forskningsrapport-runde3.md`: konsolidert rapport (status, netto resultater, usikkerhet, begrensninger, neste steg, KI-rolle).
* `docs/research/matematikk-kunnskapsbase.md`, `docs/research/crypto-kunnskapsbase.md`: kunnskapsbaser med kilder og antakelser.
* `docs/research/revisjonslogg.md`: tilbaketrukne/myknede påstander.

Ingenting her er investeringsrådgivning.
