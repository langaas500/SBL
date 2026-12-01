"""Public REST histories: Deribit (funding, DVOL, expired futures), Hyperliquid, OKX, Kraken Futures, Gate, Bitfinex, Bitget, dYdX, Bybit public archive.
usage: python venues.py <stage>"""
import sys, json, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from common import *

def ms(d): return int(pd.Timestamp(d, tz='UTC').timestamp() * 1000)
NOW = int(time.time() * 1000)
DER = 'https://www.deribit.com/api/v2/public/'

def deribit():
    for cur in ('BTC', 'ETH'):
        # funding (hourly interest, 31-day windows)
        t, rows = ms('2018-06-01'), []
        while t < NOW:
            r = get(DER + 'get_funding_rate_history', {'instrument_name': f'{cur}-PERPETUAL', 'start_timestamp': t, 'end_timestamp': t + 31 * 86400000 - 1})
            if r: rows += r.json().get('result', [])
            t += 31 * 86400000; time.sleep(0.2)
        d = pd.DataFrame(rows)
        if len(d):
            d.index = to_ts(d['timestamp'], 'ms'); d = d.drop(columns='timestamp').astype(float)
            save(d, 'deribit_funding', f'{cur}-PERPETUAL'); print('deribit funding', cur, len(d), d.index[0], d.index[-1], flush=True)
        # DVOL
        for res, name in (('1D', '1d'), ('3600', '1h')):
            end, rows = NOW, []
            for _ in range(200):
                r = get(DER + 'get_volatility_index_data', {'currency': cur, 'start_timestamp': ms('2021-01-01'), 'end_timestamp': end, 'resolution': res})
                if not r: break
                res_ = r.json()['result']; rows = res_['data'] + rows
                if not res_.get('continuation') or not res_['data']: break
                end = res_['continuation']; time.sleep(0.2)
            d = pd.DataFrame(rows, columns=['time', 'open', 'high', 'low', 'close'])
            d.index = to_ts(d.pop('time'), 'ms'); save(d, f'deribit_dvol_{name}', cur); print('dvol', cur, name, len(d), d.index[0], d.index[-1], flush=True)
        # perp + expired dated futures candles (daily), for term structure/basis
        names = [f'{cur}-PERPETUAL']
        fr = pd.date_range('2019-03-01', '2026-12-31', freq='W-FRI')
        for x in fr: names.append(f'{cur}-{x.day}{x.strftime("%b").upper()}{x.strftime("%y")}')
        def one(n):
            r = get(DER + 'get_tradingview_chart_data', {'instrument_name': n, 'start_timestamp': ms('2018-06-01'), 'end_timestamp': NOW, 'resolution': '1D'}, retries=3)
            if not r: return n, None
            j = r.json().get('result', {})
            if j.get('status') != 'ok' or not j.get('ticks'): return n, None
            d = pd.DataFrame({k: j[k] for k in ('open', 'high', 'low', 'close', 'volume', 'cost')}, index=to_ts(pd.Series(j['ticks']), 'ms'))
            return n, d
        with ThreadPoolExecutor(4) as ex: res = list(ex.map(one, names))
        k = 0
        for n, d in res:
            if d is not None: save(d, 'deribit_futures_1d', n); k += 1
        print('deribit futures', cur, 'instruments with data', k, 'of', len(names), flush=True)

HL = 'https://api.hyperliquid.xyz/info'
def hyperliquid():
    meta = get(HL, json_body={'type': 'meta'}).json()['universe']
    coins = [m['name'] for m in meta]
    (RAW / 'hyperliquid').mkdir(parents=True, exist_ok=True)
    (RAW / 'hyperliquid' / 'meta_universe_current.json').write_text(json.dumps(meta))
    print('hl coins', len(coins), flush=True)
    def one(c):
        t, rows = ms('2023-01-01'), []
        for _ in range(400):
            r = get(HL, json_body={'type': 'fundingHistory', 'coin': c, 'startTime': t})
            if not r: break
            j = r.json()
            if not j: break
            rows += j
            nt = j[-1]['time'] + 1
            if nt <= t or len(j) < 500: break
            t = nt; time.sleep(0.1)
        if not rows: return c, 0
        d = pd.DataFrame(rows); d.index = to_ts(d.pop('time'), 'ms'); d = d.drop(columns='coin').astype(float)
        save(d, 'hyperliquid_funding', c.replace('/', '_')); return c, len(d)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, coins))
    print('hl rows', sum(n for _, n in res), 'coins with data', sum(1 for _, n in res if n), flush=True)

