"""Binance data.binance.vision derivatives: funding, premium/mark/index klines, metrics (OI, L/S, taker), liquidations, options.
usage: python binance.py <stage>
"""
import sys, json, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from common import *

W = 16
TOP = ['BTCUSDT','ETHUSDT','BNBUSDT','SOLUSDT','XRPUSDT','DOGEUSDT','ADAUSDT','AVAXUSDT','LINKUSDT','DOTUSDT','LTCUSDT',
       'TRXUSDT','BCHUSDT','ATOMUSDT','NEARUSDT','UNIUSDT','ETCUSDT','XLMUSDT','FILUSDT','AAVEUSDT','SUIUSDT','APTUSDT',
       'ARBUSDT','OPUSDT','INJUSDT','HBARUSDT','1000SHIBUSDT','1000PEPEUSDT','MATICUSDT','ICPUSDT']
LOG = {}

def dl(key, keep_raw):
    r = get(CDN + key)
    if r is None: return None
    b = r.content
    if keep_raw: save_raw('binance_vision/' + key.rsplit('/', 1)[0].replace('data/', ''), key.rsplit('/', 1)[1], b)
    return b

def stage_funding(market='um'):
    base = f'data/futures/{market}/monthly/fundingRate/'
    syms = [p.split('/')[-2] for p in s3_list(base, delimiter='/')]
    print(market, 'funding symbols', len(syms), flush=True)
    idx = []
    def one(s):
        keys = s3_list(f'{base}{s}/')
        frames = []
        for k in keys:
            b = dl(k, True)
            if b is None: continue
            idx.append((s, k, sha(b), len(b)))
            d = zip_csv(b)
            if len(d): frames.append(d)
        if not frames: return s, 0
        d = pd.concat(frames)
        d.index = to_ts(d['calc_time'], 'ms')
        d = d.drop(columns='calc_time').astype(float)
        d.columns = ['funding_interval_hours', 'funding_rate']
        d.insert(0, 'symbol', s)
        save(d, f'binance_{market}_funding', s)
        return s, len(d)
    with ThreadPoolExecutor(W) as ex:
        res = list(ex.map(one, syms))
    pd.DataFrame(idx, columns=['symbol','key','sha256','bytes']).to_csv(RAW / f'binance_{market}_funding_index.csv.gz', index=False)
    print('done', market, 'funding', sum(1 for _, n in res if n), 'rows', sum(n for _, n in res), flush=True)

def klines_one(market, typ, sym, itv, keep_raw=True):
    """monthly files + daily files for months after the last monthly one."""
    mk = s3_list(f'data/futures/{market}/monthly/{typ}/{sym}/{itv}/')
    dk = s3_list(f'data/futures/{market}/daily/{typ}/{sym}/{itv}/')
    last = max([k.rsplit('-', 2)[-2] + '-' + k.rsplit('-', 1)[-1][:2] for k in mk], default='0000-00')
    dk = [k for k in dk if k[-14:-4][:7] > last]
    frames = []
    for k in mk + dk:
        b = dl(k, keep_raw)
        if b is None: continue
        d = zip_csv(b)
        if d.columns[0] != 'open_time': d = zip_csv(b, header=None, names=['open_time','open','high','low','close','volume','close_time','quote_volume','count','taker_buy_volume','taker_buy_quote_volume','ignore'])
        frames.append(d)
    if not frames: return 0
    d = pd.concat(frames)
    d.index = to_ts(d['open_time'])
    d = d.drop(columns=['open_time', 'close_time', 'ignore']).astype(float)
    save(d, f'binance_{market}_{typ}_{itv}', sym)
    return len(d)

def stage_klines():
    jobs = [('um', t, s, '1h') for t in ('premiumIndexKlines', 'markPriceKlines', 'indexPriceKlines') for s in TOP]
    jobs += [('um', 'klines', s, '1d') for s in TOP]
    jobs += [('um', 'premiumIndexKlines', s, '1d') for s in TOP]
    jobs += [('cm', 'premiumIndexKlines', s, '1h') for s in ('BTCUSD_PERP', 'ETHUSD_PERP')]
    jobs += [('cm', 'markPriceKlines', s, '1h') for s in ('BTCUSD_PERP', 'ETHUSD_PERP')]
    def one(j):
        try: return j, klines_one(*j)
        except Exception as e: return j, repr(e)
    with ThreadPoolExecutor(W) as ex:
        for j, n in ex.map(one, jobs): print(j, n, flush=True)

def stage_klines_1m():
    jobs = [('um', t, s, '1m') for t in ('premiumIndexKlines',) for s in ('BTCUSDT', 'ETHUSDT')]
    def one(j):
        try: return j, klines_one(*j, keep_raw=False)
        except Exception as e: return j, repr(e)
    with ThreadPoolExecutor(W) as ex:
        for j, n in ex.map(one, jobs): print(j, n, flush=True)

