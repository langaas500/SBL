"""Risk overlay: exposure limits, drawdown throttle, kill switch. Applied to a target-position series BEFORE the backtester.

The overlay tracks a frictionless shadow equity (position[t-1] * asset return[t]) using only past data, so every scaling
decision at close t depends on information up to t (causal). Costs/taxes are NOT in the shadow equity (documented
simplification); the real engine still charges them.

Throttle (defaults 10/20/30%): drawdown d of shadow equity from its running peak
    d < 10%        -> scale 1.00
    10% <= d < 20% -> scale 0.50
    20% <= d < 30% -> scale 0.25
    d >= 30%       -> KILL SWITCH: scale 0 (flat). Re-arms after `kill_cooldown_bars` bars (None = never; manual reset)
                      and the peak is reset to current equity on re-arm.
Optional daily-loss kill: a single-bar shadow loss beyond `max_bar_loss` triggers the kill switch as well.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import pandas as pd

CAPITALS_NOK = (10_000, 50_000, 100_000)


@dataclass(frozen=True)
class RiskLimits:
    max_exposure: float = 1.0                         # cap on target weight
    dd_limits: Tuple[float, float, float] = (0.10, 0.20, 0.30)
    dd_scales: Tuple[float, float, float] = (0.50, 0.25, 0.0)   # scale applied once each limit is breached
    kill_cooldown_bars: Optional[int] = None
    max_bar_loss: Optional[float] = None
    capital_nok: float = 100_000.0
    max_position_nok: Optional[float] = None          # absolute NOK exposure limit


def exposure_cap(position: pd.Series, limits: RiskLimits) -> pd.Series:
    cap = limits.max_exposure
    if limits.max_position_nok is not None:
        cap = min(cap, limits.max_position_nok / limits.capital_nok)
    return position.clip(0.0, cap)


def drawdown_throttle(position: pd.Series, close: pd.Series, limits: RiskLimits = RiskLimits()) -> pd.DataFrame:
    """Return DataFrame[position, scale, drawdown, killed]. `position[t]` is the (capped) target decided at close t."""
    pos = exposure_cap(position, limits).values
    ret = close.pct_change().fillna(0.0).values
    n = len(pos)
    out_pos = np.zeros(n); scale = np.ones(n); dd = np.zeros(n); killed = np.zeros(n, bool)
    eq, peak = 1.0, 1.0
    prev_applied = 0.0
    kill_at = None
    for t in range(n):
        r = prev_applied * ret[t]                  # position decided at t-1 earns return t
        eq *= 1 + r
        if limits.max_bar_loss is not None and r < -limits.max_bar_loss and kill_at is None:
            kill_at = t
        peak = max(peak, eq)
        d = 1 - eq / peak
        dd[t] = d
        s = 1.0
        for lim, sc in zip(limits.dd_limits, limits.dd_scales):
            if d >= lim:
                s = sc
        if s == 0.0 and kill_at is None:
            kill_at = t
        if kill_at is not None:
            if limits.kill_cooldown_bars is not None and t - kill_at >= limits.kill_cooldown_bars:
                kill_at = None; peak = eq; s = 1.0; dd[t] = 0.0           # re-arm
            else:
                s = 0.0; killed[t] = True
        scale[t] = s
        out_pos[t] = pos[t] * s
        prev_applied = out_pos[t]
    return pd.DataFrame({"position": out_pos, "scale": scale, "drawdown": dd, "killed": killed}, index=position.index)


def apply_risk(position: pd.Series, close: pd.Series, limits: RiskLimits = RiskLimits()) -> pd.Series:
    return drawdown_throttle(position, close, limits)["position"]
