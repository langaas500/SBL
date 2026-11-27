"""DESCRIPTIVE ONLY (validation split; chosen config fixed by TRAIN selection; never feeds the verdict) + gross predictability
diagnostic on TRAIN+VALIDATION (TEST never loaded)."""
import numpy as np, pandas as pd
from cre.data import load_ohlcv_taker, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import h05_orderbook_imbalance as h
from cre.risk import RiskLimits, apply_risk
P = {"model": "flow", "n": 6, "k": 0.0, "hold": 24}
lo, hi = SPLITS.bounds("validation")
print("## Sensitivity (VALIDATION, chosen config)\n| capital NOK | preset | overlay | net CAGR | Sharpe | maxDD |\n|---|---|---|---|---|---|")
for cap in (10000, 50000, 100000):
  for pre in ("firi", "kraken_base", "kraken_10k"):
    for name, L in (("none", None), ("throttle10/20/30", RiskLimits(kill_cooldown_bars=30))):
      if cap != 100000 and (pre != "firi" or name != "none"): continue
      if pre != "firi" and name != "none": continue
      ms = []
      for a in ("BTC", "ETH"):
        df = visible_until(load_ohlcv_taker(a, "1h"), "validation", SPLITS); fx = fx_series(df.index)
        pos = h.signal(df, P)
        if L is not None: pos = apply_risk(pos, df["close"], L)
        ms.append(summarize(run_backtest(df, pos, BacktestConfig(capital_nok=cap, cost=get_preset(pre), seed=0), fx=fx, start=lo, end=hi)))
      print("| %d | %s | %s | %.3f | %.2f | %.3f |" % (cap, pre, name, *[np.mean([m[k] for m in ms]) for k in ("net_cagr", "sharpe", "max_drawdown")]))
print("\n## Gross diagnostic: corr(z_t, r_{t+1}) and mean next-1h/next-6h return (bp) when z>1 vs z<-1; TRAIN and VALIDATION only")
for sp in ("train", "validation"):
  for a in ("BTC", "ETH"):
    df = visible_until(load_ohlcv_taker(a, "1h"), sp, SPLITS)
    for n in (6, 24):
        o = h.imbalance(df, n); z = (o - o.rolling(720).mean()) / o.rolling(720).std(ddof=1)
        r1 = np.log(df.open.shift(-2) / df.open.shift(-1))     # open t+1 -> open t+2 (executable next-bar return)
        r6 = np.log(df.open.shift(-7) / df.open.shift(-1))
        m = z.notna() & r1.notna() & r6.notna() & (df.index >= (SPLITS.bounds(sp)[0] or df.index[0]))
        print("%s %s n=%d: corr(z,r1h)=%.4f  r1h|z>1=%.1fbp |z<-1=%.1fbp  r6h|z>1=%.1fbp |z<-1=%.1fbp  (N=%d, iid t-stat of corr=%.1f)" % (
            sp, a, n, np.corrcoef(z[m], r1[m])[0, 1], 1e4 * r1[m & (z > 1)].mean(), 1e4 * r1[m & (z < -1)].mean(),
            1e4 * r6[m & (z > 1)].mean(), 1e4 * r6[m & (z < -1)].mean(), m.sum(), np.corrcoef(z[m], r1[m])[0, 1] * np.sqrt(m.sum())))
