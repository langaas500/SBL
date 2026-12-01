"""Search runner: run every family, merge the trial matrices, apply the pre-declared decision rule, write the report.

    python -m cre.search.runner                 # generate all families present, analyse, write experiments/results/MASTER_search.{md,json}
    python -m cre.search.runner --no-generate   # re-analyse the stored matrices only
    python -m cre.search.runner --test          # TEST phase for the finalists of the last analysis (one-shot per finalist)
    python -m cre.search.runner --api           # print the API summary for family authors

The decision rule is read from the JSON block of experiments/prereg/MASTER_search.md (single source of truth). The TEST split
is never opened unless --test is given AND the saved analysis has finalists.
"""
from __future__ import annotations

import argparse
import importlib
import json
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from ..registry import Registry
from ..splits import TestAlreadyRunError
from ..tax import TaxConfig
from . import stats_global as G
from .base import (ANALYSIS_START, FAMILY_NAMES, MASTER_ID, MASTER_PREREG, RESULTS_DIR, SEARCH_END, STORE_DIR, TEST_START,
                   Family, SearchData, SearchDisciplineError, TrialSet, assert_causal, cost_per_side, load_decision_rule,
                   load_search_data, load_trialset, master_prereg_status, read_ever, save_trialset, search_calendar)
from .taxsim import simulate_after_tax

API_SUMMARY = """\
FAMILY AUTHOR API (cre/search)  -- every config is a trial; nothing may be dropped; search rows <= 2023-12-31 only.
Module  : cre/search/families/<name>.py, <name> in base.FAMILY_NAMES (trend, momentum_vol, mean_reversion, vol_regime,
          derivs_signals, onchain_macro, cross_section, calendar_flow, ml_combo, allocation_overlays)
          expose  FAMILY = MyFamily()   (or  def get_family() -> Family)
Class   : class MyFamily(base.Family): name = "<name>"; seed = 20231231
            def generate(self, data: SearchData) -> TrialSet            # ALL configs, deterministic, causal
            def weights_for(self, data, config_id) -> DataFrame          # held weights (T x assets), only needed for TEST/tax
Data    : data = base.load_search_data()  (runner does it).  data.ohlcv[asset] (open/high/low/close/volume, UTC daily, <=2023-12-31),
          data.close / data.returns (same-day close-to-close), data.panel(source, assets), data.universe_at(date, n, lag_days>=1).
          Anything else you load (derivatives, on-chain, macro, sentiment) MUST go through data.truncate(df) / data.add_extra(name, df)
          and respect the publication lags of docs/data/datakatalog.md (>=1 day; 2 days for revised on-chain/exchange flows).
Timing  : weights[t] = weight HELD OVER day t, decided with rows <= t-1  ->  w = lag1(signal).  ret[t] = close[t]/close[t-1]-1.
Build   : grid(**axes) -> list of param dicts; then EITHER
            TrialSet.from_weights(family, asset_ret (Series | DataFrame T x A), W (T,N) or (T,N,A), params, carry=None)   # vectorised, cost-aware
          OR  TrialSet.from_gross(family, gross (T,N), turnover (T,N), exposure (T,N), params, index)   # you compute gross yourself
          Rows before 2018-01-01 are warm-up and are cropped (turnover is computed from cash on 2018-01-01); NaN -> 0 (counted in meta
          n_nan_filled); failures stay as flat configs (meta.failed). Net = gross - turnover * 0.0090 (Firi: 0.70% fee + 15 bps half
          spread + 5 bps slippage, market orders). Put funding/borrow/carry INSIDE gross (from_weights(carry=...)).
Checks  : base.assert_causal(family, data) (truncated regeneration must reproduce earlier returns); runner does it by default.
Store   : runner saves experiments/search/<family>.parquet (net T x N) + .meta/.turnover/.exposure parquet + .info.json + .trials_ever.txt
          and logs N to experiments/registry.jsonl (kind 'search_family').
Run     : python -m cre.search.runner [--families a,b] [--no-generate] [--no-calibration] [--no-causality]
Rule    : finalists need DSR(N_eff)>0.95 & DSR(N_raw)>0.95, PBO<0.5, Sharpe > vol-matched BTC B&H, SPA p<0.05 & RC p<0.05 (see prereg).
"""

