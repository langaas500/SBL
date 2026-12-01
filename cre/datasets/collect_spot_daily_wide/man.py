import pandas as pd, numpy as np, glob, os, json, hashlib
from concurrent.futures import ThreadPoolExecutor
D='/home/user/SBL/data/spot_daily_wide/'
def sha(f):
    h=hashlib.sha256()
    with open(f,'rb') as fh:
        for c in iter(lambda:fh.read(1<<20),b''):h.update(c)
    return h.hexdigest()
def stat(f):
    d=pd.read_parquet(f); idx=d.index if isinstance(d.index,pd.DatetimeIndex) else pd.DatetimeIndex(d['time'].unique())
    r={'file':os.path.relpath(f,'/home/user/SBL'),'rows':int(len(d)),'first':str(idx.min()),'last':str(idx.max()),'sha256':sha(f),'bytes':os.path.getsize(f)}
    span=(idx.max()-idx.min()).days+1; r['missing_days_in_span']=int(span-len(idx.normalize().unique()))
    if {'open','high','low','close'}<=set(d.columns):
        o=d[['open','high','low','close']]
        bad=((d.high<o.max(axis=1)*(1-1e-9))|(d.low>o.min(axis=1)*(1+1e-9))|(o<=0).any(axis=1))
        r['ohlc_violations']=int(bad.sum()); r['zero_volume_days']=int((d.volume==0).sum())
    return os.path.basename(f)[:-8],r
src={}
for s in ['coinmetrics','binance','coinbase','bitstamp','kraken','coingecko','universe']:
    fs=sorted(f for f in glob.glob(D+s+'/*.parquet') if 'coverage' not in f)
    with ThreadPoolExecutor(8) as ex: res=dict(ex.map(stat,fs))
    src[s]=res; print(s,len(res),flush=True)
json.dump(src,open('files_stats.json','w'))
