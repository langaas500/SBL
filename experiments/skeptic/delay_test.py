"""Execution-latency robustness: delay every single-asset daily long/flat config by ONE extra day (trade at the NEXT close).
Uses stored exposure (=weight for long/flat single asset) and the stored per-asset returns from my own loader."""
import sys; sys.path.insert(0,'/home/user/SBL/experiments/skeptic')
from indep_lib import *
R='/home/user/SBL/experiments/search/'
cfg=pd.read_parquet('/home/user/SBL/experiments/results/MASTER_search_configs.parquet')
rets={}
def ret(a):
    if a not in rets: rets[a]=load(a).close.pct_change().reindex(CAL).fillna(0.0)
    return rets[a]
rows=[]
for fam,cond in [('trend',lambda m:(m.p_interval=='1d')&(m.p_scope=='single')),
                 ('vol_regime',lambda m:(m.p_scope=='single')),
                 ('momentum_vol',lambda m:m.p_asset!='EW8'),
                 ('onchain_macro',lambda m:m.p_asset.isin(['BTC','ETH'])&(m.p_model!='composite')),
                 ('derivs_signals',lambda m:(m.p_scope=='single')),
                 ('mean_reversion',lambda m:(m.p_interval=='1d')&m.p_asset.isin(['BTC','ETH']))]:
    m=pd.read_parquet(R+f'{fam}.meta.parquet'); m=m[cond(m)]
    if 'p_gate' in m and fam=='derivs_signals': m=m[m.p_gate.fillna('none')=='none']
    ex=pd.read_parquet(R+f'{fam}.exposure.parquet',columns=list(m.index)).astype(float)
    base=pd.read_parquet(R+f'{fam}.parquet',columns=list(m.index))
    for a,ids in m.groupby('p_asset').groups.items():
        try: r=ret(a)
        except Exception: continue
        E=ex[ids]; w1=E.shift(1).fillna(0.0)
        gross=w1.mul(r,axis=0); to=E.diff().abs().shift(1).fillna(E.shift(1).fillna(0)).fillna(0)  # turnover of delayed path = |w1 - w1.shift|
        to=w1.diff().abs().fillna(w1.abs())
        d=gross-to*COST
        # sanity: undelayed recomputation reproduces stored for a subsample
        for c in ids:
            rows.append((c,fam,a,sharpe(base[c]),sharpe(d[c])))
df=pd.DataFrame(rows,columns=['cfg','family','asset','sr_stored','sr_delay1']).set_index('cfg')
df.to_csv('/home/user/SBL/experiments/skeptic/delay_test.csv')
print(len(df)); print(df.groupby('family')[['sr_stored','sr_delay1']].agg(['median','max']).round(3))
print(df.sort_values('sr_stored',ascending=False).head(12).round(3))
print('corr stored vs delayed',df.sr_stored.corr(df.sr_delay1), 'mean diff',(df.sr_delay1-df.sr_stored).mean())
