import pandas as pd, numpy as np, glob, os, json
D='/home/user/SBL/data/spot_daily_wide/'
am=pd.DataFrame(json.load(open('assets.json'))['data'])[['asset','full_name']].set_index('asset')['full_name']
fr=[];cov=[]
for f in glob.glob(D+'coinmetrics/*.parquet'):
    a=os.path.basename(f)[:-8]; d=pd.read_parquet(f)
    for c in ['PriceUSD','ReferenceRateUSD','CapMrktEstUSD','CapMrktCurUSD','SplyCur','volume_reported_spot_usd_1d']:
        if c not in d: d[c]=np.nan
    price=d['PriceUSD'].fillna(d['ReferenceRateUSD'])
    mc=d['CapMrktEstUSD']; src=pd.Series(np.where(mc.notna(),'CapMrktEstUSD',''),index=d.index)
    m2=d['CapMrktCurUSD']; sel=mc.isna()&m2.notna(); mc=mc.where(~sel,m2); src[sel]='CapMrktCurUSD'
    m3=price*d['SplyCur']; sel=mc.isna()&m3.notna(); mc=mc.where(~sel,m3); src[sel]='price*SplyCur'
    x=pd.DataFrame({'asset':a,'price':price,'mcap':mc,'mcap_src':src,'volume_usd':d['volume_reported_spot_usd_1d']})
    x=x[x.mcap.notna()&(x.mcap>0)&x.price.notna()]
    fr.append(x.reset_index())
    cov.append((a,d.index.min(),d.index.max(),len(d),x.index.min() if len(x) else pd.NaT))
U=pd.concat(fr); print(len(U),U.asset.nunique())
STABLE={'usdt','usdc','dai','busd','tusd','pax','gusd','husd','usdk','sai','susd','lusd','frax','fdusd','pyusd','usdd','usde','crvusd','eurc','usdp','sdai','susde','gho','usdt_eth','usdt_trx','usdt_omni','usdc_eth','usdc_trx','usdc_avaxc','usdt_avaxc','tusd_trx','lusd_eth','frax_eth','usdd_eth','usde_eth','crvusd_eth','eurc_eth','fdusd_eth','pyusd_eth','sdai_eth','susde_eth','ust','usdn','eurs','xaut','paxg'}
WRAP={'wbtc','weth','hbtc','renbtc','steth','wsteth','reth','cbbtc','wnxm','bnb_eth','matic_eth','shib_eth','trx_eth'}
import re
allassets=set(U.asset.unique())
peg=U.groupby('asset').price.agg(lambda p:(len(p)>=60) and ((p-1).abs()<0.06).mean()>0.9)
AUTO_STABLE=set(peg[peg].index)
WRAP|={'wbeth','weeth','steth','wsteth','reth','cbeth','cbbtc','ezeth','rseth','sweth','meth','lbtc','solvbtc','wbtc_eth','weth_eth','avaxp','avaxc','pol_eth','sol_wormhole','jitosol','msol','bsol','wsol','btcb','tbtc','ethfi'}
TEST=re.compile('sepolia|holesky|hoodi|testnet|^tlibra$|^tst_test$|devnet|goerli|ropsten|rinkeby|kovan|attestation')
CHAINSUF=re.compile(r'_(eth|trx|avaxc|omni|eos|bittensor|bnb|sol|arb|op|base|poly|bsc|xdai|cosmos)$')
def dup(a):
    m=CHAINSUF.search(a)
    return bool(m) and (a[:m.start()] in allassets)
U['is_testnet']=U.asset.map(lambda a:bool(TEST.search(a)))
U['is_chain_dup']=U.asset.map(dup)
STABLE=STABLE|AUTO_STABLE
U['is_stable']=U.asset.isin(STABLE); U['is_wrapped_or_derivative']=U.asset.isin(WRAP)
U['name']=U.asset.map(am)
U.to_parquet(D+'universe/mcap_panel_long.parquet',compression='zstd')
# daily rank among all and ex stable/wrapped
U['rank_all']=U.groupby('time').mcap.rank(ascending=False,method='first')
core=U[~U.is_stable&~U.is_wrapped_or_derivative&~U.is_testnet&~U.is_chain_dup].copy()
core['rank_core']=core.groupby('time').mcap.rank(ascending=False,method='first')
top=core[core.rank_core<=150].merge(U[['time','asset','rank_all']],on=['time','asset'],how='left',suffixes=('','_x'))
top=top[['time','asset','name','rank_core','rank_all','mcap','mcap_src','price','volume_usd']].rename(columns={'rank_all':'rank_incl_stables'})
top['rank_incl_stables']=top['rank_incl_stables'].astype('int32');top['rank_core']=top['rank_core'].astype('int32')
top=top.sort_values(['time','rank_core'])
top.to_parquet(D+'universe/pit_top150_daily.parquet',compression='zstd')
print(len(top),top.time.min(),top.time.max())
# snapshots
for y in range(2014,2027):
    t=pd.Timestamp(f'{y}-01-01',tz='UTC'); s=top[(top.time==t)&(top.rank_core<=100)]
    print(y,len(s),s.asset.head(8).tolist(), int(U[U.time==t].asset.nunique()))
pd.DataFrame(cov,columns=['asset','first_any','last_any','rows','first_mcap']).to_parquet(D+'universe/cm_asset_coverage.parquet')
