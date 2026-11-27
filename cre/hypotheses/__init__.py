"""Hypothesis modules. Each module `hNN_name.py` must expose:

    HYPOTHESIS = Hypothesis(id="hNN_name", family="trend", description="...", expected_sign=+1,
                            param_grid={"n": [20, 50, 100]}, assets=["BTC", "ETH"], interval="1d")
    def signal(df: pd.DataFrame, params: dict) -> pd.Series:
        '''Target long/flat position in [0, 1], indexed like df. Value at index t may use ONLY rows <= t (decided at the
        close of bar t; the engine executes it at the open of bar t+1+delay). Must be causal: signal(df[:k]) == signal(df)[:k].'''
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Sequence


@dataclass
class Hypothesis:
    id: str
    family: str
    description: str
    expected_sign: int                      # +1: expected to earn a positive net edge; -1: expected negative (falsification)
    param_grid: Dict[str, Sequence]
    assets: List[str] = field(default_factory=lambda: ["BTC"])
    interval: str = "1d"


def expand_grid(grid: Dict[str, Sequence]) -> List[dict]:
    """Deterministic cartesian product (keys in sorted order)."""
    keys = sorted(grid)
    return [dict(zip(keys, vals)) for vals in itertools.product(*(grid[k] for k in keys))] or [{}]
