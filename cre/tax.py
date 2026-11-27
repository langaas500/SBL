"""Norwegian tax simulator for virtual assets (per income year = calendar year, UTC).

Facts (EMPIRICAL, Skatteetaten Skatte-ABC V-13, read 2026-11 in the audit): 22% rate; realised losses deductible; NO FIFO
requirement (taxpayer identifies the sold object, so FIFO / average / HIFO are all modelled as selectable ASSUMPTIONS about
what is acceptable and documented); transaction costs are added to entry value and deducted from exit value; crypto-to-crypto
swaps are realisations; NOK-denominated gain (merging principle) so all basis/proceeds are in NOK.

ASSUMPTIONS / flags:
  * loss_mode: what happens to a NEGATIVE yearly result
        'carry_forward' (default, conservative): loss reduces later years' gains, no cash refund
        'credit'      : refunded at the tax rate next year (assumes other taxable income to offset; optimistic)
        'ignore'      : loss has no value (most pessimistic)
  * Tax for year Y is settled on the first bar of Y+1 (cash_drag handled by the backtest engine).
  * Possible reclassification as business activity (virksomhet) for frequent trading, wealth tax, general anti-avoidance
    (year-end loss harvesting) are NOT modelled.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List

EPS = 1e-12


@dataclass(frozen=True)
class TaxConfig:
    rate: float = 0.22
    method: str = "FIFO"            # 'FIFO' | 'AVERAGE' | 'HIFO'
    loss_mode: str = "carry_forward"  # 'carry_forward' | 'credit' | 'ignore'
    cash_drag: bool = True          # True: tax debited from cash next year, forced sale if cash is short.
                                    # False: tax debited as negative cash (free financing; no forced sale)
    enabled: bool = True

    def __post_init__(self):
        if self.method not in ("FIFO", "AVERAGE", "HIFO"):
            raise ValueError("method must be FIFO, AVERAGE or HIFO")
        if self.loss_mode not in ("carry_forward", "credit", "ignore"):
            raise ValueError("loss_mode must be carry_forward, credit or ignore")


class TaxLedger:
    """Lot ledger in NOK. buy(): total cost incl. fees. sell(): net proceeds (after fees). Returns realised gain."""

    def __init__(self, cfg: TaxConfig):
        self.cfg = cfg
        self.lots: Deque[List[float]] = deque()  # [units, cost_per_unit_nok]
        self.realized: Dict[int, float] = {}
        self.carry: float = 0.0                 # negative number = loss carried forward
        self.assessed: Dict[int, float] = {}

    @property
    def units(self) -> float:
        return sum(l[0] for l in self.lots)

    @property
    def basis(self) -> float:
        return sum(l[0] * l[1] for l in self.lots)

    def buy(self, units: float, total_cost_nok: float) -> None:
        if units <= EPS:
            return
        if self.cfg.method == "AVERAGE" and self.lots:
            u0, c0 = self.lots[0]
            u = u0 + units
            self.lots[0] = [u, (u0 * c0 + total_cost_nok) / u]
        else:
            self.lots.append([units, total_cost_nok / units])

    def _pick(self) -> int:
        if self.cfg.method == "HIFO":
            return max(range(len(self.lots)), key=lambda i: self.lots[i][1])
        return 0  # FIFO (and AVERAGE which has one pooled lot)

    def sell(self, year: int, units: float, net_proceeds_nok: float) -> float:
        if units > self.units + 1e-9:
            raise ValueError(f"selling {units} > held {self.units}")
        remaining, basis_used = units, 0.0
        while remaining > EPS and self.lots:
            i = self._pick()
            u, c = self.lots[i]
            take = min(u, remaining)
            basis_used += take * c
            remaining -= take
            if u - take <= EPS:
                del self.lots[i]
            else:
                self.lots[i][0] = u - take
        gain = net_proceeds_nok - basis_used
        self.realized[year] = self.realized.get(year, 0.0) + gain
        return gain

    def _tax_from(self, net: float):
        """(tax, new_carry) for a yearly net result incl. carry."""
        c = self.cfg
        if net > 0:
            return c.rate * net, 0.0
        if c.loss_mode == "credit":
            return c.rate * net, 0.0       # negative tax = refund
        if c.loss_mode == "carry_forward":
            return 0.0, net
        return 0.0, 0.0

    def settle_year(self, year: int) -> float:
        """Assess tax for `year` (call once per year, in order). Negative = refund (loss_mode='credit')."""
        if not self.cfg.enabled:
            return 0.0
        yr = self.realized.get(year, 0.0)
        net = yr + (self.carry if self.cfg.loss_mode == "carry_forward" else 0.0)
        tax, self.carry = self._tax_from(net)
        self.assessed[year] = tax
        return tax

    def latent_tax(self, year: int, liquidation_net_proceeds_nok: float) -> float:
        """Tax that would arise for `year` if ALL holdings were sold now for the given net proceeds (non-mutating)."""
        if not self.cfg.enabled:
            return 0.0
        unreal = liquidation_net_proceeds_nok - self.basis
        net = self.realized.get(year, 0.0) + unreal + (self.carry if self.cfg.loss_mode == "carry_forward" else 0.0)
        return self._tax_from(net)[0]
