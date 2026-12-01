"""Drift-rebalance cost: search gross = w_t*r_t (daily constant-weight) but charges only |w_t - w_{t-1}|. For single-asset FRACTIONAL
weights the weight drifts to w(1+r)/(1+w r) over the day and must be traded back. Recompute exact extra turnover and net Sharpe."""
import sys, numpy as np, pandas as pd
sys.path.insert(0,'/home/user/SBL/experiments/skeptic'); from indep_lib import load, CAL
R='/home/user/SBL/experiments/search/'; ann=np.sqrt(365); C0=0.009
conds={'trend':lambda m:(m.p_interval=='1d')&(m.p_scope=='single'),
 'vol_regime':lambda m:(m.p_scope=='single'),
 'momentum_vol':lambda m:m.p_asset!='EW8',
 'derivs_signals':lambda m:(m.p_scope=='single'),
 'onchain_macro':lambda m:m.p_asset.isin(['BTC','ETH'])&(m.p_model!='composite')}
rets={}
def ret(a):
    if a not in rets: rets[a]=load(a).close.pct_change().reindex(CAL).fillna(0.0)
    return rets[a]
rows=[]
for fam,cond in conds.items():
    m=pd.read_parquet(R+f'{fam}.meta.parquet'); m=m[cond(m)]
    ex=pd.read_parquet(R+f'{fam}.exposure.parquet',columns=list(m.index)).astype('float64')
    nt=pd.read_parquet(R+f'{fam}.parquet',columns=list(m.index)).astype('float64')
    for a,ids in m.groupby('p_asset').groups.items():
        try: r=ret(a)
        except Exception: continue
        E=ex[ids]; w=E.clip(upper=1.0)
        drifted=w.mul(1+r,axis=0).div(1+w.mul(r,axis=0))
        trade=(w.shift(-1)-drifted).abs().fillna(0.0)          # actual trade at end of day t to reach w_{t+1}
        charged=(w.shift(-1)-w).abs().fillna(0.0)
        extra=(trade-charged)                                   # may be negative (drift helps)
        # extra cost on day t+1's account: apply shift(1)
        net2=nt[ids]-extra.shift(1).fillna(0.0)*C0
        for c in ids:
            x0=nt[c].values; x1=net2[c].values
            if x0.std(ddof=1)<1e-14: continue
            rows.append((c,fam,a,x0.mean()/x0.std(ddof=1)*ann,x1.mean()/x1.std(ddof=1)*ann,float(extra[c].clip(lower=0).sum()),float(((E[c]>1e-9)&(E[c]<0.999)).mean())))
d=pd.DataFrame(rows,columns=['id','fam','asset','sr0','sr_drift','extra_turn','frac_days']).set_index('id')
d['dsr']=d.sr_drift-d.sr0
fr=d[d.frac_days>0.05]
print('single-asset configs examined',len(d),'with fractional exposure >5% days',len(fr))
print('Sharpe change (drift cost) among fractional: mean %.3f median %.3f min %.3f'%(fr.dsr.mean(),fr.dsr.median(),fr.dsr.min()))
print('max sr0 all %.3f -> sr_drift max all %.3f'%(d.sr0.max(),d.sr_drift.max()))
print(d.sort_values('sr_drift',ascending=False).head(8))
print(fr.sort_values('sr_drift',ascending=False).head(8))
print('n with sr>0.623 before/after (all):',(d.sr0>0.6233).sum(),(d.sr_drift>0.6233).sum())
d.to_csv('/home/user/SBL/experiments/skeptic/cost/drift_cost.csv')
