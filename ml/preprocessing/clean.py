"""Cleaning of wide speed frames (index = timestamp, columns = sensor ids).

Rules (see docs/data_card.md):
* a raw value of 0 is a missing reading, never a speed;
* the index is made strictly regular at 5 minutes; duplicate timestamps keep the first record;
* imputation only carries past values forward, and only for short gaps.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.config import FREQ, IMPUTE_LIMIT_STEPS

STUCK_MIN_RUN = 24  # 2 hours of identical readings
STUCK_CAP = 69.0  # runs at the 70 mph cap are normal free-flow, not a fault


def zeros_to_nan(df: pd.DataFrame) -> pd.DataFrame:
    return df.mask(df == 0)


def regularize(df: pd.DataFrame, freq: str = FREQ) -> pd.DataFrame:
    df = df.sort_index(kind="stable")
    df = df[~df.index.duplicated(keep="first")]
    grid = pd.date_range(df.index.min(), df.index.max(), freq=freq, name=df.index.name or "timestamp")
    return df.reindex(grid)


def outage_mask(df: pd.DataFrame, min_fraction: float = 0.9) -> pd.Series:
    """Timestamps where at least ``min_fraction`` of sensors are missing."""
    return df.isna().mean(axis=1) >= min_fraction


def impute_past_only(df: pd.DataFrame, limit: int = IMPUTE_LIMIT_STEPS) -> pd.DataFrame:
    """Forward-fill per sensor for at most ``limit`` steps. Never uses future values."""
    return df.ffill(limit=limit)


def _run_lengths(mask: np.ndarray) -> list[int]:
    """Lengths of consecutive True runs in a 1-D boolean array."""
    if not mask.any():
        return []
    padded = np.concatenate([[False], mask, [False]])
    d = np.diff(padded.astype(int))
    return (np.flatnonzero(d == -1) - np.flatnonzero(d == 1)).tolist()


def stuck_runs(series: pd.Series, min_run: int = STUCK_MIN_RUN, cap: float = STUCK_CAP) -> int:
    v = series.to_numpy()
    same = np.zeros(len(v), dtype=bool)
    same[1:] = (v[1:] == v[:-1]) & ~np.isnan(v[1:]) & (v[1:] < cap)
    # a run of k equal values produces k-1 consecutive "same" flags
    return sum(1 for r in _run_lengths(same) if r + 1 >= min_run)


def longest_gap(series: pd.Series) -> int:
    runs = _run_lengths(series.isna().to_numpy())
    return max(runs) if runs else 0


def quality_report(raw: pd.DataFrame, clean: pd.DataFrame) -> dict:
    """Data-quality summary. ``raw`` is as read (zeros present), ``clean`` after cleaning."""
    out_mask = outage_mask(clean)
    return {
        "n_timestamps": int(len(clean)),
        "n_sensors": int(clean.shape[1]),
        "start": str(clean.index.min()),
        "end": str(clean.index.max()),
        "duplicate_timestamps": int(raw.index.duplicated().sum()),
        "inserted_timestamps": int(len(clean) - raw.index.nunique()),
        "raw_zero_pct": float(100 * (raw == 0).to_numpy().mean()),
        "missing_pct_overall": float(100 * clean.isna().to_numpy().mean()),
        "missing_pct_excluding_outages": float(100 * clean[~out_mask].isna().to_numpy().mean()),
        "outage_timestamps": int(out_mask.sum()),
        "missing_pct_by_sensor": {c: float(100 * clean[c].isna().mean()) for c in clean.columns},
        "longest_gap_steps_by_sensor": {c: longest_gap(clean[c]) for c in clean.columns},
        "stuck_runs_by_sensor": {c: stuck_runs(clean[c]) for c in clean.columns},
    }