DEFAULT_CALIBRATION = [
    dict(name="iid_independent", N=300, n_rep=200, kind="iid", structure="independent"),
    dict(name="garch_independent", N=300, n_rep=100, kind="garch", structure="independent"),
    dict(name="iid_clones_k10", N=300, n_rep=100, kind="iid", structure="clones", n_clusters=10, estimate_neff=True),
    dict(name="iid_factor_rho03", N=300, n_rep=100, kind="iid", structure="factor"),
]


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    raise TypeError(type(o))


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, float) and not np.isfinite(x):
        return None
    return x


# ---------------------------------------------------------------------------------------------------------------------
def discover_family(name: str, package: str = "cre.search.families") -> Family:
    mod = importlib.import_module(f"{package}.{name}")
    fam = getattr(mod, "FAMILY", None) or (mod.get_family() if hasattr(mod, "get_family") else None)
    if not isinstance(fam, Family):
        raise TypeError(f"{package}.{name} must expose FAMILY (a Family instance) or get_family()")
    return fam


def generate_families(names: Sequence[str], data: SearchData, store_dir: Path, registry: Registry,
                      causality_cuts: Sequence[str] = ("2021-06-30",), families: Optional[Dict[str, Family]] = None,
                      package: str = "cre.search.families") -> Dict[str, Dict[str, Any]]:
    """Run each family; a failure is RECORDED (status ERROR/MISSING), never silently skipped and never aborts the others."""
    status: Dict[str, Dict[str, Any]] = {}
    for name in names:
        t0 = time.time()
        try:
            fam = (families or {}).get(name) or discover_family(name, package)
        except ModuleNotFoundError as e:
            status[name] = dict(status="MISSING", error=f"{type(e).__name__}: {e}", n=0)
            continue
        except Exception as e:  # noqa: BLE001
            status[name] = dict(status="ERROR", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-2000:], n=0)
            continue
        try:
            ts = fam.generate(data)
            if ts.family != name:
                raise ValueError(f"TrialSet.family {ts.family!r} != {name!r}")
            causal = None
            if causality_cuts:
                assert_causal(fam, data, causality_cuts, full=ts)
                causal = list(causality_cuts)
            info = save_trialset(ts, store_dir, registry)
            status[name] = dict(status="OK", seconds=round(time.time() - t0, 2), causality_cuts_checked=causal, **info)
        except Exception as e:  # noqa: BLE001
            status[name] = dict(status="ERROR", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-2000:], n=0)
            registry.append(dict(kind="search_family_error", hypothesis_id=f"{MASTER_ID}/{name}", family=name, error=str(e)[:500]))
    return status


def load_merged(store_dir: Path, names: Sequence[str]) -> Dict[str, Any]:
    """Merge the stored matrices of all families present. n_extra = configs of earlier versions that are not in the current one."""
    Rs, metas, TOs, fam_of, info = [], [], [], [], {}
    n_extra = 0
    for name in names:
        p = Path(store_dir) / f"{name}.info.json"
        if not p.exists():
            continue
        ts = load_trialset(name, store_dir)
        Rs.append(ts.returns); metas.append(ts.meta); TOs.append(ts.turnover); fam_of += [name] * ts.n
        ever = read_ever(Path(store_dir), name)
        extra = len(ever - set(ts.meta["param_hash"]))
        n_extra += extra
        info[name] = dict(n=ts.n, n_ever=len(ever), n_extra=extra, n_failed=int(ts.meta["failed"].sum()), cost_per_side=ts.cost_per_side)
    if not Rs:
        return dict(R=None, meta=None, TO=None, family_of=[], info={}, n_extra=0)
    return dict(R=pd.concat(Rs, axis=1), meta=pd.concat(metas, axis=0), TO=pd.concat(TOs, axis=1), family_of=fam_of, info=info, n_extra=n_extra)


def bench_returns(data: SearchData, asset: str = "BTC") -> pd.Series:
    r = data.close[asset].pct_change(fill_method=None)
    cal = search_calendar()
    out = r.reindex(cal)
    return out.fillna(0.0).rename("BTC_bh")


def _bh_stats(r: pd.Series, ppy: float) -> Dict[str, float]:
    eq = (1 + r).cumprod()
    dd = 1 - eq / eq.cummax()
    return dict(sharpe_ann=float(G.sharpe_ann(r.to_numpy(), ppy)[0]), cagr=float(eq.iloc[-1] ** (ppy / len(r)) - 1), max_drawdown=float(dd.max()),
                total_return=float(eq.iloc[-1] - 1))


