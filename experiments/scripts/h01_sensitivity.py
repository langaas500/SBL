"""Descriptive sensitivity for h01_trend (TRAIN and VALIDATION only; never TEST). Capital 10k/50k/100k, cost presets
firi/kraken_base, drawdown-throttle overlay 10/20/30%. No selection, nothing logged as a trial. Output: JSON to stdout."""
import json, sys
sys.path.insert(0, "/home/user/SBL")
import numpy as np, pandas as pd
from cre.data import load_ohlcv, fx_series
from cre.splits import SPLITS, visible_until
from cre.costs import get_preset
from cre.tax import TaxConfig
from cre.backtest import BacktestConfig, run_backtest
from cre import stats as S
from cre.risk import apply_risk, RiskLimits
from cre.hypotheses import expand_grid
from cre.hypotheses import h01_trend, h01_trend_1h

rows = []
for mod in (h01_trend, h01_trend_1h):
    H = mod.HYPOTHESIS
    for a in H.assets:
        df0 = load_ohlcv(a, H.interval)
        for split in ("train", "validation"):
            df = visible_until(df0, split); fx = fx_series(df.index); lo, hi = SPLITS.bounds(split)
            for p in expand_grid(H.param_grid):
                pos = mod.signal(df, p)
                for risk in (False, True):
                    pp = apply_risk(pos, df["close"], RiskLimits()) if risk else pos
                    for cap in (10_000, 50_000, 100_000):
                        for preset in ("firi", "kraken_base"):
                            cfg = BacktestConfig(capital_nok=cap, cost=get_preset(preset), tax=TaxConfig())
                            m = S.summarize(run_backtest(df, pp, cfg, fx=fx, start=lo, end=hi))
                            rows.append(dict(hyp=H.id, asset=a, split=split, params=p, risk=risk, cap=cap, preset=preset,
                                             sharpe=m["sharpe"], cagr=m["net_cagr"], mdd=m["max_drawdown"], rt=m["n_round_trips"],
                                             turn=m["turnover_per_year"], fees=m["fees_nok"]))
pd.DataFrame(rows).to_json("/home/user/SBL/experiments/results/h01_sensitivity.json", orient="records")
print(len(rows))
