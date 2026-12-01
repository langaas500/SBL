"""alloc_B descriptive tax-method sensitivity. TRAIN and VALIDATION rows only (TEST never touched). Cannot change the verdict.
Each config is logged as an 'explore' trial (hypothesis id ..._sens, params include tax method)."""
import json, sys
from dataclasses import asdict, replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cre.runner import Runner, get_signal, _clean
from cre.hypotheses import alloc_B_trend200_drawdown_overlay as H
from cre.prereg import check_prereg
from cre.splits import visible_until
from cre.tax import TaxConfig
from cre.backtest import BacktestConfig
from cre.costs import get_preset
from cre.data import data_hash

R = Runner(); pc = check_prereg(H.HYPOTHESIS.id, R.reg, R.prereg_dir); spec = pc.spec
ctx = {a: dict(df=R.load(a, "1d")) for a in H.HYPOTHESIS.assets}
for a in ctx: ctx[a]["fx"] = R.fxl(ctx[a]["df"].index)
out = {}
for method in ("FIFO", "AVERAGE"):
    for s in (0.5, 1.0):
        for split in ("train", "validation"):
            for preset in ("firi", "kraken_base"):
                cfg = BacktestConfig(capital_nok=spec.capital_nok, cost=get_preset(preset),
                                     tax=TaxConfig(method=method, loss_mode="carry_forward", rate=0.22), seed=0)
                rows = {}
                for a, c in ctx.items():
                    cc = dict(c, df=visible_until(c["df"], split, R.splits))
                    pos = get_signal(H, cc["df"], {"overlay_share": s})
                    res, m = R._eval(cc, pos, cfg, split)
                    b = R._bench(cc, cfg, split, res)
                    rows[a] = dict(net_cagr=m["net_cagr"], sharpe=m["sharpe"], maxdd=m["max_drawdown"], tax_paid=m["tax_paid_nok"],
                                   latent_tax=m["latent_tax_nok"], fees=m["fees_nok"], bh_cagr=b["bh_m"]["net_cagr"],
                                   vm_cagr=b["vm_m"]["net_cagr"], bh_maxdd=b["bh_m"]["max_drawdown"])
                    if preset == "firi" and method != "FIFO":     # new config -> honest trial log
                        R.reg.log_run("alloc_B_trend200_drawdown_overlay_sens", "explore", {"overlay_share": s, "tax": method},
                                      split, preset, asdict(cfg.tax), _clean(m), data_hash(cc["df"]), asset=a)
                mean = lambda k: sum(r[k] for r in rows.values()) / len(rows)
                out[f"{method}|s={s}|{split}|{preset}"] = {k: mean(k) for k in next(iter(rows.values()))}
Path("experiments/results/alloc_B_trend200_drawdown_overlay_sensitivity.json").write_text(json.dumps(_clean(out), indent=1))
print(f"{'cfg':42s} cagr   sharpe maxdd  bh_cagr vm_cagr bh_dd  taxpaid latent")
for k, v in out.items():
    print(f"{k:42s} {v['net_cagr']:6.3f} {v['sharpe']:6.2f} {v['maxdd']:6.3f} {v['bh_cagr']:7.3f} {v['vm_cagr']:7.3f} {v['bh_maxdd']:6.3f} {v['tax_paid']:8.0f} {v['latent_tax']:8.0f}")
print("n_trials explore:", R.reg.n_trials("explore"))