def family_summary(R: pd.DataFrame, family_of: Sequence[str], res_table: pd.DataFrame, rule: Dict[str, Any], seed: int) -> Dict[str, Any]:
    out = {}
    fam = np.asarray(family_of)
    for f in dict.fromkeys(fam):
        cols = np.where(fam == f)[0]
        t = res_table.iloc[cols]
        d = dict(n=int(len(cols)), best_sr_ann=float(t.sr_ann.max()), median_sr_ann=float(t.sr_ann.median()),
                 best_dsr_eff=float(t.dsr_eff.max()), best_dsr_raw=float(t.dsr_raw.max()), n_beat_vm_bh=int(t.beats_vm.sum()),
                 n_dsr_pass=int(((t.dsr_eff > rule["dsr_threshold"]) & (t.dsr_raw > rule["dsr_threshold"])).sum()),
                 best_id=str(t.sr_ann.idxmax()))
        try:
            d["pbo_within_family"] = G.pbo_cscv(R.iloc[:, cols], S=int(rule["pbo_partitions"]), max_cols=int(rule["pbo_max_columns"]), seed=seed)["pbo"] if len(cols) >= 2 else None
        except ValueError:
            d["pbo_within_family"] = None
        out[str(f)] = d
    return out


def cost_sensitivity(merged: Dict[str, Any], bench: pd.Series, rule: Dict[str, Any]) -> List[Dict[str, Any]]:
    ppy = float(rule["periods_per_year"]); c0 = float(rule["cost_per_side"])
    R = merged["R"]; TO = merged["TO"].astype(float)
    gross = R.to_numpy() + TO.to_numpy() * c0
    out = []
    for m in [1.0] + list(rule.get("cost_sensitivity_multipliers", [])):
        Rm = gross - TO.to_numpy() * c0 * m
        mom = G.moments(Rm)
        V = float(np.var(mom["sr"], ddof=1))
        n = Rm.shape[1] + merged["n_extra"]
        d = G.dsr_vec(mom, Rm.shape[0], n, V)
        VM, _ = G.vol_matched_benchmark(Rm, bench.to_numpy(), c0 * m)
        out.append(dict(cost_multiplier=m, best_sr_ann=float((mom["sr"] * np.sqrt(ppy)).max()), best_dsr_raw=float(d.max()),
                        n_beat_vm_bh=int((mom["sr"] * np.sqrt(ppy) > G.sharpe_ann(VM, ppy)).sum())))
    return out


def run_calibration(T: int, rule: Dict[str, Any], specs: Optional[List[dict]], seed: int) -> Dict[str, Any]:
    if not specs:
        return {}
    res = {}
    for s in specs:
        s = dict(s); name = s.pop("name")
        res[name] = G.null_calibration(T=T, seed=seed, **s)
    res["rule_fpr_iid"] = G.null_rule_fpr(N=200, T=T, rule=rule, n_rep=10, seed=seed, B=200)
    return res


