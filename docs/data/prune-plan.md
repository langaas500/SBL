# Pruneplan for data/ (mål under 3 GB)

Status 2026-12-01: `data/` = 4 081 495 218 byte (4,08 GB). Budsjett 3 GB (`data/BUDGET_NOTE.txt`). Må fjernes: minst ca. 1,08 GB (for å nå 3,00 GB desimalt). INGENTING er slettet. Rå-zip og gz-filer kan hentes på nytt, parquet-filene er validert og bevares. Alle re-fetch krever nettverk og er utenfor denne rundens regler.

## Forslag (trinn 1, anbefalt): fjern re-nedlastbare rå-kataloger

| Katalog | Størrelse | Re-fetch |
|---|---|---|
| `data/raw/defillama` | 416,9 MB | `python -m cre.datasets.collect_onchain defillama` (se `--help`/stages i filen) |
| `data/raw/orderbook_trades` | 254,8 MB | `python -m cre.datasets.collect_orderbook_trades venues` (OKX/Bybit trades) og `... bybit_ob` (Bybit orderbook) |
| `data/raw/derivatives` | 156,2 MB | `cd cre/datasets/collect_derivatives && python binance.py <stage>` og `python venues.py <funksjon>` |
| `data/raw/binance_vision` | 130,0 MB | `python research_code/spot_intraday/dl_binance.py 1h BTCUSDT,ETHUSDT,... --raw` (kun 1h-kjerne beholdt; 1m og ikke-kjerne ble aldri beholdt) |
| `data/raw/sentiment_macro` | 58,8 MB | `python -m cre.datasets.collect_sentiment_macro fng fred alfred yahoo bis fomc hn wiki misc` |
| `data/raw/coinmetrics` | 47,2 MB | `python -m cre.datasets.collect_onchain` (coinmetrics-stage) |
| `data/raw/blockchain_com` | 32,2 MB | `python -m cre.datasets.collect_onchain` (blockchain_com-stage) |
| Sum trinn 1 | ca. 1 096 MB | |

Resultat: ca. 4 081 - 1 096 = ca. 2 985 MB (under 3 GB, smal margin).

Risiko: Sha256-verifisering av parquet mot kildene (`*.sources.json`, `_source_checksums.csv.gz`) kan da ikke gjentas uten re-nedlasting; Bybit rå csv.gz er eneste kilde til droppet `rpi`-kolonne; DefiLlama-historikk skrives om i kilden, så en ny nedlasting gir en annen vintage enn dagens parquet.

## Trinn 2 (ekstra margin, bare om nødvendig)
| Fil | Størrelse | Merknad / re-fetch |
|---|---|---|
| `data/spot_intraday/binance_BTCUSDT_1m.parquet` | 213,5 MB | `python research_code/spot_intraday/dl_binance.py 1m BTCUSDT` (rå 1m-zip ikke beholdt) |
| `data/spot_intraday/binance_ETHUSDT_1m.parquet` | 190,5 MB | `python research_code/spot_intraday/dl_binance.py 1m ETHUSDT` |
| Utdaterte toppnivådubletter `data/binance_spot_*`, `binance_um_*`, `ecb_usdnok.parquet` m.fl. (ca. 24 MB, eksakte delmengder) | ca. 24 MB | Finnes i kategorifilene; kan slettes uten tap, men tester/skript som peker på dem må sjekkes først |
| `data/raw/bitcoin_data`, `coingecko`, `mempool_space`, øvrige små raw-kataloger | ca. 5 MB | Ubetydelig |

Trinn 2 bør unngås (1m-filene er validert og dyre å lage på nytt; de har ingen retained rå-zip).

## Ikke slett
`data/spot_daily_wide` (254 MB), `data/derivatives` (630 MB), `data/onchain` (100 MB), `data/sentiment_macro` (18 MB), `data/nok_fx_firi_kraken` (28 MB), `data/orderbook_trades` (228 MB, ikke gjenskapt uten nettverk; kun 2 orderbook-dager), `data/manifest` (4,1 MB), `data/raw/{firi,kraken_ob,kraken,bitstamp,coinbase,ecb,norges_bank,fees}` (små, inneholder engangs-snapshots som ikke kan hentes på nytt).

## Foreslått kommando (IKKE kjørt)
```
cd /home/user/SBL/data/raw && rm -rf defillama orderbook_trades derivatives binance_vision sentiment_macro coinmetrics blockchain_com
```
Kjør `du -sb /home/user/SBL/data` etterpå og `pytest`, og oppdater manifestenes `raw`-notater.