def metrics_one(s, freq5=True):
    keys = s3_list(f'data/futures/um/daily/metrics/{s}/')
    idx, frames = [], []
    def f(k):
        b = dl(k, False)
        if b is None: return None
        return k, sha(b), len(b), zip_csv(b)
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(f, keys):
            if r is None: continue
            idx.append((s, r[0], r[1], r[2])); frames.append(r[3])
    if not frames: return s, 0
    d = pd.concat(frames)
    d.index = pd.DatetimeIndex(pd.to_datetime(d['create_time'], utc=True), name='time')  # file timestamps are UTC
    d = d.drop(columns=['create_time', 'symbol']).astype(float)
    d = d[~d.index.duplicated(keep='last')].sort_index()
    if not freq5:  # disk budget: hourly snapshots only
        d = d[d.index.minute == 0]  # keep the on-the-hour snapshots with their original timestamps (no resampling)
    save(d, 'binance_um_metrics_5m' if freq5 else 'binance_um_metrics_1h', s)
    pd.DataFrame(idx, columns=['symbol','key','sha256','bytes']).to_csv(RAW / f'binance_um_metrics_index_{s}.csv.gz', index=False)
    return s, len(d)

def stage_metrics():
    part = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    for s in TOP[:24][part::4]:
        if any((OUT / d / f'{s}.parquet').exists() for d in ('binance_um_metrics_5m', 'binance_um_metrics_1h')): continue
        print(*metrics_one(s, freq5=s in ('BTCUSDT', 'ETHUSDT')), flush=True)

def stage_liq():
    base = 'data/futures/cm/daily/liquidationSnapshot/'
    syms = [p.split('/')[-2] for p in s3_list(base, delimiter='/')]
    um = [p.split('/')[-2] for p in s3_list('data/futures/um/daily/liquidationSnapshot/', delimiter='/')]
    print('cm liq symbols', len(syms), 'um liq symbols', len(um), flush=True)
    def one(s):
        keys = s3_list(f'{base}{s}/')
        fr = []
        for k in keys:
            b = dl(k, False)
            if b is None: continue
            try: fr.append(zip_csv(b))
            except Exception: pass
        if not fr: return s, 0
        d = pd.concat(fr)
        d.index = to_ts(d['time'], 'ms'); d = d.drop(columns='time')
        d = d.sort_index()
        d.insert(0, 'symbol', s)
        save(d, 'binance_cm_liquidationSnapshot', s)
        return s, len(d)
    with ThreadPoolExecutor(W) as ex:
        res = list(ex.map(one, syms))
    print('liq rows', sum(n for _, n in res), 'nonempty', sum(1 for _, n in res if n), flush=True)

def stage_options():
    """BVOL: converted once from per-second ticks to 1-minute last (raw zips were ~520MB; sha256 index kept, see raw index file).
    EOHSummary: hourly option-chain summary (IV, greeks, OI); read day by day to limit memory."""
    for s in ('BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'XRPUSDT', 'DOGEUSDT'):
        keys = s3_list(f'data/option/daily/EOHSummary/{s}/')
        def f(k):
            b = dl(k, False)
            if not b: return None
            d = zip_csv(b, dtype={'hour': str})
            d.index = pd.DatetimeIndex(pd.to_datetime(d['date'] + ' ' + d['hour'].str.zfill(2) + ':00', utc=True), name='time')
            d = d.drop(columns=['date', 'hour'])
            for c in d.columns:
                if c in ('symbol', 'underlying', 'type', 'strike'): d[c] = d[c].astype('category')
                else: d[c] = pd.to_numeric(d[c], errors='coerce').astype('float32')
            return sha(b), k, d
        idx, fr = [], []
        with ThreadPoolExecutor(3) as ex:
            for r in ex.map(f, keys):
                if r: idx.append((s, r[1], r[0])); fr.append(r[2])
        if not fr: continue
        d = pd.concat(fr).sort_index()
        for c in ('symbol', 'underlying', 'type', 'strike'): d[c] = d[c].astype(str)
        p = OUT / 'binance_option_eohsummary'; p.mkdir(parents=True, exist_ok=True)
        d.to_parquet(p / f'{s}.parquet', compression='zstd'); print(s, len(d), d.index.min(), d.index.max(), flush=True)
        pd.DataFrame(idx, columns=['symbol', 'key', 'sha256']).to_csv(RAW / f'binance_option_eoh_index_{s}.csv.gz', index=False)
        del d, fr

def stage_bvol():
    for s in ('BTCBVOLUSDT', 'ETHBVOLUSDT'):
        keys = s3_list(f'data/option/daily/BVOLIndex/{s}/')
        idx = []
        def f(k):
            b = dl(k, False)
            if not b: return None
            d = zip_csv(b); d.index = to_ts(d['calc_time'], 'ms')
            return k, sha(b), len(b), d[['index_value']].astype(float).resample('1min').last().dropna()
        with ThreadPoolExecutor(8) as ex:
            res = [r for r in ex.map(f, keys) if r]
        d = pd.concat([r[3] for r in res]); d = d[~d.index.duplicated(keep='last')].sort_index()
        save(d, 'binance_bvol_index_1m', s); print(s, len(d), d.index.min(), d.index.max(), flush=True)
        pd.DataFrame([(s, r[0], r[1], r[2]) for r in res], columns=['symbol', 'key', 'sha256', 'bytes']).to_csv(RAW / f'binance_bvol_raw_index_{s}.csv.gz', index=False)

if __name__ == '__main__':
    st = sys.argv[1]
    {'funding_um': lambda: stage_funding('um'), 'funding_cm': lambda: stage_funding('cm'), 'klines': stage_klines,
     'klines_1m': stage_klines_1m, 'metrics': stage_metrics, 'liq': stage_liq, 'options': stage_options, 'bvol': stage_bvol}[st]()
