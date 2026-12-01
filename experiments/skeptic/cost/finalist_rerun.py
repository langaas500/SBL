"""Mechanical re-run of the MASTER finalist rule from the stored net-return matrices (own code). Reports the DSR gates for N_raw,
N_eff in {86077 (ONC fallback), 10.9 (eigen)}, plus cost-lens variants (rule untouched; variants are DIAGNOSTIC)."""
import numpy as np, pandas as pd
from scipy import stats as sps
R='/home/user/SBL/experiments/search/'; ann=np.sqrt(365); G=0.5772156649015329
fams=["trend","momentum_vol","mean_reversion","vol_regime","derivs_signals","onchain_macro","cross_section","calendar_flow","ml_combo","allocation_overlays"]
A=[];ids=[]
for f in fams:
    d=pd.read_parquet(R+f+'.parquet'); assert d.index.max()<=pd.Timestamp('2023-12-31 23:59',tz=d.index.tz)
    A.append(d.values.astype('float64')); ids+=list(d.columns)
A=np.concatenate(A,1); T,N=A.shape; print('T',T,'N',N)
m=A.mean(0); s=A.std(0,ddof=1); ok=s>1e-14
sr=np.where(ok,m/np.where(ok,s,1),0.0)
V=sr.var(ddof=1)                       # rule: cross-sectional variance of per-period Sharpe, all configs
print('V',V,'(stored 2.040e-2)  best ann SR',sr.max()*ann,ids[int(sr.argmax())])
emax=lambda n,v:np.sqrt(v)*((1-G)*sps.norm.ppf(1-1/n)+G*sps.norm.ppf(1-1/(n*np.e)))
z=(A-m)/np.where(ok,s,1); sk=(z**3).mean(0); ku=(z**4).mean(0)
def dsr(s0):
    den=np.sqrt(np.clip(1-sk*sr+(ku-1)/4*sr**2,1e-12,None)); return sps.norm.cdf((sr-s0)*np.sqrt(T-1)/den)
for lab,n in [('N_raw',N),('N_eff ONC fallback',86077),('N_eff eigen',10.9)]:
    s0=emax(n,V); d=dsr(s0); print(f'{lab:20s} E[max]ann {s0*ann:6.2f}  max DSR {d.max():.3g}  #DSR>0.95 {(d>0.95).sum()}')
cfg=pd.read_parquet('/home/user/SBL/experiments/results/MASTER_search_configs.parquet')
d=dsr(emax(N,V)); print('max |DSR_raw - stored|',np.abs(d-cfg.dsr_raw.values).max(), ' stored candidates',int(cfg.candidate.sum()))
# diagnostics: even with null-calibrated V=1/(T-1) (pure sampling variance) and N_raw
for lab,n,v in [('V=1/(T-1),N_raw',N,1/(T-1)),('V=1/(T-1),N_eff=10.9',10.9,1/(T-1)),('V=1/(T-1),N=100',100,1/(T-1))]:
    s0=emax(n,v); dd=dsr(s0); print(f'{lab:24s} E[max]ann {s0*ann:5.2f} best-DSR {dd.max():.3f} #>0.95 {(dd>0.95).sum()}')
# cost-lens: top-SOL configs' t-stat, Bonferroni
i=int(sr.argmax()); t=sr[i]*np.sqrt(T); print('best t',t,'p one-sided',1-sps.norm.cdf(t),'Bonf(N)',min(1,N*(1-sps.norm.cdf(t))))
# beats vm B&H gate counts and families of the beaters
print('beats vm (stored)',int(cfg.beats_vm.sum()))
