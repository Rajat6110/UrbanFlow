"""Chronological train / validation / test splits with an embargo gap.

Rows are indexed by their *origin* time t. A row at t uses data up to t and predicts t+h.
The embargo removes the last ``embargo_steps`` origins before each boundary so that no training
target (t+h, h <= 60 min) falls inside the validation period, and no validation target inside test.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ml.config import EMBARGO_STEPS, TRAIN_FRAC, VAL_FRAC


@dataclass(frozen=True)
class Split:
    train_end: pd.Timestamp
    val_start: pd.Timestamp
    val_end: pd.Timestamp
    test_start: pd.Timestamp

    def as_dict(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.__dict__.items()}


def chronological_split(index: pd.DatetimeIndex, train: float = TRAIN_FRAC, val: float = VAL_FRAC,
                        embargo_steps: int = EMBARGO_STEPS) -> Split:
    n = len(index)
    i1, i2 = int(n * train), int(n * (train + val))
    return Split(
        train_end=index[i1 - embargo_steps - 1],
        val_start=index[i1],
        val_end=index[i2 - embargo_steps - 1],
        test_start=index[i2],
    )


def walk_forward_folds(index_until: pd.DatetimeIndex, n_folds: int = 3, val_days: int = 7,
                       embargo_steps: int = EMBARGO_STEPS) -> list[tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]]:
    """Expanding-window folds; the last fold's validation window ends at ``index_until[-1]``."""
    steps = val_days * 288
    n = len(index_until)
    folds = []
    for k in range(n_folds, 0, -1):
        v0 = n - k * steps
        v1 = min(n, v0 + steps)
        val_end_i = v1 - 1 if k == 1 else v1 - embargo_steps - 1
        folds.append((index_until[v0 - embargo_steps - 1], index_until[v0], index_until[val_end_i]))
    return folds


def assign(timestamps: pd.Series, split: Split) -> pd.Series:
    t = pd.Series(pd.to_datetime(timestamps.to_numpy()))
    out = pd.Series("embargo", index=t.index, dtype=object)
    out[t <= split.train_end] = "train"
    out[(t >= split.val_start) & (t <= split.val_end)] = "val"
    out[t >= split.test_start] = "test"
    return out
