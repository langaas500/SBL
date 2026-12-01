import requests, re, json
S=requests.Session()
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
def lst(prefix,delim='/'):
    out=[];tok=None
    while True:
        p={'delimiter':delim,'prefix':prefix,'max-keys':1000}
        if tok:p['marker']=tok
        r=S.get(B,params=p,timeout=60);r.raise_for_status()
        t=r.text
        out+=re.findall(r'<Prefix>([^<]+)</Prefix>',t.split('<Name>')[1]) if False else re.findall(r'<CommonPrefixes><Prefix>([^<]+)</Prefix>',t)
        if '<IsTruncated>true</IsTruncated>' in t:
            m=re.findall(r'<NextMarker>([^<]+)</NextMarker>',t); tok=m[0] if m else out[-1]
        else: break
    return out
syms=[p.split('/')[-2] for p in lst('data/spot/monthly/klines/')]
print(len(syms)); json.dump(syms,open('bin_syms.json','w'))
import collections
print(collections.Counter(next((q for q in ['USDT','USDC','BUSD','BTC','ETH','EUR','TRY','FDUSD','BNB'] if s.endswith(q)),'other') for s in syms))