def okx():
    base = 'https://www.okx.com/api/v5/'
    for inst in ('BTC-USDT-SWAP', 'ETH-USDT-SWAP', 'SOL-USDT-SWAP', 'XRP-USDT-SWAP', 'BTC-USD-SWAP', 'ETH-USD-SWAP'):
        rows, after = [], None
        for _ in range(200):
            p = {'instId': inst, 'limit': 100}
            if after: p['after'] = after
            r = get(base + 'public/funding-rate-history', p)
            if not r: break
            j = r.json()['data']
            if not j: break
            rows += j; after = j[-1]['fundingTime']; time.sleep(0.15)
        if rows:
            d = pd.DataFrame(rows); d.index = to_ts(d['fundingTime'], 'ms')
            d = d[['fundingRate', 'realizedRate']].apply(pd.to_numeric, errors='coerce'); save(d, 'okx_funding', inst)
            print('okx funding', inst, len(d), d.index.min(), d.index.max(), flush=True)
    # rubik contract stats (aggregated across OKX; 1D)
    for ccy in ('BTC', 'ETH'):
        for ep, nm in (('long-short-account-ratio', 'ls_account_ratio'), ('open-interest-volume', 'oi_volume'), ('taker-volume', 'taker_volume')):
            path = {'taker-volume': 'taker-volume', 'long-short-account-ratio': 'contracts/long-short-account-ratio', 'open-interest-volume': 'contracts/open-interest-volume'}[ep]
            r = get(base + f'rubik/stat/{path}', {'ccy': ccy, 'period': '1D', **({'instType': 'CONTRACTS'} if ep == 'taker-volume' else {})})
            if r and r.json().get('data'):
                j = r.json()['data']; d = pd.DataFrame(j); d.index = to_ts(d.iloc[:, 0], 'ms'); d = d.iloc[:, 1:].apply(pd.to_numeric, errors='coerce')
                d.columns = [f'v{i}' for i in range(d.shape[1])]; save(d, f'okx_rubik_{nm}', ccy); print('okx rubik', ccy, nm, len(d), d.index.min(), flush=True)

def kraken():
    r = get('https://futures.kraken.com/derivatives/api/v3/instruments')
    syms = [i['symbol'] for i in r.json()['instruments'] if i['symbol'].startswith(('PF_', 'PI_')) and i.get('tradeable', True)] if r else ['PF_XBTUSD', 'PF_ETHUSD']
    syms = [s for s in syms if s in ('PF_XBTUSD','PF_ETHUSD','PF_SOLUSD','PF_XRPUSD','PF_LTCUSD','PF_ADAUSD','PF_DOGEUSD','PI_XBTUSD','PI_ETHUSD')] or syms[:10]
    for s in syms:
        r = get('https://futures.kraken.com/derivatives/api/v4/historicalfundingrates', {'symbol': s}) or get('https://futures.kraken.com/derivatives/api/v3/historical-funding-rates', {'symbol': s})
        if not r: print('kraken unreachable', s, flush=True); continue
        d = pd.DataFrame(r.json().get('rates', []))
        if not len(d): continue
        d.index = pd.DatetimeIndex(pd.to_datetime(d.pop('timestamp'), utc=True), name='time'); d = d.astype(float); save(d, 'kraken_futures_funding', s); print('kraken', s, len(d), d.index.min(), d.index.max(), flush=True)

def gate():
    for c in ('BTC_USDT', 'ETH_USDT', 'SOL_USDT', 'XRP_USDT'):
        rows, to = [], int(time.time())
        for _ in range(100):
            r = get('https://api.gateio.ws/api/v4/futures/usdt/funding_rate', {'contract': c, 'limit': 1000, 'from': int(time.time()) - 178 * 86400, 'to': to})
            if not r: break
            j = r.json()
            if not j: break
            rows += j; nt = min(x['t'] for x in j) - 1
            if nt >= to: break
            to = nt
            if len(j) < 1000: break
            time.sleep(0.2)
        if rows:
            d = pd.DataFrame(rows); d.index = to_ts(d.pop('t'), 's'); d = d.astype(float).rename(columns={'r': 'funding_rate'}); save(d, 'gate_funding', c)
            print('gate', c, len(d), d.index.min(), d.index.max(), flush=True)