# ---------------------------------------------------------------------------------------------------------------------
def run_search(names: Sequence[str] = tuple(FAMILY_NAMES), store_dir: Path | str = STORE_DIR, results_dir: Path | str = RESULTS_DIR,
               registry_path: Optional[Path | str] = None, prereg_path: Path | str = MASTER_PREREG, data: Optional[SearchData] = None,
               generate: bool = True, families: Optional[Dict[str, Family]] = None, causality_cuts: Sequence[str] = ("2021-06-30",),
               calibration: Optional[List[dict]] = None, seed: Optional[int] = None, B: Optional[int] = None,
               onc_kwargs: Optional[dict] = None, package: str = "cre.search.families", tag: str = "MASTER_search",
               write: bool = True) -> Dict[str, Any]:
    store_dir, results_dir = Path(store_dir), Path(results_dir)
    registry = Registry(registry_path) if registry_path else Registry()
    rule = load_decision_rule(prereg_path)
    seed = int(rule["default_seed"] if seed is None else seed)
    pre = master_prereg_status(registry, prereg_path)
    names = list(names)
    unknown = [n for n in names if n not in rule["families"] and families is None]
    if unknown:
        raise ValueError(f"families not declared in the prereg: {unknown}")
    if data is None:
        data = load_search_data()
    data.assert_clean()
    if data.phase != "search":
        raise SearchDisciplineError("the search must run on search-phase data")
    status = generate_families(names, data, store_dir, registry, causality_cuts, families, package) if generate else {}
    merged = load_merged(store_dir, names)
    for n in names:                                             # families with no stored matrix are reported, never hidden
        if n not in merged["info"]:
            status.setdefault(n, dict(status="NOT_RUN", n=0))
    results: Dict[str, Any] = dict(prereg=pre, rule=rule, status=status, families_declared=list(rule["families"]),
                                   generated_at_note="deterministic results; timestamps only in registry", data_end=str(SEARCH_END.date()))
    if merged["R"] is None:
        results["verdict"] = "NO_DATA: no family produced a trial matrix; zero finalists by default; nothing was tested"
        results["finalists"] = []
        if write:
            write_results(results, results_dir, tag)
        return results
    R = merged["R"]
    bench = bench_returns(data)
    if not R.index.equals(bench.index):
        raise SearchDisciplineError("matrix index != search calendar")
    ana = G.global_analysis(R, bench, rule, family_of=merged["family_of"], n_extra_raw=merged["n_extra"], seed=seed, B=B, onc_kwargs=onc_kwargs)
    tbl = ana.pop("table")
    ppy = float(rule["periods_per_year"])
    results.update(analysis=ana, store_info=merged["info"], finalists=ana["finalists"],
                   benchmarks=dict(btc_buy_and_hold=_bh_stats(bench, ppy), cash=dict(sharpe_ann=0.0, total_return=0.0)),
                   family_summary=family_summary(R, merged["family_of"], tbl, rule, seed),
                   cost_sensitivity=cost_sensitivity(merged, bench, rule),
                   calibration=run_calibration(len(R), rule, calibration, seed) if calibration is not None else {},
                   finalist_detail=tbl.loc[ana["finalists"]].reset_index().to_dict("records") if ana["finalists"] else [],
                   top_by_dsr_raw=tbl.sort_values(["dsr_raw", "sr_ann"], ascending=False).head(20).reset_index().rename(columns={"index": "config_id"}).to_dict("records"),
                   meta_of_top=merged["meta"].loc[tbl.sort_values(["dsr_raw", "sr_ann"], ascending=False).head(20).index].reset_index().to_dict("records"))
    results["verdict"] = verdict_text(results)
    registry.append(dict(kind="search_analysis", hypothesis_id=MASTER_ID, N_raw=ana["N_raw"], N_eff=ana["N_eff_onc"], pbo=ana["pbo"]["pbo"],
                         spa_p=ana["tests"]["spa_p_consistent"], rc_p=ana["tests"]["rc_p"], finalists=ana["finalists"],
                         prereg_sha256=pre["sha256"], prereg_modified=pre["modified_since_first"]))
    if write:
        write_results(results, results_dir, tag, table=tbl)
    return results


def verdict_text(res: Dict[str, Any]) -> str:
    a = res["analysis"]
    if not res["finalists"]:
        reasons = []
        c = a["checks"]
        if c["n_dsr_pass"] == 0:
            reasons.append(f"no configuration reaches DSR > {a['rule_applied']['dsr_threshold']} (best Sharpe {a['best_sr_ann']:.2f} vs expected best-of-N under the null {a['e_max_sr_raw_ann']:.2f})")
        if not c["pbo_ok"]:
            reasons.append(f"PBO = {a['pbo']['pbo']:.2f} is not < {a['rule_applied']['pbo_max']}")
        if not c["spa_rc_ok"]:
            reasons.append(f"SPA p = {a['tests']['spa_p_consistent']:.3f}, RC p = {a['tests']['rc_p']:.3f} (need both < {a['rule_applied']['spa_alpha']})")
        if c["n_beat_vm"] == 0:
            reasons.append("no configuration beats its vol-matched buy-and-hold net of costs")
        return "NULL RESULT: zero finalists. No strategy survives the pre-declared rule" + (" (" + "; ".join(reasons) + ")" if reasons else "") + ". The TEST split is NOT opened."
    return f"{len(res['finalists'])} finalist(s) pass the search-phase rule: {', '.join(res['finalists'])}. They go to the one-shot TEST phase (python -m cre.search.runner --test)."


