"""After-tax simulation of a held-weights path with the Norwegian tax ledger (cre/tax.py), used ONLY in the TEST phase.

Model [ASSUMPTION unless stated]:
  * weights[t] is the target weight held over day t; trades happen at the PREVIOUS close (= open of day t) and only when the
    target weight vector changes (positions drift in between), at price * (1 +/- 0) with a proportional cost `cost_per_side` on the
    traded notional (fee + spread + slippage, same as the search period). Cost is added to the basis on buys and deducted from the
    proceeds on sells (Skatteetaten rule, EMPIRICAL per cre/tax.py).
  * Tax is assessed per calendar year over ALL assets together (gains and losses net across assets; loss carry-forward per
    TaxConfig), paid from cash on the first day of the next year (cash may go negative = free financing of the tax, as
    `cash_drag=False` in the main engine; optimistic, flagged).
  * Prices are USD; NOK = USD * fx (previous fixing) if `fx` is given, else fx = 1 (USD proxy; ASSUMPTION, flagged in result).
  * Terminal value is liquidation value net of the sale cost and of latent tax on all unrealised gains.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

from ..tax import TaxConfig, TaxLedger


def simulate_after_tax(weights: pd.DataFrame, close: pd.DataFrame, cost_per_side: float, cfg: Optional[TaxConfig] = None,
                       capital: float = 1.0, fx: Optional[pd.Series] = None) -> Dict[str, object]:
    cfg = cfg or TaxConfig(rate=0.22, method="FIFO", loss_mode="carry_forward", cash_drag=False, enabled=True)
    dates = weights.index
    assets = list(weights.columns)
    P_now = close.reindex(columns=assets).reindex(dates)
    P_prev = close.reindex(columns=assets).shift(1).reindex(dates)
    if P_now.isna().any().any() or P_prev.isna().any().any():
        raise ValueError("close prices missing on the simulation dates")
    F_now = np.ones(len(dates)); F_prev = np.ones(len(dates))
    if fx is not None:
        fxa = fx.reindex(fx.index.union(close.index)).ffill()
        F_now = fxa.reindex(dates).to_numpy(float); F_prev = fxa.shift(1).reindex(dates).to_numpy(float)
    W = np.nan_to_num(weights.to_numpy(float), nan=0.0)
    A = len(assets)
    ledgers = [TaxLedger(cfg) for _ in range(A)]
    master = TaxLedger(cfg)               # yearly realised result over all assets + loss carry
    units = np.zeros(A)
    cash = float(capital)
    c = float(cost_per_side)
    equity = np.empty(len(dates)); fees = 0.0; tax_paid = 0.0
    prev_w = np.zeros(A)
    prev_year = dates[0].year
    for i, d in enumerate(dates):
        if d.year != prev_year:
            t = master.settle_year(prev_year)
            cash -= t; tax_paid += t
            prev_year = d.year
        pp = P_prev.iloc[i].to_numpy(float) * F_prev[i]
        pn = P_now.iloc[i].to_numpy(float) * F_now[i]
        w = W[i]
        if not np.allclose(w, prev_w, atol=1e-12):
            E = cash + float((units * pp).sum())
            target = w * E
            cur = units * pp
            delta = target - cur
            for a in np.where(delta < -1e-12)[0]:                       # sells first
                x = min(-delta[a], cur[a])
                u = x / pp[a]
                u = min(u, ledgers[a].units)
                proceeds = u * pp[a] * (1 - c)
                gain = ledgers[a].sell(d.year, u, proceeds)
                master.realized[d.year] = master.realized.get(d.year, 0.0) + gain
                units[a] -= u; cash += proceeds; fees += u * pp[a] * c
            buys = np.clip(delta, 0, None)
            need = float(buys.sum() * (1 + c))
            f = 1.0 if need <= max(cash, 0.0) + 1e-12 else max(cash, 0.0) / need
            for a in np.where(buys > 1e-12)[0]:
                x = buys[a] * f
                u = x / pp[a]
                cost = x * (1 + c)
                ledgers[a].buy(u, cost)
                units[a] += u; cash -= cost; fees += x * c
            prev_w = w
        equity[i] = cash + float((units * pn).sum())
    # liquidation at the last close
    pn = P_now.iloc[-1].to_numpy(float) * F_now[-1]
    liq = float((units * pn).sum() * (1 - c))
    basis = sum(l.basis for l in ledgers)
    year = dates[-1].year
    net = master.realized.get(year, 0.0) + (liq - basis) + (master.carry if cfg.loss_mode == "carry_forward" else 0.0)
    latent = master._tax_from(net)[0] if cfg.enabled else 0.0
    terminal = cash + liq - latent
    eq = pd.Series(equity, index=dates)
    return dict(equity=eq, terminal_after_tax=float(terminal), total_return=float(terminal / capital - 1.0),
                tax_paid=float(tax_paid), latent_tax=float(latent), fees=float(fees), fx_assumed=fx is None,
                returns=eq.pct_change().dropna())
