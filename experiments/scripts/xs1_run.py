"""xs1 driver: (1) log prior-screen trial block, (2) TRAIN/VALIDATION pre-check vs gated BTC per phase and venue (pre-registered
criteria), (3) only if all pass: call cre.runner.Runner.run (the single one-shot TEST path), (4) post-lock gated-BTC TEST benchmark.
Usage: python experiments/scripts/xs1_run.py precheck | run
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from cre import stats as S                                           # noqa: E402
from cre.backtest import BacktestConfig, run_backtest               # noqa: E402
from cre.costs import get_preset                                     # noqa: E402
from cre.data import data_hash, fx_series                            # noqa: E402
from cre.hypotheses import xs1_gated_top20_mom30_rotation as X       # noqa: E402
from cre.prereg import check_prereg                                  # noqa: E402
from cre.registry import Registry                                    # noqa: E402
from cre.runner import Runner, _clean                                # noqa: E402
from cre.splits import SPLITS, visible_until                         # noqa: E402
from cre.tax import TaxConfig                                        # noqa: E402

HID = X.HYPOTHESIS.id
PARAMS = {"hold": 7, "k": 4, "ma": 100, "mom": 30, "n_universe": 20}
PRESET = {"F": "firi", "K": "kraken_base"}
EDGE = 0.03
RES = ROOT / "experiments" / "results"


def log_prior_screens(reg: Registry):
    if any(r.get("hypothesis_id") == "xs1_prior_screens" for r in reg.read()):
        return
    for i in range(24):
        reg.log_run("xs1_prior_screens", "explore", {"screen": i}, "exploration_prior", "firi", {},
                    {"note": "placeholder for earlier unlogged xs1 screen (requester: 24+), charged to the trial count"}, "n/a")


def cfg_for(preset, tax=True):
    return BacktestConfig(capital_nok=100_000.0, cost=get_preset(preset),
                          tax=TaxConfig(method="FIFO", loss_mode="carry_forward", enabled=tax), seed=0)


def eval_cell(df, pos, preset, split, runner, token=None, tax=True):
    fx = fx_series(df.index)
    d = visible_until(df, split, SPLITS, token)
    ctx = dict(df=d, fx=fx)
    cfg = cfg_for(preset, tax)
    res, m = runner._eval(ctx, pos.reindex(d.index), cfg, split)
    return res, m, ctx, cfg


def cells(split, runner, reg=None, log=False, token=None):
    """Returns per (venue, phase): strategy metrics, gated BTC metrics, BTC B&H, vol-matched."""
    out = {}
    for v in "FK":
        for p in X.PHASES:
            name = f"XS{v}_P{p}"
            df = X.loader(name)
            res, m, ctx, cfg = eval_cell(df, df["pos"], PRESET[v], split, runner, token)
            b = runner._bench(ctx, cfg, split, res)
            bdf = X.gated_btc_frame(p)
            gres, gm, gctx, gcfg = eval_cell(bdf, bdf["pos"], PRESET[v], split, runner, token)
            # vol-matched BTC and plain B&H of the real BTC (not the synthetic asset)
            ones = pd.Series(1.0, index=bdf.index)
            bhres, bhm, _, _ = eval_cell(bdf, ones, PRESET[v], split, runner, token)
            w = S.vol_matched_weight(S.returns_from_equity(res.equity_net), S.returns_from_equity(bhres.equity_net))
            vmres, vmm, _, _ = eval_cell(bdf, pd.Series(w, index=bdf.index), PRESET[v], split, runner, token)
            nt = eval_cell(df, df["pos"], PRESET[v], split, runner, token, tax=False)[1]
            out[(v, p)] = dict(strat=m, strat_notax=nt, gated_btc=gm, btc_bh=bhm, btc_vm=vmm, vm_w=w, always_on=b["bh_m"],
                               dsr=S.deflated_sharpe(S.returns_from_equity(res.equity_net), 1))
            if log:
                reg.log_run(HID, "explore", PARAMS, split, PRESET[v], asdict(cfg.tax), _clean(m), data_hash(ctx["df"]), asset=name)
                reg.log_run("xs1_bench_gated_btc", "explore", {"phase": p, "venue": v}, split, PRESET[v], asdict(gcfg.tax),
                            _clean(gm), data_hash(gctx["df"]), asset=f"BTC_gated_P{p}")
    return out


def summarize_cells(c):
    rows = []
    for (v, p), d in c.items():
        rows.append(dict(venue=v, phase=p, strat=d["strat"]["net_cagr"], gated=d["gated_btc"]["net_cagr"],
                         excess=d["strat"]["net_cagr"] - d["gated_btc"]["net_cagr"], btc_bh=d["btc_bh"]["net_cagr"],
                         btc_vm=d["btc_vm"]["net_cagr"], sharpe=d["strat"]["sharpe"], mdd=d["strat"]["max_drawdown"],
                         trips=d["strat"]["n_round_trips"], notax=d["strat_notax"]["net_cagr"], always_on=d["always_on"]["net_cagr"]))
    return pd.DataFrame(rows)


def validation_checks(tab: pd.DataFrame) -> dict:
    ch = {}
    for v in "FK":
        t = tab[tab.venue == v]
        ch[f"{v}_every_phase_excess>=3pp"] = bool((t.excess >= EDGE).all())
        ch[f"{v}_mean_excess>=3pp"] = bool(t.excess.mean() >= EDGE)
        ch[f"{v}_mean_cagr>=4%"] = bool(t.strat.mean() >= 0.04)
        ch[f"{v}_beats_btc_bh_vm"] = bool(t.strat.mean() > max(t.btc_bh.mean(), t.btc_vm.mean()))
    t = tab[tab.venue == "F"]
    ch["runner_mean_sharpe>=0.5(F)"] = bool(t.sharpe.mean() >= 0.5)
    ch["runner_mean_trips>=2(F)"] = bool(t.trips.mean() >= 2)
    ch["runner_mean_mdd<=0.6(F)"] = bool(t.mdd.mean() <= 0.6)
    return ch


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "precheck"
    reg = Registry()
    runner = Runner(registry=reg, data_loader=X.loader)
    pc = check_prereg(HID, reg)       # records prereg sha at first sight
    print("prereg sha", pc.sha256[:16], "modified_since_first", pc.modified_since_first)
    log_prior_screens(reg)
    if mode == "precheck":
        tr = cells("train", runner, reg, log=True)
        va = cells("validation", runner, reg, log=True)
        ttr, tva = summarize_cells(tr), summarize_cells(va)
        ch = validation_checks(tva)
        pd.set_option("display.width", 250)
        print("TRAIN\n", ttr.round(3).to_string()); print("VALIDATION\n", tva.round(3).to_string())
        print(json.dumps(ch, indent=1))
        out = dict(train=ttr.to_dict("records"), validation=tva.to_dict("records"), checks=ch, all_pass=all(ch.values()))
        (RES / "xs1_precheck_validation.json").write_text(json.dumps(_clean(out), indent=1))
        print("ALL PASS:", all(ch.values()))


if __name__ == "__main__":
    main()
