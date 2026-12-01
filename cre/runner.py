"""Hypothesis runner: prereg gate -> TRAIN grid -> pre-declared selection -> VALIDATION -> (only if declared criteria pass)
one-shot TEST -> JSON + markdown report. Can (and should often) conclude NO PROFITABLE STRATEGY.

Multi-asset hypotheses: each asset is backtested separately with the same params; selection and pass/fail use the
equal-weight MEAN of the metric across assets (ASSUMPTION, documented); per-asset numbers are reported.
"""
from __future__ import annotations

import importlib
import json
import math
import time
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import Callable, Dict, List, Optional, Union

import numpy as np
import pandas as pd

from . import ROOT
from . import stats as S
from .backtest import BacktestConfig, run_backtest
from .costs import PRESETS, get_preset
from .data import data_hash, fx_series, load_ohlcv
from .hypotheses import Hypothesis, expand_grid
from .prereg import PREREG_DIR, PreregCheck, check_prereg
from .registry import Registry
from .splits import SPLITS, SplitConfig, TestToken, slice_split, visible_until
from .tax import TaxConfig

RESULTS_DIR = ROOT / "experiments" / "results"
TEST_PRESETS = ["firi", "kraken_base", "kraken_10k", "firi_stress", "kraken_stress"]


class NonCausalSignal(RuntimeError):
    pass


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp,)):
        return str(x)
    return x


def get_signal(hyp_module: ModuleType, df: pd.DataFrame, params: dict) -> pd.Series:
    pos = hyp_module.signal(df, dict(params))
    if not isinstance(pos, pd.Series) or not pos.index.equals(df.index):
        raise ValueError("signal must return a Series with the same index as df")
    return pos.astype(float).fillna(0.0).clip(0.0, 1.0)


def assert_causal(hyp_module: ModuleType, df: pd.DataFrame, params: dict, fractions=(0.5, 0.8, 0.95)) -> None:
    """signal(df[:k]) must equal signal(df)[:k]; otherwise the signal peeks into the future."""
    full = get_signal(hyp_module, df, params)
    for f in fractions:
        k = int(len(df) * f)
        part = get_signal(hyp_module, df.iloc[:k], params)
        if not np.allclose(part.values, full.iloc[:k].values, atol=1e-9, equal_nan=True):
            raise NonCausalSignal(f"signal changes when future rows are removed (cut at {f:.0%}) - look-ahead")


def _default_loader(asset: str, interval: str) -> pd.DataFrame:
    return load_ohlcv(asset, interval)


