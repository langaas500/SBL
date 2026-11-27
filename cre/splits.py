"""Fixed chronological splits, a LOCKED test split, and purged/embargoed walk-forward for ML.

TRAIN      : start .. 2021-12-31
VALIDATION : 2022-01-01 .. 2023-12-31
TEST       : 2024-01-01 .. end      (LOCKED: reachable only with a TestToken minted by registry.Registry.acquire_test_lock)

PROOF (design): a TestToken can only be created by `_mint_token`, which the registry calls after atomically appending a
one-shot lock record to the append-only JSONL; a second acquisition for the same hypothesis id raises TestAlreadyRunError.
Caveat (ASSUMPTION): this is a process-discipline guard, not a security boundary; a determined user can read the data files.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Optional, Tuple

import numpy as np
import pandas as pd


class TestAlreadyRunError(RuntimeError):
    __test__ = False


class TestLockedError(PermissionError):
    __test__ = False


@dataclass(frozen=True)
class SplitConfig:
    train_end: str = "2021-12-31"
    val_start: str = "2022-01-01"
    val_end: str = "2023-12-31"
    test_start: str = "2024-01-01"

    def bounds(self, name: str) -> Tuple[Optional[pd.Timestamp], Optional[pd.Timestamp]]:
        """Inclusive [start, end] as UTC timestamps (None = open). end is the last *day* (whole day included)."""
        T = lambda s: pd.Timestamp(s, tz="UTC")
        day = pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
        if name == "train":
            return None, T(self.train_end) + day
        if name == "validation":
            return T(self.val_start), T(self.val_end) + day
        if name == "test":
            return T(self.test_start), None
        raise ValueError(name)


SPLITS = SplitConfig()
_SECRET = object()


class TestToken:
    """Capability object proving a one-shot test lock was recorded. Create only via Registry.acquire_test_lock."""
    __test__ = False

    def __init__(self, hypothesis_id: str, _key: object = None):
        if _key is not _SECRET:
            raise TestLockedError("TestToken can only be minted through the registry's one-shot lock")
        self.hypothesis_id = hypothesis_id


def _mint_token(hypothesis_id: str) -> TestToken:
    return TestToken(hypothesis_id, _SECRET)


def slice_split(df: pd.DataFrame, name: str, cfg: SplitConfig = SPLITS, token: Optional[TestToken] = None) -> pd.DataFrame:
    """Return rows of df inside the split. name='test' requires a TestToken."""
    if name == "test" and token is None:
        raise TestLockedError("TEST split is locked: use the runner (one-shot guard)")
    lo, hi = cfg.bounds(name)
    out = df
    if lo is not None:
        out = out[out.index >= lo]
    if hi is not None:
        out = out[out.index <= hi]
    return out


def visible_until(df: pd.DataFrame, name: str, cfg: SplitConfig = SPLITS, token: Optional[TestToken] = None) -> pd.DataFrame:
    """Data a signal may see when evaluating split `name` (everything up to the split end; warm-up included).
    For 'train' and 'validation' this NEVER includes test rows."""
    if name == "test":
        if token is None:
            raise TestLockedError("TEST split is locked")
        return df
    _, hi = cfg.bounds(name)
    return df[df.index <= hi]


def purged_walk_forward(n: int, n_splits: int = 5, min_train: int = 250, label_horizon: int = 1, embargo: int = 0,
                        expanding: bool = True, train_window: Optional[int] = None) -> Iterator[Tuple[np.ndarray, np.ndarray]]:
    """Forward-only walk-forward index generator with purging and embargo (Lopez de Prado style, adapted to forward folds).

    Test folds partition [min_train, n) into n_splits consecutive blocks. For a fold starting at s:
      train indices end at s - label_horizon - embargo (exclusive) -> labels of the last training samples (which look
      `label_horizon` bars ahead) never overlap the test block, and `embargo` extra bars are skipped.
    Because folds are forward-only, no training data lies after the test block, so no post-test embargo is needed.
    """
    if n <= min_train + n_splits:
        raise ValueError("not enough observations")
    edges = np.linspace(min_train, n, n_splits + 1).astype(int)
    for k in range(n_splits):
        s, e = edges[k], edges[k + 1]
        tr_end = s - label_horizon - embargo
        if tr_end <= 0:
            continue
        tr_start = 0 if expanding or train_window is None else max(0, tr_end - train_window)
        yield np.arange(tr_start, tr_end), np.arange(s, e)
