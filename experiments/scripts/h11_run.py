"""h11 carry: TRAIN -> VALIDATION only (research only; TEST is never loaded: end is hard-capped at 2023-12-31)."""
import json, sys
from dataclasses import asdict
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from cre.registry import Registry
from cre.prereg import check_prereg
from cre import stats as S
from cre.data import data_hash
from cre.tax import TaxConfig
from cre.hypotheses import h11_funding_basis_carry_always_on as H
from cre.hypotheses import expand_grid

HID = H.HYPOTHESIS.id; CAP = 100_000.0
reg = Registry(); pc = check_prereg(HID, reg)
assert not pc.modified_since_first, "prereg modified after first sight"
TAX = TaxConfig(rate=0.22, method="FIFO", loss_mode="carry_forward")
DATA = {a: H.load_carry_data(a, "2023-12-31") for a in H.HYPOTHESIS.assets}
assert all(d.spot.index[-1] < pd.Timestamp("2024-01-01", tz="UTC") for d in DATA.values())

# ---- retroactive exploration records (declared in the prereg); no metrics were supplied beyond the task text
if not any(r.get("kind") == "run" and r.get("family") == "explore" and r.get("hypothesis_id") == HID for r in reg.read()):
    for thr in (None, 0.0, 0.05, 0.10):
        for a in ("BTC", "ETH"):
            for sp in ("train", "validation"):
                reg.log_run(HID, "explore", {"explore_threshold_apr": thr}, sp, "firi", {}, {"note": "retroactive, no metrics given"},
                            "n/a", asset=a)

def neutral_tax(eq_pre, rate=0.22):
    """DESCRIPTIVE sensitivity: tax 22% on the economic (marked) annual result with loss carry-forward, i.e. spot loss harvesting
    is assumed possible and perp P&L is netted with spot P&L. Not the declared basis (see prereg)."""
    net, carry, prev, out = CAP, 0.0, CAP, {}
    start_v = CAP
    for y, g in eq_pre.groupby(eq_pre.index.year):
        gr = float(g.iloc[-1]) / start_v; start_v = float(g.iloc[-1])
        pnl = net * (gr - 1); base = pnl + carry
        tax = rate * max(base, 0.0); carry = min(base, 0.0)
        net += pnl - tax; out[int(y)] = net / prev - 1; prev = net
    yrs = (eq_pre.index[-1] - eq_pre.index[0] + pd.Timedelta(days=1)) / pd.Timedelta(days=365.25)
    return float((net / CAP) ** (1 / yrs) - 1), out

def metrics(res, d, start, end, preset, mf=None):
    eq = res.equity_net; r = eq.pct_change().dropna().values
    rc = (H.cash_rate_daily(eq.index) * (1 - 0.22)).shift(1).fillna(0.0).values[1:]
    ex = r - rc
    bh = H.buy_hold(d, start, end, preset, CAP, TAX); rbh = bh.pct_change().dropna().values
    vm = H.vol_matched(r, rbh, rc); cash = H.cash_net(eq.index, CAP)
    mdd, _ = S.max_drawdown(eq)
    yrs = (eq.index[-1] - eq.index[0] + pd.Timedelta(days=1)) / pd.Timedelta(days=365.25)
    vm_cagr = float(np.prod(1 + vm["ret"]) ** (1 / yrs) - 1)
    def ycalc(e):  # per-year net returns
        out, prev = {}, CAP
        for y, g in e.groupby(e.index.year):
            out[int(y)] = float(g.iloc[-1] / prev - 1); prev = float(g.iloc[-1])
        return out
    pre = H.simulate(d, start, end, mf, preset, CAP, TaxConfig(enabled=False)) if mf is not None else res
    nt_cagr, nt_year = neutral_tax(pre.equity_net)
    return dict(pretax_cagr=H.cagr(pre.equity_net, CAP), pretax_per_year={int(k): float(v) for k, v in pre.year_table.net_return.items()},
                neutraltax_cagr=nt_cagr, neutraltax_per_year=nt_year, pretax_mdd=float(S.max_drawdown(pre.equity_net)[0]),
                net_cagr=H.cagr(eq, CAP), net_return=float(eq.iloc[-1] / CAP - 1),
                max_drawdown=float(mdd), sharpe_excess=S.sharpe(ex, 365.25), sharpe=S.sharpe(r, 365.25), sharpe_period=float(np.mean(r) / np.std(r, ddof=1)),
                vol=float(np.std(r, ddof=1) * np.sqrt(365.25)), per_year=ycalc(eq), 
                cash_cagr=H.cagr(cash, CAP), cash_per_year=ycalc(cash), bh_cagr=H.cagr(bh, CAP), bh_per_year=ycalc(bh),
                bh_mdd=float(S.max_drawdown(bh)[0]), vm_weight=vm["w"], vm_cagr=vm_cagr,
                liquidations=res.liquidations, rebalances=res.n_rebalances, fees_usd=res.fees_usd, tax_paid_usd=res.tax_paid_usd,
                funding_usd=res.funding_usd, min_margin_ratio=res.min_margin_ratio, ex=ex)

