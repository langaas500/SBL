"""Cost model with separate components. Fees are FRACTIONS of notional (0.007 = 0.70%); *_bps fields are basis points.

Components: maker_fee, taker_fee, half_spread_bps, slippage_bps (+ optional sqrt market impact), fx_bps (NOK<->USD/EUR
conversion), other_bps, one-off deposit/withdraw costs, limit-order fill probability + partial fill fraction,
latency delay in bars, and stress behaviour (spread/slippage widening on shock bars).

Provenance (audit): Firi 0.70% flat fee: EMPIRICAL (firi.com/no/priser, 2026-11) but maker/taker split unverified (ASSUMPTION
that both = 0.70%). Kraken 0.40/0.80 (tier 1), 0.22/0.38 (>=$10K/30d): EMPIRICAL (kraken.com/pro/fees). Spreads, slippage,
Kraken NOK->EUR FX cost are ASSUMPTIONS (a single Firi snapshot showed 3-8% quoted spreads on thin books; not representative
of a time series). Presets are scenarios, not measurements.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict

import numpy as np


@dataclass(frozen=True)
class CostModel:
    name: str = "custom"
    maker_fee: float = 0.0
    taker_fee: float = 0.0
    half_spread_bps: float = 0.0
    slippage_bps: float = 0.0
    impact_coef_bps: float = 0.0      # extra bps = coef * sqrt(participation), participation = traded units / bar volume
    fx_bps: float = 0.0               # per trade, each side
    other_bps: float = 0.0
    deposit_pct: float = 0.0          # one-off, on initial capital (e.g. card deposit)
    deposit_fixed_nok: float = 0.0
    withdraw_fixed_nok: float = 0.0   # one-off at final liquidation
    limit_fill_prob: float = 1.0      # P(limit order fills on a bar where price touches the limit)
    partial_fill_frac: float = 1.0    # fraction of the order filled when it does fill
    delay_bars: int = 0               # extra latency on top of next-bar execution
    shock_threshold: float = 0.0      # |close/open-1| above this marks a shock bar (0 disables)
    shock_spread_mult: float = 1.0
    shock_slippage_mult: float = 1.0

    def fee_rate(self, order_type: str) -> float:
        return self.maker_fee if order_type == "limit" else self.taker_fee

    def other_rate(self) -> float:
        return (self.fx_bps + self.other_bps) / 1e4

    def impact_bps(self, participation: float) -> float:
        return self.impact_coef_bps * float(np.sqrt(max(participation, 0.0)))

    def market_price_factor(self, side: int, participation: float = 0.0, shock: bool = False) -> float:
        """Multiplicative adjustment to the reference price for a market order. side=+1 buy (price up), -1 sell."""
        sm = self.shock_spread_mult if shock else 1.0
        lm = self.shock_slippage_mult if shock else 1.0
        bps = self.half_spread_bps * sm + self.slippage_bps * lm + self.impact_bps(participation)
        return 1.0 + side * bps / 1e4

    def fill_fraction(self, rng: np.random.Generator) -> float:
        """Limit-order fill outcome: 0 (no fill) or partial_fill_frac."""
        if self.limit_fill_prob >= 1.0 or rng.random() < self.limit_fill_prob:
            return self.partial_fill_frac
        return 0.0

    def round_trip_bps(self, order_type: str = "market") -> float:
        """Approximate round-trip cost in bps of notional (no impact, no shock)."""
        per_side = self.fee_rate(order_type) * 1e4 + self.other_bps + self.fx_bps
        if order_type == "market":
            per_side += self.half_spread_bps + self.slippage_bps
        return 2 * per_side

    def with_(self, **kw) -> "CostModel":
        return replace(self, **kw)


ZERO = CostModel(name="zero")

PRESETS: Dict[str, CostModel] = {
    "zero": ZERO,
    # Firi: 0.70% both sides (maker/taker split unverified); 0.30% quoted spread assumed (observed snapshot far wider)
    "firi": CostModel("firi", 0.0070, 0.0070, half_spread_bps=15, slippage_bps=5, impact_coef_bps=20,
                      withdraw_fixed_nok=69, limit_fill_prob=0.7, partial_fill_frac=1.0),
    "kraken_base": CostModel("kraken_base", 0.0040, 0.0080, half_spread_bps=5, slippage_bps=3, impact_coef_bps=10,
                             fx_bps=25, limit_fill_prob=0.7),
    "kraken_10k": CostModel("kraken_10k", 0.0022, 0.0038, half_spread_bps=5, slippage_bps=3, impact_coef_bps=10,
                            fx_bps=25, limit_fill_prob=0.7),
    # stress: higher fees, wide spreads, 1-bar extra latency, spread blow-out on >5% bars, poor fills
    "firi_stress": CostModel("firi_stress", 0.0070, 0.0070, half_spread_bps=100, slippage_bps=30, impact_coef_bps=60,
                             withdraw_fixed_nok=69, limit_fill_prob=0.5, partial_fill_frac=0.5, delay_bars=1,
                             shock_threshold=0.05, shock_spread_mult=3.0, shock_slippage_mult=3.0),
    "kraken_stress": CostModel("kraken_stress", 0.0060, 0.0120, half_spread_bps=25, slippage_bps=15, impact_coef_bps=40,
                               fx_bps=50, limit_fill_prob=0.5, partial_fill_frac=0.5, delay_bars=1,
                               shock_threshold=0.05, shock_spread_mult=3.0, shock_slippage_mult=3.0),
}


def get_preset(name: str) -> CostModel:
    if name not in PRESETS:
        raise KeyError(f"unknown cost preset {name!r}; have {sorted(PRESETS)}")
    return PRESETS[name]
