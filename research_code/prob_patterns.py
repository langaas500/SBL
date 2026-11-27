import numpy as np
from scipy import stats
c=0.014
# Fundamental law
for ic in (0.02,0.05,0.10):
    print(ic,[(n,round(ic*np.sqrt(n),2)) for n in (4,12,52,250,1000)])
# IC <-> hit rate (sign forecast, Gaussian)
for ic in (0.02,0.05,0.10): print(ic,'hit',round(0.5+ic/(2*np.sqrt(2/np.pi)),4))
# Breakeven hit rate after round-trip cost
for W,L in [(0.03,0.03),(0.05,0.05),(0.10,0.05),(0.10,0.10),(0.2,0.1)]:
    print(W,L,'p*=',round((L+c)/(W+L),3))
# Net annual Sharpe of W=L=5% strategy with n trades/yr
def sharpe(p,W,L,n):
    mu=p*W-(1-p)*L-c
    var=p*W**2+(1-p)*L**2-(p*W-(1-p)*L)**2
    return mu/np.sqrt(var)*np.sqrt(n)
for p in (0.5,0.55,0.6,0.65,0.7):
    print(p,[(n,round(sharpe(p,.05,.05,n),2)) for n in (6,12,24,50)])
# Breakeven IC by holding period (daily sigma 3%)
for h in (1,7,30,90): print(h,round(c/(0.03*np.sqrt(h)*0.798),3))
# Detectability
for ic in (0.02,0.05,0.10): print('T for t=2',ic,int((2/ic)**2))
for S in (0.3,0.5,1,1.5): print('years for t=2',S,round((2/S)**2,1))
# Bayesian hit-rate posterior (17 wins / 30 trades, Beta(1,1))
a,b=18,14; print(1-stats.beta.cdf(.5,a,b),1-stats.beta.cdf(.64,a,b))
# Shrinkage of IC under N(0,tau^2) prior
for T in (250,1000):
    for tau in (0.02,0.05): print(T,tau,round(tau**2/(tau**2+1/T),2))
# Multiple-testing: expected max null Sharpe over 4y
rng=np.random.default_rng(0)
for K in (10,100,1000): print(K,round(rng.normal(0,0.5,(2000,K)).max(1).mean(),2))
# Kalman local-level steady state gain
for q in (1e-4,1e-3,1e-2):
    P=0.5*(q+np.sqrt(q*q+4*q)); print(q,round(P/(P+1),3))
# Effective breadth with correlated assets
for n,rho in [(10,.7),(20,.7)]: print(n,round(n/(1+(n-1)*rho),2))