out = dict(hypothesis_id=HID, prereg_sha256=pc.sha256, stages={})
# ---- TRAIN
grid = expand_grid(H.HYPOTHESIS.param_grid); S0, E0 = H.SPLIT_START["train"], H.SPLIT_END["train"]
rows = []
for p in grid:
    per = {}
    for a, d in DATA.items():
        res = H.simulate(d, S0, E0, p["mf"], "firi", CAP, TAX); m = metrics(res, d, S0, E0, "firi", p["mf"])
        per[a] = {k: v for k, v in m.items() if k != "ex"}
        reg.log_run(HID, "carry", p, "train", "firi", asdict(TAX), {k: (v if np.isscalar(v) else None) for k, v in per[a].items() if np.isscalar(v)},
                    data_hash(d.spot), asset=a)
    score = float(np.mean([per[a]["net_cagr"] for a in per]))
    ok = all(per[a]["liquidations"] == 0 and per[a]["max_drawdown"] <= 0.10 for a in per)
    rows.append(dict(params=p, score=score, eligible=ok, per_asset=per))
elig = [r for r in rows if r["eligible"]]
best = max(elig, key=lambda r: r["score"]) if elig else None
out["stages"]["train"] = dict(rows=rows, chosen=best["params"] if best else None)
if best is None:
    out["verdict"] = "NO_PROFITABLE_STRATEGY: no TRAIN config eligible"; json.dump(out, open(ROOT / "experiments/results/h11_tmp.json", "w"), default=str); sys.exit()
mf = best["params"]["mf"]
# ---- VALIDATION
S1, E1 = H.SPLIT_START["validation"], H.SPLIT_END["validation"]
ntr = len({(r["hypothesis_id"], json.dumps(r["params"], sort_keys=True)) for r in reg.read() if r.get("kind") == "run"})
out["n_trials_total_registry"] = ntr
val = {}
for preset in ("firi", "kraken_base"):
    per = {}
    for a, d in DATA.items():
        res = H.simulate(d, S1, E1, mf, preset, CAP, TAX); m = metrics(res, d, S1, E1, preset, mf)
        m["dsr"] = S.deflated_sharpe(m["ex"], ntr)
        reg.log_run(HID, "carry", best["params"], "validation", preset, asdict(TAX), {k: v for k, v in m.items() if np.isscalar(v)},
                    data_hash(d.spot), asset=a)
        # NOK sensitivity (descriptive): translate equity at ECB USD/NOK (previous fixing), no FX-tax effects
        try:
            from cre.data import fx_series
            fx = fx_series(res.equity_net.index); eqn = res.equity_net * fx.values
            m["nok_cagr_descriptive"] = float((eqn.iloc[-1] / eqn.iloc[0]) ** (365.25 / ((eqn.index[-1] - eqn.index[0]).days + 1)) - 1)
        except Exception as e:
            m["nok_cagr_descriptive"] = None
        per[a] = {k: v for k, v in m.items() if k != "ex"}
    val[preset] = per
def mean(per, k): return float(np.mean([per[a][k] for a in per]))
crit = {}
for preset, per in val.items():
    c = {}
    c["1_cagr_ge_cash_plus_1pp"] = (mean(per, "net_cagr"), mean(per, "cash_cagr") + 0.01, mean(per, "net_cagr") >= mean(per, "cash_cagr") + 0.01)
    c["2_cagr_ge_volmatched_bh"] = (mean(per, "net_cagr"), mean(per, "vm_cagr"), mean(per, "net_cagr") >= mean(per, "vm_cagr"))
    c["3_sharpe_excess_ge_1"] = (mean(per, "sharpe_excess"), 1.0, mean(per, "sharpe_excess") >= 1.0)
    yrs_ok = all(v > 0 for a in per for v in per[a]["per_year"].values())
    c["4_each_year_positive"] = ({a: per[a]["per_year"] for a in per}, 0.0, yrs_ok)
    c["5_mdd_le_5pct_no_liq"] = (mean(per, "max_drawdown"), 0.05, mean(per, "max_drawdown") <= 0.05 and all(per[a]["liquidations"] == 0 for a in per))
    c["6_dsr_ge_0.5"] = (float(np.nanmean([per[a]["dsr"]["dsr"] for a in per])), 0.5, float(np.nanmean([per[a]["dsr"]["dsr"] for a in per])) >= 0.5)
    crit[preset] = c
passed = all(v[2] for c in crit.values() for v in c.values())
out["stages"]["validation"] = dict(params=best["params"], per_preset=val, criteria=crit, passed=passed)
out["verdict"] = ("RESEARCH_ONLY: validation criteria passed but TEST not run and short perp not tradable for Norwegian retail" if passed
                  else "NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria not met (TEST not touched; research only anyway)")
reg.append(dict(kind="verdict", hypothesis_id=HID, verdict=("research_only_val_passed" if passed else "validation_failed")))
Path(ROOT / "experiments/results").mkdir(exist_ok=True)
json.dump(out, open(ROOT / "experiments/results/h11_funding_basis_carry_always_on.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str)[:12000])
