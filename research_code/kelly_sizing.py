import numpy as np
rng=np.random.default_rng(1)
sig=0.70; days=365
def g(f,mu,s): return f*mu-0.5*f*f*s*s
# analytic fractional Kelly
for c in [0.25,0.5,0.75,1,1.5,2]:
    print(c, c*(2-c), 0.5**(2/c-1), 0.3**(2/c-1))
def sim(mu,f,T=5,n=10000,df=4):
    N=int(T*days); dt=1/days
    z=rng.standard_t(df,size=(n,N))/np.sqrt(df/(df-2))
    r=mu*dt+sig*np.sqrt(dt)*z
    w=np.log1p(np.clip(f*r,-0.999,None)); cum=np.cumsum(w,axis=1)
    dd=1-np.exp(cum-np.maximum.accumulate(cum,axis=1))
    return cum[:,-1], dd.max(axis=1)
fs=0.2/sig**2
for c in [0.25,0.5,0.75,1,1.5,2]:
    lw,md=sim(0.2,c*fs)
    cagr=np.exp(lw/5)-1
    print(c,np.median(cagr),np.percentile(cagr,5),np.mean(lw<0),np.median(md),np.percentile(md,95),np.mean(md>.5))
# estimation error
def est(mu,Test,c,n=200000):
    mh=mu+sig/np.sqrt(Test)*rng.standard_normal(n)
    f=np.clip(c*mh/sig**2,0,1)
    return np.mean(g(f,mu,sig))
for mu in [0,0.1,0.2,0.4]:
    for Test in [2,4,8,16]:
        print(mu,Test,[round(est(mu,Test,c)*100,1) for c in (1,0.5,0.25)])
# drawdown-budget c
def c_for(D,p): return 2/(1+np.log(p)/np.log(1-D))
print(c_for(0.4,0.05))