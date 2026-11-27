"""DESCRIPTIVE sensitivity on VALIDATION only for h04 (params fixed by TRAIN selection; never feeds the verdict)."""
import numpy as np
from cre.data import load_ohlcv, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import h04_vol_breakout_regime as h
from cre.risk import RiskLimits, apply_risk
P = {"N": 50, "R": 0, "k": 1.0, "squeeze": 0}
lo, hi = SPLITS.bounds("validation")
def single(l): return RiskLimits(dd_limits=(l, l + 1e-9, l + 2e-9), dd_scales=(0.0, 0.0, 0.0), kill_cooldown_bars=30)
VAR = {"none": None, "throttle10/20/30": RiskLimits(kill_cooldown_bars=30),
       "kill10": single(.10), "kill20": single(.20), "kill30": single(.30)}
print("| capital NOK | preset | overlay | net CAGR | Sharpe | maxDD |\n|---|---|---|---|---|---|")
for cap in (10000, 50000, 100000):
  for pre in ("firi", "kraken_base", "kraken_10k"):
    for name, L in VAR.items():
      if cap != 100000 and name != "none": continue
      if pre != "firi" and name not in ("none",): continue
      ms = []
      for a in ("BTC", "ETH"):
        df = visible_until(load_ohlcv(a, "1d"), "validation", SPLITS); fx = fx_series(df.index)
        pos = h.signal(df, P)
        if L is not None: pos = apply_risk(pos, df["close"], L)
        ms.append(summarize(run_backtest(df, pos, BacktestConfig(capital_nok=cap, cost=get_preset(pre), seed=0), fx=fx, start=lo, end=hi)))
      print("| %d | %s | %s | %.3f | %.2f | %.3f |" % (cap, pre, name, *[np.mean([m[k] for m in ms]) for k in ("net_cagr", "sharpe", "max_drawdown")]))