# ---------------------------------------------------------------------------------------------------------------------
def _fmt(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else (f"{x:.{d}f}" if isinstance(x, (float, np.floating)) else str(x))


def render_md(res: Dict[str, Any]) -> str:
    L: List[str] = []
    L.append("# MASTER_search: results of the mass hypothesis search\n")
    L.append(f"**Verdict:** {res['verdict']}\n")
    p = res["prereg"]
    L.append(f"Prereg sha256 `{p['sha256']}` (first seen `{p['first_seen_sha256']}`); modified since first sight: **{p['modified_since_first']}**"
             + (" (AMENDMENT: results are exploratory)" if p["modified_since_first"] else "") + ". Search rows <= 2023-12-31 only; analysis window 2018-01-01..2023-12-31. TEST not touched by the search.\n")
    L.append("## Families\n")
    L.append("| family | status | N configs | N ever | failed configs | seconds |\n|---|---|---|---|---|---|")
    for n in res["families_declared"]:
        s = res["status"].get(n)
        info = res.get("store_info", {}).get(n)
        if s is None and info:
            s = dict(status="STORED")
        s = s or dict(status="NOT_RUN")
        L.append(f"| {n} | {s['status']}{(' ' + s['error'][:80]) if s.get('error') else ''} | {info['n'] if info else 0} | {info['n_ever'] if info else 0} | {info['n_failed'] if info else 0} | {s.get('seconds', '')} |")
    if "analysis" not in res:
        return "\n".join(L) + "\n"
    a = res["analysis"]
    L.append("\n## Global statistics\n")
    L.append(f"* T = {a['T']} days. N (current matrix) = {a['N']}; **N_raw = {a['N_raw']}**; **N_eff (ONC-lite) = {a['N_eff_onc']:.0f}** ({a['onc']['method']}, k={a['onc']['k']}, silhouette {_fmt(a['onc']['silhouette'])}); N_eff (eigenvalue participation ratio) = {a['N_eff_eigen']:.1f} (sensitivity).")
    L.append(f"* Cross-sectional variance of per-period Sharpe V = {a['sr_var_per_period']:.3e}. Expected best Sharpe under the null (annualised): N_raw {a['e_max_sr_raw_ann']:.2f}, N_eff {a['e_max_sr_eff_ann']:.2f} [PROOF under iid]. Best observed net Sharpe: {a['best_sr_ann']:.2f} (`{a['best_sr_id']}`).")
    b = res["benchmarks"]["btc_buy_and_hold"]
    L.append(f"* Benchmarks on the same window: BTC buy-and-hold Sharpe {b['sharpe_ann']:.2f}, CAGR {b['cagr']:.1%}, max drawdown {b['max_drawdown']:.1%}; cash 0. The decision benchmark is vol-matched BTC buy-and-hold.")
    pb = a["pbo"]
    L.append(f"* **PBO (CSCV, S={pb['S']}, {pb['n_combos']} splits, {pb['n_used']}/{pb['n_total']} columns{', SUBSAMPLED' if pb['subsampled'] else ''}) = {pb['pbo']:.3f}**; mean IS Sharpe of IS-best {pb['mean_is_sr_best']:.2f} vs its OOS Sharpe {pb['mean_oos_sr_of_is_best']:.2f}; P(OOS loss) {pb['prob_oos_loss']:.2f}.")
    t = a["tests"]
    L.append(f"* White reality check p = {t['rc_p']:.4f}; Hansen SPA p (lower / consistent / upper) = {t['spa_p_lower']:.4f} / {t['spa_p_consistent']:.4f} / {t['spa_p_upper']:.4f} (stationary bootstrap, mean block {t['mean_block']:.0f}, B = {t['B']}); null: no config beats its vol-matched buy-and-hold.")
    c = a["checks"]
    L.append("\n## Decision-rule funnel\n")
    L.append(f"| condition | result |\n|---|---|\n| configs with DSR(N_eff) > thr AND DSR(N_raw) > thr | {c['n_dsr_pass']} |\n| configs with net Sharpe > vol-matched B&H | {c['n_beat_vm']} |\n| PBO < {a['rule_applied']['pbo_max']} | {c['pbo_ok']} |\n| SPA p < {a['rule_applied']['spa_alpha']} and RC p < {a['rule_applied']['spa_alpha']} | {c['spa_rc_ok']} |\n| candidates (all conditions) | {c['n_candidates']} |\n| finalists (<= {a['rule_applied']['max_finalists']}, one per cluster) | {len(res['finalists'])} |")
    if res["finalists"]:
        L.append("\nFinalists:\n")
        for f in res["finalist_detail"]:
            L.append(f"* `{f['index'] if 'index' in f else f.get('config_id')}`: Sharpe {f['sr_ann']:.2f}, DSR_eff {f['dsr_eff']:.3f}, DSR_raw {f['dsr_raw']:.3f}, vol-matched B&H Sharpe {f['sr_vm_bh']:.2f}")
    else:
        L.append("\n**Zero finalists.** Under the pre-declared rule no configuration is distinguishable from the best result expected by chance among this many trials. This is a valid outcome, not a failure of the pipeline; it is not proof that no edge exists (low power against small edges).")
    L.append("\n## Per family\n")
    L.append("| family | N | best Sharpe | median Sharpe | best DSR (N_eff) | best DSR (N_raw) | beat vol-matched B&H | PBO within family |\n|---|---|---|---|---|---|---|---|")
    for f, d in res["family_summary"].items():
        L.append(f"| {f} | {d['n']} | {d['best_sr_ann']:.2f} | {d['median_sr_ann']:.2f} | {d['best_dsr_eff']:.3f} | {d['best_dsr_raw']:.3f} | {d['n_beat_vm_bh']} | {_fmt(d['pbo_within_family'], 2)} |")
    L.append("\n## Top 20 configurations by DSR (N_raw)\n")
    L.append("| config | family | Sharpe | DSR eff | DSR raw | vol-matched B&H Sharpe | haircut Sharpe (Bonferroni, N_raw) | MinTRL (days) |\n|---|---|---|---|---|---|---|---|")
    for r in res["top_by_dsr_raw"]:
        L.append(f"| `{r['config_id']}` | {r.get('family', '')} | {r['sr_ann']:.2f} | {r['dsr_eff']:.3f} | {r['dsr_raw']:.3f} | {r['sr_vm_bh']:.2f} | {r['haircut_sr_bonf_raw']:.2f} | {_fmt(r['min_trl_days'], 0)} |")
    L.append("\n## Cost sensitivity (not used for decisions)\n")
    L.append("| cost multiplier | best Sharpe | best DSR (N_raw) | configs beating vol-matched B&H |\n|---|---|---|---|")
    for s in res["cost_sensitivity"]:
        L.append(f"| x{s['cost_multiplier']:g} | {s['best_sr_ann']:.2f} | {s['best_dsr_raw']:.3f} | {s['n_beat_vm_bh']} |")
    if res.get("calibration"):
        L.append("\n## Null calibration (zero-edge strategies, same T)\n")
        L.append("Best-of-N Sharpe under the null, and false-positive rate FPR = P(statistic of the selected best config > level). A calibrated test has FPR at or below the nominal 1 - level.\n")
        for k, v in res["calibration"].items():
            if k == "rule_fpr_iid":
                L.append(f"* Whole decision rule on pure noise (N={v['N']}, {v['n_rep']} replications, B={200}): family-wise false-positive rate {v['rule_fpr']:.2f}; mean SPA p {v['spa_p_mean']:.2f}; mean PBO {v['pbo_mean']:.2f}.")
                continue
            L.append(f"* **{k}** (N={v['N']}, true independent {v['n_true_independent']}, reps {v['n_rep']}): best Sharpe mean {v['best_sr_ann_mean']:.2f} (theory E[max] {v['e_max_sr_ann_theory_mean']:.2f}); single pre-specified config PSR(0) uniformity KS p = {v['single_config_psr0_ks_pvalue']:.2f}; FPR at level 0.95: naive PSR(0) of the best {v['fpr_best_psr0_naive']['0.95']:.2f}, DSR(N_raw) {v['fpr_best_dsr_raw_N']['0.95']:.3f}, DSR(true N_eff) {v['fpr_best_dsr_oracle_neff']['0.95']:.3f}" + (f", DSR(ONC N_eff, mean {v['neff_onc_mean']:.1f}) {v['fpr_best_dsr_onc_neff']['0.95']:.3f}" if 'fpr_best_dsr_onc_neff' in v else "") + " (nominal 0.05).")
    L.append("\n## Caveats\n")
    L.append("* One historical path (2018-2023, two cycles); ex-post survivor assets; Binance USDT as a proxy for Firi; revised on-chain vintages; iid-based DSR/PSR are optimistic under volatility clustering (GARCH calibration above). [EMPIRICAL/ASSUMPTION]\n* A null result is not proof of no edge: the rule has low power against small edges, and the cost model is a scenario (0.90% per side, market orders). [ASSUMPTION]\n* Nothing was tuned after seeing results; any amendment is flagged above and counts as extra trials.")
    return "\n".join(L) + "\n"


def write_results(res: Dict[str, Any], results_dir: Path, tag: str = "MASTER_search", table: Optional[pd.DataFrame] = None) -> None:
    results_dir = Path(results_dir); results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / f"{tag}.json").write_text(json.dumps(_clean(res), indent=2, default=_jsonable, sort_keys=True))
    (results_dir / f"{tag}.md").write_text(render_md(res), encoding="utf-8")
    if table is not None:
        table.to_parquet(results_dir / f"{tag}_configs.parquet", compression="zstd")


