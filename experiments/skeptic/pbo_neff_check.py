"""Skeptic: independent CSCV PBO on ALL columns (and seeded subsamples), eigen N_eff, lag-adjusted SR of top configs."""
import glob, itertools, numpy as np, pandas as pd
from scipy import stats as sps
fs=sorted(f for f in glob.glob('/home/user/SBL/experiments/search/*.parquet') if f.count('.')==1)
arrs=[];cols=[]
for f in fs:
    d=pd.read_parquet(f); fam=f.split('/')[-1][:-8]; arrs.append(d.values); cols+=[f"{fam}:{c}" for c in d.columns]
a=np.concatenate(arrs,1).astype(np.float64); T,N=a.shape
S=16; edges=np.linspace(0,T,S+1).astype(int)
def pbo(x,seed=0):
    S1=np.stack([x[edges[i]:edges[i+1]].sum(0) for i in range(S)]); S2=np.stack([(x[edges[i]:edges[i+1]]**2).sum(0) for i in range(S)])
    cnt=np.diff(edges).astype(float); combos=np.array(list(itertools.combinations(range(S),S//2)))
    C=len(combos); M=np.zeros((C,S)); M[np.arange(C)[:,None],combos]=1; Mo=1-M
    nI=M@cnt; nO=Mo@cnt; n=x.shape[1]; lam=[]; isb=[];oob=[]
    def sr(Mx,nc,s,e):
        sm=Mx[s:e]@S1; sq=Mx[s:e]@S2; nn=nc[s:e,None]; mu=sm/nn; sd=np.sqrt(np.maximum(sq/nn-mu*mu,0)); return np.where(sd>1e-14,mu/np.where(sd>1e-14,sd,1),0)
    for s in range(0,C,128):
        e=min(C,s+128); si=sr(M,nI,s,e); so=sr(Mo,nO,s,e); b=si.argmax(1); r=np.arange(len(b)); bo=so[r,b]
        less=(so<bo[:,None]).sum(1); eq=(so==bo[:,None]).sum(1); om=(less+(eq+1)/2)/(n+1); lam+=list(np.log(om/(1-om))); isb+=list(si[r,b]); oob+=list(bo)
    lam=np.array(lam); return (lam<=0).mean(), np.mean(isb)*np.sqrt(365), np.mean(oob)*np.sqrt(365)
print("PBO all N:",pbo(a))
rng=np.random.default_rng(7)
for k in range(3):
    c=rng.choice(N,20000,replace=False); print("PBO subsample seed",k,pbo(a[:,c]))
# dedup + exclude constant
sd=a.std(0); ok=sd>1e-14; h=pd.util.hash_pandas_object(pd.DataFrame(a[:,ok]).T,index=False).values
_,ui=np.unique(h,return_index=True); print("PBO unique non-const",pbo(a[:,ok][:,ui]), len(ui))
# per-family PBO with all columns of family
fam=np.array([c.split(':')[0] for c in cols])
for f in np.unique(fam): print(f,"PBO",round(pbo(a[:,fam==f])[0],3))
# eigen N_eff on unique non-constant columns, standardized
X=a[:,ok][:,ui]; X=X-X.mean(0); X/=np.linalg.norm(X,axis=0)
lam=np.clip(np.linalg.eigvalsh(X@X.T),0,None); print("eig PR",lam.sum()**2/(lam**2).sum(),"n for 90% var",(np.cumsum(lam[::-1])/lam.sum()<0.9).sum()+1, "n for 99%",(np.cumsum(lam[::-1])/lam.sum()<0.99).sum()+1)
# lag-adjusted t-stat of top configs
sr=a.mean(0)/np.where(sd>0,sd,1)
top=np.argsort(-sr)[:10]
for j in top:
    x=a[:,j]; z=x-x.mean(); g=(z*z).mean(); s=g
    for k in range(1,11): s+=2*(1-k/11)*(z[k:]*z[:-k]).mean()
    print(cols[j],"SR ann %.2f"%(sr[j]*np.sqrt(365)),"t_iid %.2f"%(sr[j]*np.sqrt(T)),"t_NW %.2f"%(x.mean()/np.sqrt(s/T)),"nonzero days",int((x!=0).sum()))
