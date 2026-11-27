import numpy as np, pandas as pd
from scipy.optimize import brentq

def breakeven(f, spread=0.0):
    f = f + spread/2
    return 1/(1-f)**2 - 1

def sim(g_bh, years, e, alpha, N, c, t, tax=True):
    G = (1+g_bh)**e*(1+alpha)          # annual gross growth of strategy
    k = N if N > 0 else 1
    per = G**(1/k)                      # growth per cycle
    W, basis = 1.0, 1.0
    for _ in range(int(round(k*years))):
        W *= per
        W *= (1-c/2)*(1-c/2)            # buy+sell cost
        gain = W-basis
        if tax and gain > 0:
            W -= t*gain
        basis = W
    return W**(1/years)-1

def bh(g, years, t, tax):
    W = (1+g)**years
    if tax:
        W -= t*(W-1)
    return W**(1/years)-1

if __name__ == "__main__":
    for name, f in [("Firi", .007), ("Firi+0.3% spread", .007+.0015), ("Kraken taker", .004), ("Kraken maker", .0025)]:
        print(name, breakeven(f))
    for g in [0.15, 0.30]:
        for a in [0.0, 0.05]:
            rows = {c: {N: sim(g, 10, 0.6, a, N, c, 0.22)*100 for N in [1, 2, 4, 8, 12, 26]} for c in [.005, .008, .014, .017]}
            print(g, a); print(pd.DataFrame(rows).T.round(2))
    for g in [0.15, 0.30]:
        for c in [.008, .014, .017]:
            for N in [2, 4, 8]:
                f = lambda a: sim(g, 10, 0.6, a, N, c, 0.22)-bh(g, 10, .22, True)
                print(g, c, N, brentq(f, -0.5, 3))
