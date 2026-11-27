import numpy as np
rng=np.random.default_rng(1)
vol=0.6; T=3; n=365*T; dt=1/365; N=40000
def paths(sr,df=None,conv='arith'):
    mu=sr*vol
    ml=mu-vol**2/2 if conv=='arith' else mu
    if df is None: z=rng.standard_normal((N,n))
    else: z=rng.standard_t(df,(N,n))/np.sqrt(df/(df-2))
    return np.cumsum(ml*dt+vol*np.sqrt(dt)*z,axis=1)
def mdd(x):
    x=np.concatenate([np.zeros((x.shape[0],1)),x],1)
    return 1-np.exp((x-np.maximum.accumulate(x,1)).min(1))
for conv in ['arith','log']:
  for sr in [0,.5,1]:
    for df in [None,4]:
        m=mdd(paths(sr,df,conv))
        print(conv,sr,df,(m>.3).mean(),np.median(m),(m>.5).mean())
def stop(sr,dd,mode,df=4,cool=90,yrs=3,N=4000):
    mu=sr*vol-vol**2/2; n=365*yrs
    z=rng.standard_t(df,(N,n))/np.sqrt(df/(df-2)); r=mu*dt+vol*np.sqrt(dt)*z
    out=[];trades=[]
    for i in range(N):
        eq=1;pk=1;inn=True;c=0;k=0
        for t in range(n):
            if inn:
                eq*=np.exp(r[i,t]); pk=max(pk,eq)
                if eq<pk*(1-dd): inn=False;c=cool;k+=1
            else:
                c-=1
                if c<=0 and mode=='cool': inn=True;pk=eq
        out.append(eq);trades.append(k)
    o=np.array(out)
    return o.mean()**(1/yrs)-1, np.exp(np.log(o).mean()/yrs)-1, np.median(o),(o<1).mean(),np.mean(trades)
for sr in [0,.5,1]:
  for dd in [.15,.25,.35]:
    for mode in ['cool','never']:
      print(sr,dd,mode,stop(sr,dd,mode))
# Closed form: P(max of BM drift m, vol s over [0,T] >= a)
from scipy.stats import norm
def p_hit(a,m,s,T):
    st=s*np.sqrt(T)
    return 1-norm.cdf((a-m*T)/st)+np.exp(2*m*a/s**2)*norm.cdf((-a-m*T)/st)
# Gaussian ES
def es_normal(mu,sig,a=.975): return -mu+sig*norm.pdf(norm.ppf(a))/(1-a)