def bitfinex():
    for sym in ('tBTCF0:USTF0', 'tETHF0:USTF0', 'tSOLF0:USTF0', 'tXRPF0:USTF0'):
        rows, end = [], NOW
        for _ in range(100):
            r = get(f'https://api-pub.bitfinex.com/v2/status/deriv/{sym}/hist', {'limit': 5000, 'end': end, 'sort': -1})
            if not r: break
            j = r.json()
            if not j: break
            rows += j; ne = min(x[0] for x in j) - 1
            if ne >= end or len(j) < 5000: break
            end = ne; time.sleep(1.0)
        if rows:
            cols = {0:'ts',3:'deriv_price',2:'spot_price',4:'insurance_fund',7:'next_funding_ts',8:'next_funding_accrued',9:'next_funding_step',11:'current_funding',14:'mark_price',17:'open_interest'}
            d = pd.DataFrame([{v: x[k] if k < len(x) else None for k, v in cols.items()} for x in rows])
            d.index = to_ts(d.pop('ts'), 'ms'); d = d.astype(float); save(d, 'bitfinex_deriv_status', sym.replace(':', '_'))
            print('bitfinex', sym, len(d), d.index.min(), d.index.max(), flush=True)

def bitget():
    for s in ('BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT'):
        rows = []
        for pg in range(1, 120):
            r = get('https://api.bitget.com/api/v2/mix/market/history-fund-rate', {'symbol': s, 'productType': 'USDT-FUTURES', 'pageSize': 100, 'pageNo': pg})
            if not r: break
            j = r.json().get('data') or []
            if not j: break
            rows += j; time.sleep(0.15)
        if rows:
            d = pd.DataFrame(rows); d.index = to_ts(d['fundingTime'], 'ms'); d = d[['fundingRate']].astype(float); save(d, 'bitget_funding', s)
            print('bitget', s, len(d), d.index.min(), d.index.max(), flush=True)

def dydx():
    for t in ('BTC-USD', 'ETH-USD', 'SOL-USD', 'XRP-USD'):
        rows, before = [], None
        for _ in range(500):
            p = {'limit': 1000}
            if before: p['effectiveBeforeOrAt'] = before
            r = get(f'https://indexer.dydx.trade/v4/historicalFunding/{t}', p)
            if not r: break
            j = r.json().get('historicalFunding', [])
            if not j: break
            rows += j; nb = pd.Timestamp(j[-1]['effectiveAt']) - pd.Timedelta(seconds=1)
            nb = nb.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            if nb == before or len(j) < 2: break
            before = nb; time.sleep(0.2)
        if rows:
            d = pd.DataFrame(rows); d.index = pd.DatetimeIndex(pd.to_datetime(d['effectiveAt'], utc=True), name='time')
            d = d[['rate', 'price']].astype(float); save(d, 'dydx_funding', t)
            print('dydx', t, len(d), d.index.min(), d.index.max(), flush=True)

def bybit():
    for sym in ('BTCUSDT', 'ETHUSDT', 'BTCUSD', 'ETHUSD'):
        r = get(f'https://public.bybit.com/premium_index/{sym}/')
        if not r: print('bybit listing fail', sym); continue
        files = re.findall(r'href="([^"]+\.csv\.gz)"', r.text)
        def f(fn):
            rr = get(f'https://public.bybit.com/premium_index/{sym}/{fn}')
            return pd.read_csv(io.BytesIO(rr.content), compression='gzip') if rr else None
        with ThreadPoolExecutor(8) as ex: fr = [x for x in ex.map(f, files) if x is not None and len(x)]
        if fr:
            d = pd.concat(fr); print(d.columns.tolist()[:6], flush=True)
            tc = d.columns[0]; d.index = to_ts(d[tc], 's' if d[tc].iloc[0] < 10**11 else 'ms'); d = d.drop(columns=tc)
            d = d.apply(pd.to_numeric, errors='coerce')
            save(d, 'bybit_premium_index_1m', sym); print('bybit premium', sym, len(d), d.index.min(), d.index.max(), flush=True)

if __name__ == '__main__':
    import io, re
    globals()['io'] = io; globals()['re'] = re
    globals()[sys.argv[1]]()
