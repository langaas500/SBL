import numpy as np, itertools
from scipy.stats import norm
g=0.5772156649
def psr(sr,sr0,T,sk,ku): return norm.cdf((sr-sr0)*np.sqrt(T-1)/np.sqrt(1-sk*sr+(ku-1)/4*sr**2))
def mintrl(sr,sr0,sk,ku,a=0.05): return 1+(1-sk*sr+(ku-1)/4*sr**2)*(norm.ppf(1-a)/(sr-sr0))**2
def emax(N,v): return np.sqrt(v)*((1-g)*norm.ppf(1-1/N)+g*norm.ppf(1-1/(N*np.e)))
P=365
# Years needed (daily data), per-period SR = annual/sqrt(P)
for sra in (0.5,1.0):
    for name,sk,ku in (("normal",0,3),("fat tails",-0.5,12)):
        print(sra,name,round(mintrl(sra/np.sqrt(P),0,sk,ku)/P,2),"years")
# Deflated Sharpe: SR0 from N trials, then PSR against SR0
for N in (1,10,100,1000):
    sr0a=0 if N==1 else emax(N,0.5**2)
    for sra,Y in ((1.0,3),(1.0,5),(1.5,3),(2.0,3)):
        print(N,round(sr0a,3),sra,Y,round(psr(sra/np.sqrt(P),sr0a/np.sqrt(P),Y*P,-0.5,12),3))
def holm(p,a=.05):
    p=np.array(p);o=np.argsort(p);m=len(p);rej=np.zeros(m,bool)
    for i,j in enumerate(o):
        if p[j]<=a/(m-i): rej[j]=True
        else: break
    return rej
rng=np.random.default_rng(1)
def cscv(M,S=16):
    T,N=M.shape;T=T//S*S;M=M[:T];blocks=np.split(M,S);cnt=tot=0
    sr=lambda X:X.mean(0)/X.std(0)
    for c in itertools.combinations(range(S),S//2):
        tr=np.vstack([blocks[i] for i in c]);te=np.vstack([blocks[i] for i in range(S) if i not in c])
        n=np.argmax(sr(tr));r=(sr(te).argsort().argsort()[n]+1)/(N+1)
        cnt+=np.log(r/(1-r))<=0;tot+=1
    return cnt/tot
def bsb(x,L,B=2000):
    n=len(x);k=int(np.ceil(n/L));out=[]
    for _ in range(B):
        st=rng.integers(0,n,k);idx=((st[:,None]+np.arange(L))%n).ravel()[:n];y=x[idx]
        out.append(y.mean()/y.std()*np.sqrt(365))
    return np.percentile(out,[2.5,97.5])