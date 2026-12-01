import json, time, sys, requests, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
S=requests.Session()
OUT='/home/user/SBL/data/spot_daily_wide/coinmetrics/'
RAW='/home/user/SBL/data/raw/coinmetrics/'
am=json.load(open('am.json'))['data']
want={'PriceUSD','CapMrktEstUSD','CapMrktCurUSD','volume_reported_spot_usd_1d','ReferenceRateUSD'}
assets=set()
for m in am:
    if m['metric'] in want: assets|=set(m['frequencies'][0]['assets'])
assets=sorted(assets); print(len(assets),flush=True)
M="PriceUSD,CapMrktEstUSD,CapMrktCurUSD,volume_reported_spot_usd_1d,ReferenceRateUSD,SplyCur"
def get(url):
    for i in range(6):
        try:
            r=S.get(url,timeout=120)
            if r.status_code==200: return r.json()
            if r.status_code==429: time.sleep(10*(i+1)); continue
            if r.status_code in(400,403,404): return {'error':r.status_code,'body':r.text[:200]}
        except Exception as e: time.sleep(3)
        time.sleep(2)
    return {'error':'fail'}
def batch(b):
    url=f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets={','.join(b)}&metrics={M}&frequency=1d&start_time=2009-01-01&page_size=10000&ignore_unsupported_errors=true&ignore_forbidden_errors=true"
    rows=[]
    while url:
        j=get(url)
        if 'error' in j: return b,None,j
        rows+=j['data']; url=j.get('next_page_url')
    return b,rows,None
batches=[assets[i:i+8] for i in range(0,len(assets),8)]
fails=[]; n=0
with ThreadPoolExecutor(4) as ex:
    for b,rows,err in ex.map(batch,batches):
        if rows is None: fails.append((b,err)); continue
        d=pd.DataFrame(rows)
        if d.empty: continue
        d['time']=pd.to_datetime(d['time'],utc=True)
        for a,g in d.groupby('asset'):
            g=g.drop(columns='asset').set_index('time').sort_index()
            g=g.apply(pd.to_numeric,errors='coerce').dropna(how='all')
            if len(g): g.to_parquet(OUT+f'{a}.parquet',compression='zstd'); n+=1
        print(n,flush=True)
json.dump({'fails':fails,'n':n,'assets_requested':len(assets)},open('cm_done.json','w'))
