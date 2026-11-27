"""DESCRIPTIVE sensitivity on VALIDATION only for h08 (params fixed by TRAIN selection; never feeds the verdict).
TEST was not reached, so no TEST sensitivity exists. Includes buy-and-hold (always long) rows for reference."""
import numpy as np
import pandas as pd
from cre.data import load_ohlcv, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import h08_onchain_funding_liq as h
from cre.risk import RiskLimits, apply_risk

P = {"mode": "flow", "n": 30, "p": 0.9}       # TRAIN-selected
lo, hi = SPLITS.bounds("validation")
def single(l): return RiskLimits(dd_limits=(l, l + 1e-9, l + 2e-9), dd_scales=(0.0, 0.0, 0.0), kill_cooldown_bars=30)
VAR = {"none": None, "throttle10/20/30": RiskLimits(kill_cooldown_bars=30), "kill10": single(.10), "kill20": single(.20), "kill30": single(.30)}
print("| strategy | capital NOK | preset | overlay | net CAGR | Sharpe | maxDD |\n|---|---|---|---|---|---|---|")
for strat in ("h08 flow(30,0.9)", "buy&hold"):
  for cap in (10000, 50000, 100000):
    for pre in ("firi", "kraken_base", "kraken_10k"):
      for name, L in VAR.items():
        if cap != 100000 and name != "none": continue
        if pre != "firi" and name != "none": continue
        if strat == "buy&hold" and name not in ("none",): continue
        ms = []
        for a in ("BTC", "ETH"):
          df = visible_until(load_ohlcv(a, "1d"), "validation", SPLITS); fx = fx_series(df.index)
          pos = h.signal(df, P) if strat.startswith("h08") else pd.Series(1.0, index=df.index)
          if L is not None: pos = apply_risk(pos, df["close"], L)
          ms.append(summarize(run_backtest(df, pos, BacktestConfig(capital_nok=cap, cost=get_preset(pre), seed=0), fx=fx, start=lo, end=hi)))
        print("| %s | %d | %s | %s | %.3f | %.2f | %.3f |" % (strat, cap, pre, name, *[np.mean([m[k] for m in ms]) for k in ("net_cagr", "sharpe", "max_drawdown")]))
