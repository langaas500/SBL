"""Descriptive (TRAIN/VALIDATION only; never TEST) analyses for h09: comparators (h01), random-feature null, ablations,
capital and drawdown-overlay sensitivity, full-grid validation table. Nothing here is used for selection; nothing logged as a trial."""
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
from cre.hypotheses import expand_grid, h01_trend
from cre.hypotheses import h09_bayes_ml_combo as H9

CHOSEN = {"model": "gbm", "H": 20, "margin": 0.0}
TAX = TaxConfig(method="FIFO", loss_mode="carry_forward", rate=0.22)
ASSETS = ["BTC", "ETH"]
D = {a: load_ohlcv(a, "1d") for a in ASSETS}

def run(split, posfun, cap=100_000, preset="firi", risk=None):
    out = []
    for a in ASSETS:
        df = visible_until(D[a], split); fx = fx_series(df.index); lo, hi = SPLITS.bounds(split)
        pos = posfun(df)
        if risk is not None:
            pos = apply_risk(pos, df["close"], risk)
        cfg = BacktestConfig(capital_nok=cap, cost=get_preset(preset), tax=TAX)
        m = S.summarize(run_backtest(df, pos, cfg, fx=fx, start=lo, end=hi))
        out.append(m)
    k = lambda key: float(np.mean([m[key] for m in out]))
    return dict(sharpe=k("sharpe"), cagr=k("net_cagr"), mdd=k("max_drawdown"), rt=k("n_round_trips"), per_asset_sharpe=[m["sharpe"] for m in out])

R = {}
cfg9 = lambda p, **kw: (lambda df: H9.build_position(df, p, **kw))
for split in ("train", "validation"):
    R[split] = {}
    # full grid on this split (validation values are DESCRIPTIVE only)
    R[split]["grid"] = [dict(params=p, **run(split, cfg9(p))) for p in expand_grid(H9.HYPOTHESIS.param_grid)]
    R[split]["bh"] = run(split, lambda df: pd.Series(1.0, index=df.index))
    R[split]["h01_ewmac50"] = run(split, lambda df: h01_trend.signal(df, {"model": "ewmac", "n": 50}))
    R[split]["h01_sma50"] = run(split, lambda df: h01_trend.signal(df, {"model": "sma", "n": 50}))
    R[split]["chosen"] = run(split, cfg9(CHOSEN))
    R[split]["chosen_kraken_base"] = run(split, cfg9(CHOSEN), preset="kraken_base")
    # ablations of the chosen config
    R[split]["ablation"] = {nm: run(split, cfg9(CHOSEN, feature_names=fs)) for nm, fs in dict(
        price_only=H9.PRICE_FEATURES, price_volume=H9.PRICE_FEATURES + ["vz"],
        no_funding=[f for f in H9.ALL_FEATURES if f != "fund3"], no_taker=[f for f in H9.ALL_FEATURES if f != "tk5"]).items()}
    # random-feature null, chosen config, 20 seeds
    nulls = [run(split, cfg9(CHOSEN, null_seed=s)) for s in range(20)]
    R[split]["null"] = dict(sharpes=[n["sharpe"] for n in nulls], cagrs=[n["cagr"] for n in nulls])
    real = R[split]["chosen"]["sharpe"]
    R[split]["null"]["p_value"] = (1 + sum(n["sharpe"] >= real for n in nulls)) / 21
    R[split]["null"]["p95_sharpe"] = float(np.percentile([n["sharpe"] for n in nulls], 95))
    # capital and overlay sensitivity
    R[split]["capital_risk"] = [dict(cap=cap, overlay=ov, **run(split, cfg9(CHOSEN), cap=cap, risk=(RiskLimits(capital_nok=cap) if ov else None)))
                                for cap in (10_000, 50_000, 100_000) for ov in (False, True)]
    print(split, "done", flush=True)
json.dump(R, open("/home/user/SBL/experiments/results/h09_descriptives.json", "w"), indent=1, default=float)
