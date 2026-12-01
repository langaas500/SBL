"""Independent skeptic check (statistical method lens). Re-derives E[max SR], DSR, N_eff, bootstrap max-Sharpe null from
experiments/search/*.parquet only. No project stats code imported. Read-only."""
import glob, numpy as np, pandas as pd, sys
from scipy import stats as sps
G=0.5772156649015329
def emax(n,v): return np.sqrt(v)*((1-G)*sps.norm.ppf(1-1/n)+G*sps.norm.ppf(1-1/(n*np.e))) if n>1 else 0.0
fs=sorted(f for f in glob.glob('/home/user/SBL/experiments/search/*.parquet') if f.count('.')==1)
cols=[];arrs=[]
for f in fs:
    d=pd.read_parquet(f); fam=f.split('/')[-1][:-8]
    assert d.index.max()<=pd.Timestamp('2023-12-31',tz=d.index.tz)
    arrs.append(d.values.astype(np.float64)); cols+= [f"{fam}:{c}" for c in d.columns]
a=np.concatenate(arrs,1); T,N=a.shape; cols=np.array(cols)
m=a.mean(0); sd=a.std(0,ddof=1); ok=sd>1e-14
sr=np.where(ok,m/np.where(ok,sd,1),0.0)
ann=np.sqrt(365)
print("T,N,const",T,N,(~ok).sum())
V=sr.var(ddof=1); print("V per",V,"Vrobust",sps.median_abs_deviation(sr,scale='normal')**2)
ib=sr.argmax(); x=a[:,ib]; print("best",cols[ib],sr[ib]*ann)
sk=sps.skew(x); ku=sps.kurtosis(x,fisher=False); print("skew,kurt",sk,ku)
def dsr(s,sk,ku,s0,T): 
    den=1-sk*s+(ku-1)/4*s*s; return sps.norm.cdf((s-s0)*np.sqrt(T-1)/np.sqrt(den))
# autocorr-adjusted SR std err (Lo 2002): var(SRhat) ~ (1+ 2*sum (1-k/q)... ) -> use NW
def nw_se(x,q=10):
    z=x-x.mean(); n=len(z); g0=(z*z).mean(); s=g0
    for k in range(1,q+1): s+=2*(1-k/(q+1))*(z[k:]*z[:-k]).mean()
    return s
print("acf1..3 of best",[pd.Series(x).autocorr(k) for k in (1,2,3)])
print("NW long-run var / var:",nw_se(x)/x.var())
print("rows: active frac of best",(x!=0).mean())
for lab,n,v in [("declared N=87838,V",N,V),("unique N=81326,V",81326,V),("robust V,N",N,sps.median_abs_deviation(sr,scale='normal')**2),
                ("true-null V=1/(T-1),N",N,1/(T-1)),("true-null V,N_eff=10.9",10.9,1/(T-1)),("true-null V,N=1000",1000,1/(T-1))]:
    s0=emax(n,v); print(f"{lab:28s} E[max] ann={s0*ann:6.2f}  DSR(best)={dsr(sr[ib],sk,ku,s0,T):.3f}")
# naive PSR(0)
print("PSR0 best",dsr(sr[ib],sk,ku,0,T), "t-stat",sr[ib]*np.sqrt(T), "one-sided p",1-sps.norm.cdf(sr[ib]*np.sqrt(T)),"Bonf p",min(1,N*(1-sps.norm.cdf(sr[ib]*np.sqrt(T)))))
# demeaned joint block-bootstrap of max Sharpe (preserves cross-correlation); H0: every config true SR=0
rng=np.random.default_rng(1); B=int(sys.argv[1]) if len(sys.argv)>1 else 300
ok2=ok&((a!=0).sum(0)>=100); print('bootstrap columns (>=100 active days):',ok2.sum(),'of',N, 'observed max among them',(sr[ok2]).max()*ann)
A=a[:,ok2]; A=A-A.mean(0); A2=A*A; V0=A2.mean(0)
mean_blk=10; p=1/mean_blk; mx=[]
for b in range(B):
    new=rng.random(T)<p; new[0]=True; st=rng.integers(0,T,T); pos=np.arange(T)
    last=np.maximum.accumulate(np.where(new,pos,0)); idx=(st[last]+(pos-last))%T
    c=np.bincount(idx,minlength=T)/T
    mu=c@A; v=c@A2-mu*mu; v=v*T/(T-1)  # with zero-mean centre this is approx
    # resampled data has mean mu; centred (population) var of resample = c@A2 - mu^2
    good=v>1e-9*V0; s=np.where(good,mu/np.sqrt(np.where(good,v,1.0)),0.0); mx.append(s.max())
mx=np.array(mx)*ann
print("bootstrap null max SR ann: mean %.2f sd %.2f q95 %.2f max %.2f ; observed %.2f ; p=%.4f"%(mx.mean(),mx.std(),np.percentile(mx,95),mx.max(),sr.max()*ann,(1+(mx>=sr.max()*ann).sum())/(B+1)))