class Runner:
    def __init__(self, registry: Optional[Registry] = None, prereg_dir: Path = PREREG_DIR, results_dir: Path = RESULTS_DIR,
                 data_loader: Callable[[str, str], pd.DataFrame] = _default_loader,
                 fx_loader: Callable[[pd.DatetimeIndex], pd.Series] = fx_series,
                 splits: SplitConfig = SPLITS, n_boot: int = 500, seed: int = 0, timestamp: Optional[float] = None):
        self.reg = registry or Registry()
        self.prereg_dir = Path(prereg_dir); self.results_dir = Path(results_dir)
        self.load = data_loader; self.fxl = fx_loader; self.splits = splits
        self.n_boot = n_boot; self.seed = seed; self.timestamp = timestamp

    # ------------------------------------------------------------------------------------------------
    def _cfg(self, preset: str, spec, taxdict: dict) -> BacktestConfig:
        tax = TaxConfig(**spec.tax) if spec.tax else TaxConfig()
        return BacktestConfig(capital_nok=spec.capital_nok, cost=get_preset(preset), tax=tax, seed=self.seed)

    def _eval(self, ctx: dict, pos: pd.Series, cfg: BacktestConfig, split: str):
        lo, hi = self.splits.bounds(split)
        df = ctx["df"]
        res = run_backtest(df, pos, cfg, fx=ctx["fx"], start=lo, end=hi)
        return res, S.summarize(res)

    def _bench(self, ctx: dict, cfg: BacktestConfig, split: str, strat_res) -> Dict[str, object]:
        df = ctx["df"]
        ones = pd.Series(1.0, index=df.index)
        bh, bh_m = self._eval(ctx, ones, cfg, split)
        r_s = S.returns_from_equity(strat_res.equity_net); r_b = S.returns_from_equity(bh.equity_net)
        w = S.vol_matched_weight(r_s, r_b)
        vm, vm_m = self._eval(ctx, pd.Series(w, index=df.index), cfg, split)
        cash_final = strat_res.initial_nok
        return dict(bh=bh, bh_m=bh_m, vm=vm, vm_m=vm_m, vm_weight=w,
                    cash_m=dict(net_cagr=0.0, final_net_nok=cash_final, sharpe=0.0))

    @staticmethod
    def _avg(ms: List[dict], key: str) -> float:
        v = [m[key] for m in ms if m and key in m and m[key] is not None and np.isfinite(m[key])]
        return float(np.mean(v)) if v else float("-inf")

    # ------------------------------------------------------------------------------------------------
    def run(self, hyp: Union[str, ModuleType]) -> dict:
        mod = importlib.import_module(f"cre.hypotheses.{hyp}") if isinstance(hyp, str) else hyp
        H: Hypothesis = mod.HYPOTHESIS
        pc: PreregCheck = check_prereg(H.id, self.reg, self.prereg_dir, self.timestamp)   # raises if missing
        spec = pc.spec
        out: dict = dict(hypothesis_id=H.id, family=H.family, description=H.description, expected_sign=H.expected_sign,
                         interval=H.interval, assets=H.assets, prereg_sha256=pc.sha256, prereg_first_seen=pc.first_seen,
                         prereg_modified_since_first=pc.modified_since_first, prereg_spec=asdict(spec),
                         splits=asdict(self.splits), stages={})
        grid = expand_grid(H.param_grid)
        taxd = spec.tax or {}
        # -------- data per asset
        ctxs = {}
        for a in H.assets:
            df = self.load(a, H.interval)
            ctxs[a] = dict(df=df, fx=self.fxl(df.index))
        out["fx_assumed"] = any(c["fx"].attrs.get("fx_assumed", False) for c in ctxs.values())
        out["data"] = {a: dict(first=str(c["df"].index[0]), last=str(c["df"].index[-1]), bars=len(c["df"]),
                               hash=data_hash(c["df"])) for a, c in ctxs.items()}
        # causality gate (on TRAIN-visible data only)
        for a, c in ctxs.items():
            tv = visible_until(c["df"], "train", self.splits)
            for p in (grid[0], grid[-1]):
                assert_causal(mod, tv, p)
        # -------- TRAIN grid
        cfg = self._cfg(spec.criteria_cost_preset, spec, taxd)
        train_rows = []
        for p in grid:
            per = {}
            for a, c in ctxs.items():
                tv = dict(c, df=visible_until(c["df"], "train", self.splits), fx=c["fx"])
                try:
                    pos = get_signal(mod, tv["df"], p)
                    _, m = self._eval(tv, pos, cfg, "train")
                except ValueError:
                    continue
                per[a] = m
                self.reg.log_run(H.id, H.family, p, "train", spec.criteria_cost_preset, asdict(cfg.tax), _clean(m),
                                 data_hash(tv["df"]), asset=a, timestamp=self.timestamp)
            score = self._avg(list(per.values()), spec.selection_metric)
            train_rows.append(dict(params=p, score=score, per_asset=_clean(per)))
        best = max(train_rows, key=lambda r: r["score"])          # ties -> first in grid order (max keeps first)
        out["stages"]["train"] = dict(selection_metric=spec.selection_metric, rows=train_rows, chosen=best["params"],
                                      n_configs=len(grid))
        # -------- VALIDATION
        vper, vbench, vres = {}, {}, {}
        for a, c in ctxs.items():
            vv = dict(c, df=visible_until(c["df"], "validation", self.splits))
            try:
                pos = get_signal(mod, vv["df"], best["params"])
                res, m = self._eval(vv, pos, cfg, "validation")
                b = self._bench(vv, cfg, "validation", res)
            except ValueError:
                continue
            vper[a] = m; vres[a] = res; vbench[a] = b
            self.reg.log_run(H.id, H.family, best["params"], "validation", spec.criteria_cost_preset, asdict(cfg.tax),
                             _clean(m), data_hash(vv["df"]), asset=a, timestamp=self.timestamp)
        ms = list(vper.values())
        excess = float(np.mean([vper[a]["net_cagr"] - vbench[a]["bh_m"]["net_cagr"] for a in vper])) if vper else float("-inf")
        measured = dict(min_sharpe=self._avg(ms, "sharpe"), min_net_cagr=self._avg(ms, "net_cagr"),
                        min_excess_cagr_vs_bh=excess, min_round_trips=self._avg(ms, "n_round_trips"),
                        max_drawdown=self._avg(ms, "max_drawdown"))
        checks = {}
        for k, thr in (spec.validation_criteria or {}).items():
            checks[k] = dict(threshold=thr, measured=measured[k], passed=bool(measured[k] <= thr if k == "max_drawdown" else measured[k] >= thr))
        val_pass = bool(vper) and all(c["passed"] for c in checks.values())
        out["stages"]["validation"] = dict(params=best["params"], per_asset=_clean(vper), checks=_clean(checks),
                                           passed=val_pass,
                                           benchmarks={a: _clean(dict(buy_hold=b["bh_m"], vol_matched_bh=b["vm_m"], vm_weight=b["vm_weight"]))
                                                       for a, b in vbench.items()})
        # -------- optional extra hard gate declared in the prereg and implemented in the hypothesis module
        # (TRAIN/VALIDATION-visible rows only; computed even if validation failed, for the record)
        gate_fn = getattr(mod, "PRE_TEST_GATE", None)
        gate = None
        if gate_fn is not None and vper:
            gate = gate_fn(self, mod, ctxs, best["params"], spec, visible_until, self.splits)
            out["stages"]["extra_gate"] = gate
            if not gate["passed"]:
                val_pass = False
                out["stages"]["validation"]["passed"] = False
                out["stages"]["validation"]["blocked_by_extra_gate"] = gate["failed"]
        if not val_pass:
            out["verdict"] = "NO_PROFITABLE_STRATEGY: pre-declared VALIDATION criteria / extra gate not met; TEST split was not touched."
            self.reg.append(dict(kind="verdict", hypothesis_id=H.id, verdict="validation_failed"), self.timestamp)
            return self._write(out)
        # -------- TEST (one shot)
        token: TestToken = self.reg.acquire_test_lock(H.id, dict(params=best["params"], prereg_sha=pc.sha256), self.timestamp)
        if pc.modified_since_first:
            out["warning"] = "PREREG FILE MODIFIED AFTER FIRST RUN: results are exploratory, not confirmatory."
        n_trials = self.reg.n_trials(H.family)
        sr_vars = self.reg.trial_sharpes(H.family)
        sr_var = float(np.var(sr_vars, ddof=1)) if len(sr_vars) > 1 else None
        tstage = dict(params=best["params"], presets={}, n_trials=n_trials, sr_var_trials=sr_var)
        presets = list(dict.fromkeys([spec.criteria_cost_preset] + TEST_PRESETS))
        for preset in presets:
            pcfg = self._cfg(preset, spec, taxd)
            per = {}
            for a, c in ctxs.items():
                full = dict(c, df=visible_until(c["df"], "test", self.splits, token))
                pos = get_signal(mod, full["df"], best["params"])
                try:
                    res, m = self._eval(full, pos, pcfg, "test")
                except ValueError:
                    continue
                b = self._bench(full, pcfg, "test", res)
                r = S.returns_from_equity(res.equity_net); rb = S.returns_from_equity(b["bh"].equity_net)
                ppy = m["ppy"]
                blk = max(5, int(ppy / 12))
                ci = S.block_bootstrap_ci(r, ppy, self.n_boot, blk, self.seed, r_ref=rb)
                dsr = S.deflated_sharpe(r, n_trials, sr_var)
                per[a] = dict(strategy=m, buy_hold=b["bh_m"], vol_matched_bh=b["vm_m"], vm_weight=b["vm_weight"],
                              cash=b["cash_m"], bootstrap_ci_95=ci, dsr=dsr, latent_tax_nok=m["latent_tax_nok"],
                              tax_table=res.tax_table.to_dict("records"), fx_assumed=res.fx_assumed)
                self.reg.log_run(H.id, H.family, best["params"], "test", preset, asdict(pcfg.tax), _clean(m),
                                 data_hash(full["df"]), asset=a, timestamp=self.timestamp)
            tstage["presets"][preset] = per
        crit = tstage["presets"][spec.criteria_cost_preset]
        mean_cagr = float(np.mean([v["strategy"]["net_cagr"] for v in crit.values()])) if crit else float("-inf")
        mean_dsr = float(np.nanmean([v["dsr"]["dsr"] for v in crit.values()])) if crit else float("nan")
        tc = spec.test_criteria or {}
        tchecks = {}
        if "min_net_cagr" in tc:
            tchecks["min_net_cagr"] = dict(threshold=tc["min_net_cagr"], measured=mean_cagr, passed=bool(mean_cagr > tc["min_net_cagr"]))
        if "min_dsr" in tc:
            tchecks["min_dsr"] = dict(threshold=tc["min_dsr"], measured=mean_dsr, passed=bool(mean_dsr >= tc["min_dsr"]))
        tstage["checks"] = tchecks
        tstage["passed"] = bool(crit) and all(c["passed"] for c in tchecks.values())
        out["stages"]["test"] = _clean(tstage)
        if tstage["passed"]:
            out["verdict"] = ("TEST_PASSED_PREDECLARED_CRITERIA: net of costs and tax under preset "
                              f"{spec.criteria_cost_preset!r}. This is ONE out-of-sample path; not proof of a durable edge.")
        else:
            out["verdict"] = "NO_PROFITABLE_STRATEGY: passed validation but failed pre-declared TEST criteria (net of costs and tax)."
        self.reg.append(dict(kind="verdict", hypothesis_id=H.id, verdict=out["verdict"][:40]), self.timestamp)
        return self._write(out)

    # ------------------------------------------------------------------------------------------------
    def _write(self, out: dict) -> dict:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        out = _clean(out)
        (self.results_dir / f"{out['hypothesis_id']}.json").write_text(json.dumps(out, indent=1))
        (self.results_dir / f"{out['hypothesis_id']}.md").write_text(render_markdown(out))
        return out


