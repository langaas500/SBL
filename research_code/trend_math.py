import numpy as np
rng=np.random.default_rng(1)
T=365*8; N=300; sig=0.60/np.sqrt(365); mu=0.40/365
def tdraw(n,df=4): return rng.standard_t(df,n)/np.sqrt(df/(df-2))
def gbm(): return mu-0.5*sig**2+sig*rng.standard_normal(T)
def ar1(phi):
    def f():
        e=sig*rng.standard_normal(T); r=np.zeros(T); m=mu-0.5*sig**2
        for t in range(1,T): r[t]=m*(1-phi)+phi*r[t-1]+e[t]*np.sqrt(1-phi**2)
        return r
    return f
def regime(trend=0.0030):
    def f():
        s=1; r=np.zeros(T)
        for t in range(T):
            if rng.random()<1/120: s=-s
            r[t]=s*trend+sig*rng.standard_normal()*0.95
        return r
    return f
def ou(theta=0.05):
    def f():
        x=0; r=np.zeros(T)
        for t in range(T):
            dx=-theta*x+sig*rng.standard_normal(); x+=dx; r[t]=dx
        return r
    return f
def sma_sig(r,n):
    p=np.exp(np.cumsum(r)); ma=np.convolve(p,np.ones(n)/n,'full')[:T]; ma[:n]=np.nan
    s=(p>ma).astype(float); s[:n]=0
    return np.r_[0,s[:-1]]   # lag one bar
def stats(r,pos,fee=0.0025):
    c=np.abs(np.diff(np.r_[0,pos]))*fee
    sr=pos*(np.exp(r)-1)-c
    eq=np.cumprod(1+sr); dd=(eq/np.maximum.accumulate(eq)-1).min()
    sh=sr.mean()/sr.std()*np.sqrt(365) if sr.std()>0 else 0
    return sh,dd,eq[-1]**(365/T)-1
def trades(r,pos,fee=0.0025):
    out=[];t=0
    while t<T:
        if pos[t]==1:
            u=t
            while u<T and pos[u]==1: u+=1
            out.append(np.exp(r[t:u].sum())*(1-fee)**2-1); t=u
        else: t+=1
    return np.array(out)
def hurst(r):
    ms=[1,2,4,8,16,32]; v=[]
    for m in ms:
        k=len(r)//m; v.append(r[:k*m].reshape(k,m).sum(1).var())
    return np.polyfit(np.log(ms),np.log(v),1)[0]/2
def vr(r,q=10):
    a=r-r.mean(); s=np.array([a[i:i+q].sum() for i in range(len(a)-q+1)])
    return s.var()/(q*a.var())
# usage: for each process f in {gbm, ar1(0.15), regime(), ou()} run 60 paths:
#   r=f(); pos=sma_sig(r,100); bh=stats(r,np.ones(T)); st=stats(r,pos); tr=trades(r,pos)
#   win=(tr>0).mean(); payoff=tr[tr>0].mean()/-tr[tr<=0].mean(); PF=tr[tr>0].sum()/-tr[tr<=0].sum()
# OU half-life: b=np.polyfit(x[:-1],np.diff(x),1)[0]; hl=np.log(2)/-np.log(1+b)
# Full script: /tmp/claude-0/-home-user-SBL/511211e8-075d-54c5-bbf1-3788c48e7f31/scratchpad/q.py