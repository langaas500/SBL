import requests, re, json, io, zipfile, time, pandas as pd
from concurrent.futures import ThreadPoolExecutor
S=requests.Session()
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
D="https://data.binance.vision/"
OUT='/home/user/SBL/data/spot_daily_wide/binance/'
syms=json.load(open('bin_syms.json'))
usdt=[s for s in syms if s.endswith('USDT')]
bases={s[:-4] for s in usdt}
extra=[s for s in syms if not s.endswith('USDT') and any(s.endswith(q) for q in ('BUSD','USDC','FDUSD')) and next(s[:-len(q)] for q in ('FDUSD','BUSD','USDC') if s.endswith(q)) not in bases]
todo=usdt+extra
print(len(usdt),len(extra),flush=True)
def lst(prefix):
    keys=[];marker=None
    for _ in range(20):
        p={'prefix':prefix,'max-keys':1000}
        if marker:p['marker']=marker
        for i in range(5):
            try:
                r=S.get(B,params=p,timeout=60)
                if r.status_code==200:break
            except Exception: pass
            time.sleep(2)
        else: return keys
        ks=re.findall(r'<Key>([^<]+\.zip)</Key>',r.text); keys+=ks
        if '<IsTruncated>true</IsTruncated>' in r.text and ks: marker=ks[-1]
        else: break
    return keys
def dl(k):
    for i in range(5):
        try:
            r=S.get(D+k,timeout=60)
            if r.status_code==200:return r.content
            if r.status_code in(403,404):return None
        except Exception: pass
        time.sleep(1+i)
    return None
def parse(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        raw=pd.read_csv(z.open(z.namelist()[0]),header=None)
    if isinstance(raw.iloc[0,0],str): raw=raw.iloc[1:].apply(pd.to_numeric)
    raw=raw.iloc[:,:11]
    raw.columns=['t','open','high','low','close','volume','ct','quote_volume','trades','taker_buy_base','taker_buy_quote']
    t=raw.pop('t').astype('int64'); unit='us' if t.iloc[0]>10**14 else 'ms'
    raw.index=pd.DatetimeIndex(pd.to_datetime(t,unit=unit,utc=True),name='time')
    return raw.drop(columns='ct').astype(float)
def one(s):
    mk=lst(f'data/spot/monthly/klines/{s}/1d/'); mk=[k for k in mk if not k.endswith('CHECKSUM')]
    dk=[]
    if mk and sorted(mk)[-1]>=f'data/spot/monthly/klines/{s}/1d/{s}-1d-2026-09':
        last=sorted(mk)[-1][-11:-4]
        dk=[k for k in lst(f'data/spot/daily/klines/{s}/1d/') if k[-14:-4]>last+'-31']
    parts=[]
    for k in mk+dk:
        b=dl(k)
        if b:
            try: parts.append(parse(b))
            except Exception as e: pass
    if not parts: return s,0
    d=pd.concat(parts).sort_index(); d=d[~d.index.duplicated(keep='last')]
    d.to_parquet(OUT+f'{s}.parquet',compression='zstd'); return s,len(d)
n=0
with ThreadPoolExecutor(8) as ex:
    for s,l in ex.map(one,todo):
        n+=1
        if n%25==0: print(n,s,l,flush=True)
print('DONE',flush=True)
