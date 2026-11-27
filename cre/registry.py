"""Append-only experiment registry (JSONL). Every run is logged; n_trials per family derives from it.

Record kinds: 'run' (a backtest evaluation), 'prereg' (first-seen sha256 of a pre-registration), 'test_lock' (one-shot
TEST access), 'verdict'. The file is only ever opened in append mode; records are never rewritten.
"""
from __future__ import annotations

import fcntl
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ROOT
from .splits import TestAlreadyRunError, TestToken, _mint_token

DEFAULT_PATH = ROOT / "experiments" / "registry.jsonl"


def _canon(x: Any) -> str:
    return json.dumps(x, sort_keys=True, default=str, separators=(",", ":"))


class Registry:
    def __init__(self, path: Path | str = DEFAULT_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    # ---- low level -------------------------------------------------------------------------------------
    def append(self, record: Dict[str, Any], timestamp: Optional[float] = None) -> Dict[str, Any]:
        rec = dict(record)
        rec.setdefault("ts", float(timestamp) if timestamp is not None else time.time())
        line = _canon(rec) + "\n"
        with open(self.path, "a", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(line); f.flush()
            fcntl.flock(f, fcntl.LOCK_UN)
        return rec

    def read(self) -> List[Dict[str, Any]]:
        out = []
        with open(self.path, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    out.append(json.loads(ln))
        return out

    # ---- runs --------------------------------------------------------------------------------------------
    def log_run(self, hypothesis_id: str, family: str, params: dict, split: str, cost_preset: str, tax_config: dict,
                metrics: dict, data_hash: str, asset: str = "", timestamp: Optional[float] = None, **extra) -> Dict[str, Any]:
        return self.append(dict(kind="run", hypothesis_id=hypothesis_id, family=family, params=params, split=split,
                                asset=asset, cost_preset=cost_preset, tax_config=tax_config, metrics=metrics,
                                data_hash=data_hash, **extra), timestamp)

    def n_trials(self, family: str) -> int:
        """Number of DISTINCT (hypothesis, params) configurations ever evaluated in the family (>=1)."""
        seen = {(r["hypothesis_id"], _canon(r["params"])) for r in self.read()
                if r.get("kind") == "run" and r.get("family") == family}
        return max(1, len(seen))

    def trial_sharpes(self, family: str) -> List[float]:
        """Per-period Sharpe estimates of the family's TRAIN trials (for the DSR cross-trial variance)."""
        d: Dict[Any, float] = {}
        for r in self.read():
            if r.get("kind") == "run" and r.get("family") == family and r.get("split") == "train":
                d[(r["hypothesis_id"], _canon(r["params"]))] = r["metrics"].get("sharpe_period", 0.0)
        return list(d.values())

    # ---- one-shot test lock --------------------------------------------------------------------------
    def has_test_run(self, hypothesis_id: str) -> bool:
        return any(r.get("kind") == "test_lock" and r.get("hypothesis_id") == hypothesis_id for r in self.read())

    def acquire_test_lock(self, hypothesis_id: str, info: Optional[dict] = None, timestamp: Optional[float] = None) -> TestToken:
        """Atomically record the one-and-only TEST access for this hypothesis; raises TestAlreadyRunError on a repeat."""
        with open(self.path, "a+", encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                f.seek(0)
                for ln in f:
                    if ln.strip():
                        r = json.loads(ln)
                        if r.get("kind") == "test_lock" and r.get("hypothesis_id") == hypothesis_id:
                            raise TestAlreadyRunError(f"TEST split already used for hypothesis {hypothesis_id!r}")
                rec = dict(kind="test_lock", hypothesis_id=hypothesis_id, info=info or {},
                           ts=float(timestamp) if timestamp is not None else time.time())
                f.seek(0, 2)
                f.write(_canon(rec) + "\n"); f.flush()
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
        return _mint_token(hypothesis_id)

    # ---- prereg hashes ---------------------------------------------------------------------------------
    def first_prereg_sha(self, hypothesis_id: str) -> Optional[str]:
        for r in self.read():
            if r.get("kind") == "prereg" and r.get("hypothesis_id") == hypothesis_id:
                return r["sha256"]
        return None
