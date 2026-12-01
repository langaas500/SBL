import requests,time,json,pandas as pd
S=requests.Session();O='/home/user/SBL/data/spot_daily_wide/coingecko/';R='/home/user/SBL/data/raw/coingecko/'
def get(u,p=None):
    for i in range(8):
        try:
            r=S.get(u,params=p,timeout=40)
            if r.status_code==200:return r.json()
            if r.status_code==429:time.sleep(30*(i+1));continue
            if r.status_code in (400,401,404):return None
        except Exception:pass
        time.sleep(5)
mk=[]
for pg in range(1,5):
    j=get('https://api.coingecko.com/api/v3/coins/markets',{'vs_currency':'usd','order':'market_cap_desc','per_page':250,'page':pg})
    if j:mk+=j
    time.sleep(8)
snap=pd.DataFrame(mk);snap['snapshot_utc']=pd.Timestamp.now('UTC')
snap.to_parquet(R+'coins_markets_top1000_snapshot.parquet',compression='zstd')
lst=get('https://api.coingecko.com/api/v3/coins/list');json.dump(lst,open(R+'coins_list.json','w'))
print('snap',len(snap),flush=True)
for i,cid in enumerate(snap['id'][:200]):
    j=get(f'https://api.coingecko.com/api/v3/coins/{cid}/market_chart',{'vs_currency':'usd','days':365,'interval':'daily'})
    time.sleep(7)
    if not j:continue
    d=pd.DataFrame({'price':[x[1] for x in j['prices']],'market_cap':[x[1] for x in j['market_caps']],'volume':[x[1] for x in j['total_volumes']]},index=pd.to_datetime([x[0] for x in j['prices']],unit='ms',utc=True))
    d.index.name='time';d.to_parquet(O+f'{cid}.parquet',compression='zstd')
    if i%20==0:print(i,flush=True)
print('DONE')
