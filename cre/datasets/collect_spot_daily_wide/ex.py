import requests, time, json, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
S=requests.Session()
O='/home/user/SBL/data/spot_daily_wide/'
RAW='/home/user/SBL/data/raw/'
def get(url,params=None,tries=6):
    for i in range(tries):
        try:
            r=S.get(url,params=params,timeout=40)
            if r.status_code==200:return r.json()
            if r.status_code==429:time.sleep(5*(i+1));continue
            if r.status_code in(400,404):return None
        except Exception:pass
        time.sleep(1+i)
    return None
meta={}
# ---- Coinbase
prods=get('https://api.exchange.coinbase.com/products')
json.dump(prods,open(RAW+'coinbase/products.json','w'))
cb=[p for p in prods if p['quote_currency'] in('USD','USDT','USDC') ]
bases={}
for p in cb: bases.setdefault(p['base_currency'],[]).append(p)
sel=[]
for b,l in bases.items():
    l.sort(key=lambda p:{'USD':0,'USDC':1,'USDT':2}[p['quote_currency']]); sel.append(l[0]['id'])
print('coinbase',len(prods),len(sel),flush=True)
def cbone(pid):
    end=pd.Timestamp.now('UTC').normalize()+pd.Timedelta(days=1); rows=[]
    while True:
        start=end-pd.Timedelta(days=299)
        j=get(f'https://api.exchange.coinbase.com/products/{pid}/candles',{'granularity':86400,'start':start.isoformat(),'end':end.isoformat()})
        time.sleep(0.15)
        if j is None: break
        if not j:
            # allow gaps: stop if empty twice beyond 2014
            if end.year<2015:break
            end=start; 
            if len(rows)==0 and end.year<2016:break
            if len(rows)>0 and end<pd.Timestamp(min(r[0] for r in rows),unit='s',tz='UTC')-pd.Timedelta(days=600):break
            continue
        rows+=j; end=start
        if len(rows)>0 and end<pd.Timestamp('2014-01-01',tz='UTC'):break
    if not rows:return pid,0
    d=pd.DataFrame(rows,columns=['t','low','high','open','close','volume'])
    d.index=pd.to_datetime(d.pop('t'),unit='s',utc=True);d.index.name='time'
    d=d[~d.index.duplicated()].sort_index()[['open','high','low','close','volume']]
    d.to_parquet(O+f'coinbase/{pid}.parquet',compression='zstd');return pid,len(d)
with ThreadPoolExecutor(4) as e: res=list(e.map(cbone,sel))
print('coinbase done',sum(1 for r in res if r[1]),flush=True)
# ---- Bitstamp
pairs=get('https://www.bitstamp.net/api/v2/trading-pairs-info/')
json.dump(pairs,open(RAW+'bitstamp/pairs.json','w'))
bs=[p['url_symbol'] for p in pairs if p['url_symbol'].endswith(('usd','usdt','usdc'))]
def bsone(sym):
    end=int(time.time()); rows=[]
    while True:
        j=get(f'https://www.bitstamp.net/api/v2/ohlc/{sym}/',{'step':86400,'limit':1000,'end':end})
        time.sleep(0.3)
        if not j or not j['data']['ohlc']:break
        o=j['data']['ohlc']; rows+=o
        first=min(int(x['timestamp']) for x in o)
        if len(o)<1000 or first>=end:break
        end=first-1
    if not rows:return sym,0
    d=pd.DataFrame(rows).astype(float);d.index=pd.to_datetime(d.pop('timestamp').astype('int64'),unit='s',utc=True);d.index.name='time'
    d=d[~d.index.duplicated()].sort_index()[['open','high','low','close','volume']]
    d.to_parquet(O+f'bitstamp/{sym}.parquet',compression='zstd');return sym,len(d)
with ThreadPoolExecutor(3) as e: res=list(e.map(bsone,bs))
print('bitstamp',len(bs),sum(1 for r in res if r[1]),flush=True)
# ---- Kraken
ap=get('https://api.kraken.com/0/public/AssetPairs')['result']
json.dump(ap,open(RAW+'kraken/assetpairs.json','w'))
kp=[(k,v['altname'],v['wsname'] if 'wsname' in v else v['altname']) for k,v in ap.items() if v['quote'] in('ZUSD','USD','USDT','USDC') and '.d' not in k]
def kone(t):
    k,alt,ws=t
    j=get('https://api.kraken.com/0/public/OHLC',{'pair':alt,'interval':1440,'since':0}); time.sleep(1.2)
    if not j or j.get('error'):return alt,0
    rows=list(j['result'].values())[0] if True else []
    rows=[v for kk,v in j['result'].items() if kk!='last'][0]
    d=pd.DataFrame(rows,columns=['t','open','high','low','close','vwap','volume','count']).astype(float)
    d.index=pd.to_datetime(d.pop('t').astype('int64'),unit='s',utc=True);d.index.name='time'
    d=d.sort_index();d.to_parquet(O+f'kraken/{alt}.parquet',compression='zstd');return alt,len(d)
with ThreadPoolExecutor(2) as e: res=list(e.map(kone,kp))
print('kraken',len(kp),sum(1 for r in res if r[1]),flush=True)
print('DONE')