def _f(x, p=3):
    return "n/a" if x is None else f"{x:.{p}f}"


def render_markdown(o: dict) -> str:
    L = [f"# Result: {o['hypothesis_id']}", "", f"**Verdict: {o['verdict']}**", ""]
    if o.get("warning"):
        L += [f"> WARNING: {o['warning']}", ""]
    if o.get("prereg_modified_since_first"):
        L += ["> FLAG: prereg file changed since first sight.", ""]
    L += [f"Family `{o['family']}` | interval {o['interval']} | assets {o['assets']} | expected sign {o['expected_sign']}",
          f"Prereg sha256 `{o['prereg_sha256'][:16]}` (first seen: {o['prereg_first_seen']}) | FX assumed (not ECB): {o['fx_assumed']}",
          "", o["description"], "", "## Data"]
    for a, d in o["data"].items():
        L.append(f"- {a}: {d['first']} .. {d['last']} ({d['bars']} bars, hash {d['hash']})")
    tr = o["stages"]["train"]
    L += ["", f"## TRAIN grid ({tr['n_configs']} configs; selection metric `{tr['selection_metric']}`, chosen {tr['chosen']})",
          "| params | score |", "|---|---|"]
    for r in tr["rows"][:40]:
        L.append(f"| {r['params']} | {_f(r['score'])} |")
    v = o["stages"]["validation"]
    L += ["", f"## VALIDATION (chosen params {v['params']}) passed={v['passed']}", "| criterion | threshold | measured | pass |", "|---|---|---|---|"]
    for k, c in v["checks"].items():
        L.append(f"| {k} | {c['threshold']} | {_f(c['measured'])} | {c['passed']} |")
    L += ["", "| asset | net CAGR | Sharpe | maxDD | round trips | B&H CAGR | vol-matched B&H CAGR |", "|---|---|---|---|---|---|---|"]
    for a, m in v["per_asset"].items():
        b = v["benchmarks"][a]
        L.append(f"| {a} | {_f(m['net_cagr'])} | {_f(m['sharpe'])} | {_f(m['max_drawdown'])} | {m['n_round_trips']} | "
                 f"{_f(b['buy_hold']['net_cagr'])} | {_f(b['vol_matched_bh']['net_cagr'])} |")
    if "test" in o["stages"]:
        t = o["stages"]["test"]
        L += ["", f"## TEST (one shot) passed={t['passed']} | n_trials(family)={t['n_trials']}", "| criterion | threshold | measured | pass |", "|---|---|---|---|"]
        for k, c in t["checks"].items():
            L.append(f"| {k} | {c['threshold']} | {_f(c['measured'])} | {c['passed']} |")
        for preset, per in t["presets"].items():
            L += ["", f"### cost preset `{preset}` (tax on; latent tax included in net)",
                  "| asset | net CAGR | Sharpe | Sharpe 95% CI | maxDD | trips | latent tax NOK | B&H CAGR | vol-matched CAGR | dCAGR vs B&H 95% CI | DSR |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
            for a, d in per.items():
                m = d["strategy"]; ci = d["bootstrap_ci_95"]
                L.append(f"| {a} | {_f(m['net_cagr'])} | {_f(m['sharpe'])} | [{_f(ci['sharpe'][0],2)}, {_f(ci['sharpe'][1],2)}] | "
                         f"{_f(m['max_drawdown'])} | {m['n_round_trips']} | {_f(m['latent_tax_nok'],0)} | {_f(d['buy_hold']['net_cagr'])} | "
                         f"{_f(d['vol_matched_bh']['net_cagr'])} | [{_f(ci['cagr_diff_vs_ref'][0],3)}, {_f(ci['cagr_diff_vs_ref'][1],3)}] | {_f(d['dsr']['dsr'])} |")
    L += ["", "All numbers are simulated net of the stated cost preset and Norwegian tax (22%, see cre/tax.py flags). "
          "Cash earns 0. Claims are EMPIRICAL on the stated single historical path; costs presets are ASSUMPTIONS."]
    return "\n".join(L) + "\n"


def main(argv=None) -> None:  # python -m cre.runner h00_buy_and_hold_sanity
    import sys
    ids = (argv or sys.argv[1:])
    for i in ids:
        r = Runner().run(i)
        print(i, "->", r["verdict"])


if __name__ == "__main__":
    main()
