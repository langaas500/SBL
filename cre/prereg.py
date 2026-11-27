"""Pre-registration: /home/user/SBL/experiments/prereg/<id>.md must exist before a hypothesis can run.

The sha256 of the file is stored in the registry at FIRST sight; later changes are flagged (and block the TEST stage).

Machine-readable declaration: the markdown must contain exactly one fenced block ```json ... ``` with keys
  selection_metric : 'sharpe' | 'net_cagr' | 'calmar'         rule used to pick params on TRAIN (higher is better)
  criteria_cost_preset : cost preset used for selection/validation/pass-fail (default 'kraken_base')
  validation_criteria : {min_sharpe, min_net_cagr, min_excess_cagr_vs_bh, min_round_trips, max_drawdown}  (all optional)
  test_criteria : {min_net_cagr, min_dsr}                     evaluated on TEST under criteria_cost_preset
  capital_nok : simulated capital (default 100000)
Unknown keys are rejected so typos cannot silently disable a criterion.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from . import ROOT

PREREG_DIR = ROOT / "experiments" / "prereg"
_VAL_KEYS = {"min_sharpe", "min_net_cagr", "min_excess_cagr_vs_bh", "min_round_trips", "max_drawdown"}
_TEST_KEYS = {"min_net_cagr", "min_dsr"}
_TOP = {"selection_metric", "criteria_cost_preset", "validation_criteria", "test_criteria", "capital_nok", "tax"}


class PreregMissing(RuntimeError):
    pass


@dataclass
class PreregSpec:
    selection_metric: str = "sharpe"
    criteria_cost_preset: str = "kraken_base"
    validation_criteria: Dict[str, float] = None
    test_criteria: Dict[str, float] = None
    capital_nok: float = 100_000.0
    tax: Dict[str, object] = None


@dataclass
class PreregCheck:
    sha256: str
    first_seen: bool
    modified_since_first: bool
    spec: PreregSpec
    path: Path


def prereg_path(hypothesis_id: str, directory: Path = PREREG_DIR) -> Path:
    return Path(directory) / f"{hypothesis_id}.md"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_spec(text: str) -> PreregSpec:
    blocks = re.findall(r"```json\s*(.*?)```", text, flags=re.S)
    if len(blocks) != 1:
        raise ValueError("prereg must contain exactly one ```json block")
    d = json.loads(blocks[0])
    bad = set(d) - _TOP
    if bad:
        raise ValueError(f"unknown prereg keys {bad}")
    v = d.get("validation_criteria", {}); t = d.get("test_criteria", {})
    if set(v) - _VAL_KEYS or set(t) - _TEST_KEYS:
        raise ValueError("unknown criteria keys")
    if d.get("selection_metric", "sharpe") not in ("sharpe", "net_cagr", "calmar"):
        raise ValueError("bad selection_metric")
    return PreregSpec(d.get("selection_metric", "sharpe"), d.get("criteria_cost_preset", "kraken_base"), v, t,
                      float(d.get("capital_nok", 100_000.0)), d.get("tax", {}))


def check_prereg(hypothesis_id: str, registry, directory: Path = PREREG_DIR, timestamp: Optional[float] = None) -> PreregCheck:
    p = prereg_path(hypothesis_id, directory)
    if not p.exists():
        raise PreregMissing(f"refusing to run {hypothesis_id!r}: {p} does not exist")
    sha = sha256_file(p)
    first = registry.first_prereg_sha(hypothesis_id)
    if first is None:
        registry.append(dict(kind="prereg", hypothesis_id=hypothesis_id, sha256=sha, path=str(p)), timestamp)
        return PreregCheck(sha, True, False, parse_spec(p.read_text()), p)
    return PreregCheck(sha, False, first != sha, parse_spec(p.read_text()), p)
