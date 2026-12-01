"""Skeptic (cost/tax/realism lens). Reads stored matrices only (search window <=2023-12-31). No cre.* imports.
1 turnover audit  2 recost grid  3 drift-rebalance cost for fractional single-asset configs  4 NOK vs USD  5 finalist re-run"""
import sys, glob, numpy as np, pandas as pd
from scipy import stats as sps
sys.path.insert(0,'/home/user/SBL/experiments/skeptic'); from indep_lib import load, CAL
R='/home/user/SBL/experiments/search/'; C0=0.009; ann=np.sqrt(365)
fams=["trend","momentum_vol","mean_reversion","vol_regime","derivs_signals","onchain_macro","cross_section","calendar_flow","ml_combo","allocation_overlays"]
grid=[0,0.0045,0.009,0.0135,0.018,0.027]
best={g:[-9,None] for g in grid}; beat={g:0 for g in grid}; N=0
SRVM=0.623327
allsr=[];allid=[];allpsr=[]
print("== 1 turnover audit ==")
for f in fams:
    ret=pd.read_parquet(R+f+'.parquet').astype('float64'); to=pd.read_parquet(R+f+'.turnover.parquet').astype('float64'); ex=pd.read_parquet(R+f+'.exposure.parquet').astype('float64')
    assert ret.index.max()<=pd.Timestamp('2023-12-31 23:59',tz=ret.index.tz)
    gross=ret+to*C0
    dE=ex.diff().abs().fillna(ex.abs())
    under=(to.values<dE.values-1e-4)
    cfg_under=under.any(0)
    # entry-from-cash: first-day turnover
    print(f"{f:20s} N={ret.shape[1]:6d} cfgs with turnover<|dExposure| on some day: {cfg_under.sum():5d}  total turnover {to.values.sum():.0f}  total|dE| {dE.values.sum():.0f}  max shortfall {(dE.values-to.values).max():.3f}")
    # 2 recost
    for g in grid:
        net=gross-to*g
        m=net.mean().values; s=net.std(ddof=1).values; ok=s>1e-14
        sr=np.where(ok,m/np.where(ok,s,1),-9)*ann
        i=int(sr.argmax())
        if sr[i]>best[g][0]: best[g]=[sr[i],ret.columns[i]]
        beat[g]+=int((sr>SRVM).sum())
    N+=ret.shape[1]
print("== 2 recost grid (cost per side) : best Sharpe, id, #configs beating vm B&H SR 0.623 ==")
for g in grid: print(f"c={g:.4f} best SR {best[g][0]:.2f} {best[g][1]}  n_beat_vm {beat[g]} of {N}")
