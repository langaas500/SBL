"""alloc_B_trend200_drawdown_overlay: slow 200d SMA long/flat overlay on a SLICE of a BTC/ETH spot position (drawdown cap).
Prereg: experiments/prereg/alloc_B_trend200_drawdown_overlay.md. Family 'explore' so the Deflated Sharpe uses the honest total
trial count.

Signal (prices only, no external series -> no publication lags): on_t = 1 if close_t > SMA200_t (200 rows incl. t) else 0 (flat in
the 199-row warm-up); weight_t = (1 - s) + s * on_t with s = overlay_share. Decided at the close of t, executed at the next open
by the engine. PRE_TEST_GATE implements the extra hard gates declared in the prereg (TRAIN gate, vol-matched B&H and Kraken
checks) and is called by the runner before the one-shot TEST lock is acquired.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import Hypothesis

N_SMA = 200   # fixed, NOT in the grid (only n=200 was ever looked at)

HYPOTHESIS = Hypothesis(
    id="alloc_B_trend200_drawdown_overlay", family="explore",
    description="200d SMA long/flat overlay on a share (0.5 or 1.0) of a BTC/ETH spot position; remainder held as core.",
    expected_sign=+1, param_grid={"overlay_share": [0.5, 1.0]}, assets=["BTC", "ETH"], interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    s = float(params["overlay_share"])
    c = df["close"]
    sma = c.rolling(N_SMA, min_periods=N_SMA).mean()
    on = (c > sma).astype(float)
    on[sma.isna()] = 0.0
    return ((1.0 - s) + s * on).clip(0.0, 1.0)


def _mean(vals):
    v = [x for x in vals if x is not None and np.isfinite(x)]
    return float(np.mean(v)) if v else float("nan")


def PRE_TEST_GATE(runner, mod, ctxs: dict, params: dict, spec, visible_until, splits) -> dict:
    """Extra hard gates from the prereg (TRAIN gate T1-T3, validation V1-V3). Uses TRAIN/VALIDATION-visible rows only."""
    from ..runner import get_signal
    items = {}

    def per_asset(split, preset):
        cfg = runner._cfg(preset, spec, spec.tax or {})
        rows = {}
        for a, c in ctxs.items():
            ctx = dict(c, df=visible_until(c["df"], split, splits))
            pos = get_signal(mod, ctx["df"], params)
            res, m = runner._eval(ctx, pos, cfg, split)
            b = runner._bench(ctx, cfg, split, res)
            rows[a] = dict(s=m, bh=b["bh_m"], vm=b["vm_m"])
        return rows

    tr = per_asset("train", "firi")
    g = lambda rows, k, f: _mean([r[k][f] for r in rows.values()])
    items["T1_maxdd_lt_bh"] = dict(strategy=g(tr, "s", "max_drawdown"), bh=g(tr, "bh", "max_drawdown"))
    items["T1_maxdd_lt_bh"]["passed"] = bool(items["T1_maxdd_lt_bh"]["strategy"] < items["T1_maxdd_lt_bh"]["bh"])
    items["T2_sharpe_ge_bh"] = dict(strategy=g(tr, "s", "sharpe"), bh=g(tr, "bh", "sharpe"))
    items["T2_sharpe_ge_bh"]["passed"] = bool(items["T2_sharpe_ge_bh"]["strategy"] >= items["T2_sharpe_ge_bh"]["bh"])
    items["T3_cagr_ge_volmatched_bh"] = dict(strategy=g(tr, "s", "net_cagr"), vol_matched_bh=g(tr, "vm", "net_cagr"))
    items["T3_cagr_ge_volmatched_bh"]["passed"] = bool(items["T3_cagr_ge_volmatched_bh"]["strategy"] >= items["T3_cagr_ge_volmatched_bh"]["vol_matched_bh"])
    for preset in ("firi", "kraken_base"):
        va = per_asset("validation", preset)
        k = f"V1_cagr_ge_volmatched_bh_{preset}"
        items[k] = dict(strategy=g(va, "s", "net_cagr"), vol_matched_bh=g(va, "vm", "net_cagr"), bh=g(va, "bh", "net_cagr"))
        items[k]["passed"] = bool(items[k]["strategy"] >= items[k]["vol_matched_bh"])
        if preset == "kraken_base":
            items["V2_kraken_cagr_sharpe"] = dict(net_cagr=g(va, "s", "net_cagr"), sharpe=g(va, "s", "sharpe"))
            items["V2_kraken_cagr_sharpe"]["passed"] = bool(items["V2_kraken_cagr_sharpe"]["net_cagr"] >= 0.04
                                                           and items["V2_kraken_cagr_sharpe"]["sharpe"] >= 0.30)
    items["V3_beats_cash_both"] = dict(passed=bool(items["V1_cagr_ge_volmatched_bh_firi"]["strategy"] > 0
                                                    and items["V2_kraken_cagr_sharpe"]["net_cagr"] > 0))
    passed = all(v["passed"] for v in items.values())
    failed = [k for k, v in items.items() if not v["passed"]]
    return dict(passed=passed, items=items, failed=failed)
