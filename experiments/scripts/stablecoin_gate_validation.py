"""Auxiliary pre-TEST gate for regime_stablecoin_supply_gate (see prereg). TRAIN selection + VALIDATION only; never touches TEST.
Prints JSON; every evaluation is logged to the registry (family explore). Run: python3 experiments/scripts/stablecoin_gate_validation.py"""
import json
from dataclasses import asdict

import numpy as np
import pandas as pd

from cre import stats as S
from cre.backtest import run_backtest
from cre.hypotheses import expand_grid, regime_stablecoin_supply_gate as H
from cre.runner import Runner, _clean, get_signal
from cre.splits import SPLITS, visible_until
from cre.data import data_hash

R = Runner()
H_ID = "regime_stablecoin_supply_gate_aux"
spec = R.prereg_dir and __import__("cre.prereg", fromlist=["x"]).parse_spec(
    (R.prereg_dir / "regime_stablecoin_supply_gate.md").read_text())
cfgs = {p: R._cfg(p, spec, spec.tax) for p in ("firi", "kraken_base")}
ctx = {}
for a in H.HYPOTHESIS.assets:
    df = R.load(a, "1d"); ctx[a] = dict(df=df, fx=R.fxl(df.index))


def sma200(df):
    return (df.close > df.close.rolling(200).mean()).astype(float).where(df.close.rolling(200).mean().notna(), 0.0)


def log(params, split, preset, m, a, tag):
    R.reg.log_run(H_ID, "explore", dict(params, tag=tag), split, preset, asdict(cfgs[preset].tax), _clean(m),
                  data_hash(ctx[a]["df"][ctx[a]["df"].index <= SPLITS.bounds(split)[1]]), asset=a)


# TRAIN selection (identical to the runner)
rows = []
for p in expand_grid(H.HYPOTHESIS.param_grid):
    ms = []
    for a, c in ctx.items():
        tv = dict(c, df=visible_until(c["df"], "train", SPLITS))
        _, m = R._eval(tv, get_signal(H, tv["df"], p), cfgs["firi"], "train"); ms.append(m); log(p, "train", "firi", m, a, "aux")
    rows.append((np.mean([m["sharpe"] for m in ms]), p))
best = max(rows, key=lambda r: r[0])[1]
out = dict(train={str(p): s for s, p in rows}, chosen=best, validation={})
for preset, cfg in cfgs.items():
    per = {}
    for a, c in ctx.items():
        vv = dict(c, df=visible_until(c["df"], "validation", SPLITS))
        res, m = R._eval(vv, get_signal(H, vv["df"], best), cfg, "validation"); log(best, "validation", preset, m, a, "aux")
        b = R._bench(vv, cfg, "validation", res)
        _, ms = R._eval(vv, sma200(vv["df"]), cfg, "validation"); log(best, "validation", preset, ms, a, "sma200")
        per[a] = dict(strat=m, bh=b["bh_m"], vm=b["vm_m"], sma200=ms)
        if preset == "firi":
            yr = {}
            for y in (2022, 2023):
                lo, hi = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y}-12-31", tz="UTC")
                yy = {}
                for name, pos in (("strat", get_signal(H, vv["df"], best)), ("bh", pd.Series(1.0, index=vv["df"].index)), ("sma200", sma200(vv["df"]))):
                    r = run_backtest(vv["df"], pos, cfg, fx=vv["fx"], start=lo, end=hi); yy[name] = S.summarize(r)["net_cagr"]
                yr[y] = yy
            per[a]["per_year_net_return"] = yr
    out["validation"][preset] = per
mean = lambda preset, k, key: float(np.mean([out["validation"][preset][a][k][key] for a in ctx]))
f = {k: mean("firi", k, "sharpe") for k in ("strat", "bh", "sma200", "vm")}
gate = dict(
    a_sharpe_gt_bh_and_sma200=bool(f["strat"] > f["bh"] and f["strat"] > f["sma200"]),
    b_cagr_gt_vm=bool(mean("firi", "strat", "net_cagr") > mean("firi", "vm", "net_cagr")),
    c_kraken_cagr_ge_4pct=bool(mean("kraken_base", "strat", "net_cagr") >= 0.04),
    d_not_worse_than_cash_avg_both_years=bool(np.mean([out["validation"]["firi"][a]["per_year_net_return"][y]["strat"] for a in ctx for y in (2022, 2023)]) >= 0.0))
out["sharpes_firi"] = f; out["aux_gate"] = gate; out["aux_gate_passed"] = all(gate.values())
print(json.dumps(_clean(out), indent=1))
