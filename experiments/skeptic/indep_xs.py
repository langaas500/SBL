import sys,re; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
R='/home/user/SBL/experiments/search/'
XS=pd.read_parquet(R+'cross_section.parquet')
src=open('/home/user/SBL/cre/search/families/cross_section.py').read()
KR=set(re.findall(r"'([a-z0-9_]+)'", src[src.index('KRAKEN = ('):src.index('# pick sets')]))   # frozen list constant only
u=pd.read_parquet(D+'/universe/pit_top150_daily.parquet'); u=u[u.time<=END]            # hard truncation
rank=u.pivot(index='time',columns='asset',values='rank_core'); vol=u.pivot(index='time',columns='asset',values='volume_usd')
cols=sorted(rank.columns)
px={}
for a in cols:
    try:
        cm=pd.read_parquet(f'{D}/coinmetrics/{a}.parquet')
    except FileNotFoundError: continue
    s=cm['PriceUSD'].fillna(cm['ReferenceRateUSD']) if 'ReferenceRateUSD' in cm else cm['PriceUSD']
    px[a]=s
idx=pd.date_range(pd.Timestamp('2016-01-01',tz='UTC'),END,freq='1D')
raw=pd.DataFrame(px).reindex(idx)[[c for c in cols if c in px]]
cols=list(raw.columns)
rank=rank.reindex(idx)[cols]; vol=vol.reindex(idx)[cols]
r=raw.pct_change(fill_method=None); r=r.where(~(r>9),0.0).fillna(0.0)
P=np.exp(np.log1p(r).cumsum()).where(raw.notna())
floor=(vol.rolling(30,min_periods=20).median()>=1e6)
priced=raw.notna()
def run(sortL, U, k, rebal, gate, venue='kraken', start_shift=0):
    vm=np.array([c in KR for c in cols]) if venue=='kraken' else np.ones(len(cols),bool)
    score=(P/P.shift(sortL)-1).where(priced)
    rk=rank.where(pd.DataFrame(np.broadcast_to(vm,rank.shape),index=idx,columns=cols)&priced)
    wr=rk.rank(axis=1,method='first')
    elig=(wr<=U)&priced&floor
    btc=raw['btc']; g=(btc>btc.rolling(100).mean()).fillna(False)
    days=(idx-pd.Timestamp('1970-01-01',tz='UTC')).days
    w=pd.Series(0.0,index=cols); first=True; prev_g=False
    held=[]; to=[]
    d0=list(idx).index(START-pd.Timedelta(days=1))   # decision on 2017-12-31 for day 2018-01-01
    held_rows={}; turn_rows={}
    ev=elig.to_numpy(); sc=score.to_numpy(); rv=r.to_numpy()
    wv=np.zeros(len(cols))
    names=np.array(cols)
    for d in range(d0, len(idx)-1):
        # w = drifted weights before decision at close d
        gate_on=bool(g.iloc[d]) if gate!='none' else True
        refresh = (days[d]%rebal==0) or d==d0 or (gate_on and not prev_g)
        tgt=wv.copy()
        if not gate_on:
            tgt=np.zeros(len(cols))
        elif refresh:
            ok=np.where(ev[d] & np.isfinite(sc[d]))[0]
            tgt=np.zeros(len(cols))
            if len(ok):
                order=sorted(ok, key=lambda i:(-sc[d][i], names[i]))
                pick=order[:k]; tgt[pick]=1.0/k
        turn=np.abs(tgt-wv).sum()
        wv=tgt; prev_g=gate_on
        rn=rv[d+1]; gross=(wv*rn).sum()
        held_rows[idx[d+1]]=gross; turn_rows[idx[d+1]]=turn
        wv=wv*(1+rn)/(1+gross) if (1+gross)>0 else wv
    gs=pd.Series(held_rows); ts=pd.Series(turn_rows)
    return (gs-ts*COST).reindex(CAL).fillna(0.0)
mine=run(7,20,3,30,'btc_ma100')
st=XS['cross_section:00189'].reindex(CAL)
print('cross_section:00189 mine SR',sharpe(mine),'stored',sharpe(st),'maxdiff',(mine-st).abs().max(),'corr',mine.corr(st), 'ndiff',int(((mine-st).abs()>1e-9).sum()))