# ---------------------------------------------------------------------------------------------------------------------
# TEST phase
# ---------------------------------------------------------------------------------------------------------------------
def returns_from_weights(weights: pd.DataFrame, asset_ret: pd.DataFrame, cost: float) -> pd.Series:
    """Search-window net returns of a held-weights path (same convention as TrialSet.from_weights) for integrity checks."""
    from .base import turnover_from_weights
    cal = search_calendar()
    w = weights.reindex(cal).fillna(0.0)
    r = asset_ret.reindex(columns=w.columns).reindex(cal).fillna(0.0)
    gross = (w.to_numpy() * r.to_numpy()).sum(axis=1)
    tov = turnover_from_weights(w.to_numpy()[:, None, :])[:, 0]
    return pd.Series(gross - tov * cost, index=cal)


def run_test_phase(results_json: Path | str, store_dir: Path | str = STORE_DIR, results_dir: Path | str = RESULTS_DIR,
                   registry_path: Optional[Path | str] = None, prereg_path: Path | str = MASTER_PREREG,
                   families: Optional[Dict[str, Family]] = None, data_loader=None, fx: Optional[pd.Series] = None,
                   package: str = "cre.search.families", tag: str = "MASTER_search_TEST") -> Dict[str, Any]:
    """One-shot TEST for the finalists of a saved analysis. Refuses to run twice (registry test lock per finalist)."""
    registry = Registry(registry_path) if registry_path else Registry()
    rule = load_decision_rule(prereg_path)
    saved = json.loads(Path(results_json).read_text())
    finalists = saved.get("finalists", [])
    pre = master_prereg_status(registry, prereg_path, record_if_new=False)
    out: Dict[str, Any] = dict(finalists=finalists, prereg=pre, test_start=str(TEST_START.date()))
    if pre["modified_since_first"]:
        out["verdict"] = "ABORTED: the prereg was modified after first sight (amendment); the TEST split stays closed"
        write_test_results(out, Path(results_dir), tag); return out
    if not finalists:
        out["verdict"] = "TEST NOT OPENED: zero finalists from the search phase (acceptable outcome under the pre-declared rule)"
        write_test_results(out, Path(results_dir), tag); return out
    cost = float(rule["cost_per_side"]); ppy = float(rule["periods_per_year"]); tcfg = rule["test"]
    token = registry.acquire_test_lock(f"{MASTER_ID}::TEST_PHASE", info=dict(finalists=finalists))
    data = data_loader(token) if data_loader else load_search_data(token=token)
    n_f = len(finalists); alpha = tcfg["family_alpha"] / n_f if tcfg.get("bonferroni", True) else tcfg["family_alpha"]
    out["alpha_bonferroni"] = alpha
    close = data.close
    ret = close.pct_change(fill_method=None)
    stored = {}
    results = []
    for cid in finalists:
        fam_name = cid.split(":")[0]
        res: Dict[str, Any] = dict(config_id=cid)
        try:
            registry.acquire_test_lock(f"{MASTER_ID}::{cid}", info=dict(alpha=alpha))
        except TestAlreadyRunError as e:
            res.update(passed=False, error=f"one-shot lock: {e}"); results.append(res); continue
        try:
            fam = (families or {}).get(fam_name) or discover_family(fam_name, package)
            W = fam.weights_for(data, cid)
            W = W.reindex(columns=[c for c in W.columns if c in close.columns]).fillna(0.0)
            if fam_name not in stored:
                stored[fam_name] = load_trialset(fam_name, store_dir)
            chk = returns_from_weights(W, ret, cost)
            ref = stored[fam_name].returns[cid]
            integrity = float(np.max(np.abs(chk.to_numpy() - ref.to_numpy())))
            res["integrity_max_abs_diff"] = integrity
            if integrity > 1e-8:
                res.update(passed=False, error="integrity: weights_for does not reproduce the searched returns")
                results.append(res); continue
            Wt = W.loc[TEST_START:]
            Wt = Wt[Wt.index <= close.index.max()]
            btc = "BTC"
            cfg_t = TaxConfig(rate=tcfg["tax_rate"], method=tcfg["tax_method"], loss_mode=tcfg["loss_mode"], cash_drag=False, enabled=True)
            cfg_0 = TaxConfig(rate=tcfg["tax_rate"], method=tcfg["tax_method"], loss_mode=tcfg["loss_mode"], cash_drag=False, enabled=False)
            s_pre = simulate_after_tax(Wt, close, cost, cfg_0, fx=fx)
            s_tax = simulate_after_tax(Wt, close, cost, cfg_t, fx=fx)
            r_bh = ret[btc].reindex(Wt.index)
            w_vm = float(min(1.0, s_pre["returns"].std(ddof=1) / r_bh.iloc[1:].std(ddof=1)))
            Wvm = pd.DataFrame(0.0, index=Wt.index, columns=Wt.columns); Wvm[btc] = w_vm
            v_pre = simulate_after_tax(Wvm, close, cost, cfg_0, fx=fx)
            v_tax = simulate_after_tax(Wvm, close, cost, cfg_t, fx=fx)
            rs, rv = s_pre["returns"], v_pre["returns"]
            d = (rs - rv.reindex(rs.index)).dropna().to_numpy()
            p = G.stationary_bootstrap_p(d, B=int(tcfg["bootstrap_B"]), mean_block=tcfg["bootstrap_mean_block"], seed=int(rule["default_seed"]))
            sr_s = float(G.sharpe_ann(rs.to_numpy(), ppy)[0]); sr_v = float(G.sharpe_ann(rv.to_numpy(), ppy)[0])
            res.update(vm_weight=w_vm, after_tax_total_return=s_tax["total_return"], vm_after_tax_total_return=v_tax["total_return"],
                       pre_tax_net_total_return=s_pre["total_return"], sharpe_pre_tax=sr_s, sharpe_vm=sr_v, tax_paid=s_tax["tax_paid"],
                       latent_tax=s_tax["latent_tax"], bootstrap_p=p, fx_assumed=s_tax["fx_assumed"], n_days=int(len(Wt)),
                       crit=dict(positive_after_tax=bool(s_tax["total_return"] > 0), beats_vm_after_tax=bool(s_tax["terminal_after_tax"] > v_tax["terminal_after_tax"]),
                                 sharpe_beats_vm=bool(sr_s > sr_v), bootstrap_p_below_alpha=bool(p < alpha)))
            res["passed"] = bool(all(res["crit"].values()))
        except Exception as e:  # noqa: BLE001
            res.update(passed=False, error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
        results.append(res)
    out["results"] = results
    out["n_passed"] = int(sum(r.get("passed", False) for r in results))
    out["verdict"] = (f"{out['n_passed']} of {n_f} finalists pass TEST (Bonferroni alpha {alpha:.4f}). " +
                      ("These are the only candidates; a pass on one path is evidence, not proof." if out["n_passed"] else "No finalist passes TEST: the null result stands."))
    write_test_results(out, Path(results_dir), tag)
    return out


def write_test_results(out: Dict[str, Any], results_dir: Path, tag: str) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / f"{tag}.json").write_text(json.dumps(_clean(out), indent=2, default=_jsonable, sort_keys=True))
    L = [f"# MASTER_search TEST phase\n", f"**{out['verdict']}**\n", f"Finalists: {out['finalists'] or 'none'}\n"]
    for r in out.get("results", []):
        L.append(f"* `{r['config_id']}`: passed={r.get('passed')}; " + (f"error={r['error']}" if r.get("error") else
                 f"after-tax return {r['after_tax_total_return']:.1%} vs vol-matched B&H {r['vm_after_tax_total_return']:.1%}; Sharpe {r['sharpe_pre_tax']:.2f} vs {r['sharpe_vm']:.2f}; bootstrap p {r['bootstrap_p']:.3f} (alpha {out['alpha_bonferroni']:.4f})"))
    (results_dir / f"{tag}.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--families", default=",".join(FAMILY_NAMES))
    ap.add_argument("--no-generate", action="store_true")
    ap.add_argument("--no-causality", action="store_true")
    ap.add_argument("--no-calibration", action="store_true")
    ap.add_argument("--test", action="store_true", help="one-shot TEST phase for the finalists of the last analysis")
    ap.add_argument("--api", action="store_true")
    a = ap.parse_args(argv)
    if a.api:
        print(API_SUMMARY); return 0
    if a.test:
        out = run_test_phase(RESULTS_DIR / "MASTER_search.json")
        print(out["verdict"]); return 0
    res = run_search([n for n in a.families.split(",") if n], generate=not a.no_generate,
                     causality_cuts=() if a.no_causality else ("2021-06-30",),
                     calibration=None if a.no_calibration else DEFAULT_CALIBRATION)
    print(res["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
