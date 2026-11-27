import numpy as np, pandas as pd
from cre.data import load_ohlcv, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import h02_tsmom_voltarget as h
from cre.risk import RiskLimits
P={"L":30,"target_vol":0.6}
lo,hi=SPLITS.bounds("validation")
rows=[]
for cap in (10000,50000,100000):
  for pre in ("firi","kraken_base","kraken_10k"):
    for lim in ("throttle10/20/30","no_throttle"):
      ms=[]
      for a in ("BTC","ETH"):
        df=visible_until(load_ohlcv(a,"1d"),"validation",SPLITS); fx=fx_series(df.index)
        L=h.LIMITS if lim.startswith("thr") else RiskLimits(dd_limits=(9,9,9),kill_cooldown_bars=30)
        pos=h.signal(df,P,L)
        cfg=BacktestConfig(capital_nok=cap,cost=get_preset(pre),seed=0)
        ms.append(summarize(run_backtest(df,pos,cfg,fx=fx,start=lo,end=hi)))
      rows.append((cap,pre,lim,np.mean([m["net_cagr"] for m in ms]),np.mean([m["sharpe"] for m in ms]),np.mean([m["max_drawdown"] for m in ms])))
for r in rows: print("| %d | %s | %s | %.3f | %.2f | %.3f |"%r)
