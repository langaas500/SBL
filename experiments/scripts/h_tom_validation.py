"""Validation-only gate for h_intraday_turn_of_month_btc_eth (no TEST access). Run BEFORE cre.runner, per the prereg."""
import json, sys
from dataclasses import asdict
import numpy as np, pandas as pd
from cre import stats as S
from cre.runner import Runner, get_signal
from cre.hypotheses import h_intraday_turn_of_month_btc_eth as M
from cre.splits import visible_until
from cre.data import data_hash
from cre.prereg import check_prereg

R = Runner(); H = M.HYPOTHESIS; pc = check_prereg(H.id, R.reg); spec = pc.spec
ctx = {a: dict(df=R.load(a, "1d")) for a in H.assets}
for a in ctx: ctx[a]["fx"] = R.fxl(ctx[a]["df"].index)
p = {"window": 3}; out = {}
for split in ("train", "validation"):
    for preset in ("firi", "kraken_base"):
        cfg = R._cfg(preset, spec, spec.tax); per = {}
        for a, c in ctx.items():
            v = dict(c, df=visible_until(c["df"], split, R.splits))
            pos = get_signal(M, v["df"], p); res, m = R._eval(v, pos, cfg, split); b = R._bench(v, cfg, split, res)
            R.reg.log_run(H.id, H.family, p, split, preset, asdict(cfg.tax), {k: (None if isinstance(x, float) and not np.isfinite(x) else x) for k, x in m.items() if np.isscalar(x)},
                          data_hash(v["df"]), asset=a)
            r = S.returns_from_equity(res.equity_net); rb = S.returns_from_equity(b["bh"].equity_net)
            ci = S.block_bootstrap_ci(r, m["ppy"], 500, max(5, int(m["ppy"]/12)), 0, r_ref=rb)
            per[a] = dict(cagr=m["net_cagr"], sharpe=m["sharpe"], maxdd=m["max_drawdown"], trips=m["n_round_trips"],
                          bh_cagr=b["bh_m"]["net_cagr"], bh_sharpe=b["bh_m"]["sharpe"], vm_cagr=b["vm_m"]["net_cagr"], vm_w=b["vm_weight"],
                          cagr_diff_ci=ci["cagr_diff_vs_ref"], final_nok=m["final_net_nok"])
        out[f"{split}/{preset}"] = per
        print(split, preset, json.dumps(per, default=float, indent=1))
mean = lambda k, key: float(np.mean([v[key] for v in out[k].values()]))
ok = True; rows = []
for preset in ("firi", "kraken_base"):
    k = f"validation/{preset}"
    c = [("sharpe>=0.5", mean(k, "sharpe") >= 0.5), ("cagr>=0.04", mean(k, "cagr") >= 0.04),
         ("cagr>=bh", mean(k, "cagr") >= mean(k, "bh_cagr")), ("dd<=0.40", mean(k, "maxdd") <= 0.40),
         ("trips>=15", mean(k, "trips") >= 15), ("cagr>=vm_bh", mean(k, "cagr") >= mean(k, "vm_cagr")), ("cagr>0 cash", mean(k, "cagr") > 0)]
    print(preset, c); ok &= all(x for _, x in c)
print("ALL_VALIDATION_CONDITIONS_PASS =", ok)
json.dump(out, open("/tmp/claude-0/-home-user-SBL/511211e8-075d-54c5-bbf1-3788c48e7f31/scratchpad/tom_val.json", "w"), default=float)
