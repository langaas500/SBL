"""h03 DESCRIPTIVE sensitivity (TRAIN + VALIDATION only; TEST untouched). Never used for selection. Run: python3 experiments/results/h03_sensitivity.py"""
import sys, importlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np, pandas as pd
from cre.data import load_ohlcv, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.tax import TaxConfig
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import expand_grid
from cre.risk import RiskLimits, apply_risk

IDS = ["h03_mean_reversion", "h03_mean_reversion_1h", "h03_intraday_momrev"]
TAX = TaxConfig(method="FIFO", loss_mode="carry_forward", rate=0.22)
CHOSEN = {"h03_mean_reversion": {"k": 1, "model": "rsi", "n": 20}, "h03_mean_reversion_1h": {"k": 1, "model": "rsi", "n": 168},
          "h03_intraday_momrev": {"hold": 24, "k": 2, "model": "rev", "n": 24}}   # as chosen by the runner on TRAIN


def run(df, fx, pos, split, **kw):
    lo, hi = SPLITS.bounds(split)
    cfg = BacktestConfig(**kw)
    return summarize(run_backtest(df, pos, cfg, fx=fx, start=lo, end=hi))


def scen(name):
    z = dict(cost=get_preset("zero"), tax=TaxConfig(enabled=False))
    return {
        "gross (zero cost, no tax)": z,
        "firi market, tax": dict(cost=get_preset("firi"), tax=TAX),
        "kraken_base market, tax": dict(cost=get_preset("kraken_base"), tax=TAX),
        "kraken_10k market, tax": dict(cost=get_preset("kraken_10k"), tax=TAX),
        "firi LIMIT off0, tax": dict(cost=get_preset("firi"), tax=TAX, order_type="limit", limit_offset_bps=0),
        "firi LIMIT off10, tax": dict(cost=get_preset("firi"), tax=TAX, order_type="limit", limit_offset_bps=10),
        "kraken_base LIMIT off10, tax": dict(cost=get_preset("kraken_base"), tax=TAX, order_type="limit", limit_offset_bps=10),
    }


lines = []
for hid in IDS:
    m = importlib.import_module(f"cre.hypotheses.{hid}"); H = m.HYPOTHESIS; grid = expand_grid(H.param_grid)
    lines.append(f"\n### {hid}: full grid ({len(grid)} configs), mean over BTC/ETH, capital 100k NOK\n")
    lines.append("| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |")
    lines.append("|---|---|---|---|---|---|---|---|")
    data = {a: (load_ohlcv(a, H.interval)) for a in H.assets}
    for split in ("train", "validation"):
        vis = {a: visible_until(d, split, SPLITS) for a, d in data.items()}
        fxs = {a: fx_series(v.index) for a, v in vis.items()}
        poss = {(a, i): m.signal(vis[a], p) for a in vis for i, p in enumerate(grid)}
        bh = np.median([run(vis[a], fxs[a], pd.Series(1.0, index=vis[a].index), split, cost=get_preset("firi"), tax=TAX)["net_cagr"] for a in vis])
        for sname, kw in scen(hid).items():
            sh, cg = [], []
            for i, p in enumerate(grid):
                ms = [run(vis[a], fxs[a], poss[(a, i)], split, capital_nok=100000, **kw) for a in vis]
                sh.append(np.mean([x["sharpe"] for x in ms])); cg.append(np.mean([x["net_cagr"] for x in ms]))
            lines.append(f"| {split} | {sname} | {np.median(sh):.2f} | {np.max(sh):.2f} | {int(np.sum(np.array(sh) > 0))}/{len(grid)} | "
                         f"{np.median(cg):.3f} | {np.max(cg):.3f} | {bh:.3f} |")
    # chosen config: capital and risk overlay, VALIDATION (and train)
    P = CHOSEN[hid]
    lines.append(f"\n### {hid}: runner-chosen config {P}: capital x drawdown-throttle (firi, market, tax)\n")
    lines.append("| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |")
    lines.append("|---|---|---|---|---|---|---|")
    for split in ("train", "validation"):
        vis = {a: visible_until(d, split, SPLITS) for a, d in data.items()}
        fxs = {a: fx_series(v.index) for a, v in vis.items()}
        for cap in (10000, 50000, 100000):
            for ov in ("none", "throttle 10/20/30"):
                ms = []
                for a in vis:
                    pos = m.signal(vis[a], P)
                    if ov != "none":
                        pos = apply_risk(pos, vis[a]["close"], RiskLimits(capital_nok=cap, kill_cooldown_bars=30 if H.interval == "1d" else 720))
                    ms.append(run(vis[a], fxs[a], pos, split, capital_nok=cap, cost=get_preset("firi"), tax=TAX))
                lines.append(f"| {split} | {cap} | {ov} | {np.mean([x['net_cagr'] for x in ms]):.3f} | {np.mean([x['sharpe'] for x in ms]):.2f} | "
                             f"{np.mean([x['max_drawdown'] for x in ms]):.3f} | {np.mean([x['n_round_trips'] for x in ms]):.1f} |")
out = "\n".join(lines)
print(out)
Path(__file__).with_name("h03_sensitivity.md").write_text("# h03 descriptive sensitivity (TRAIN+VALIDATION only; not used for selection)\n" + out + "\n")
