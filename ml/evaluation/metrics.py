"""Regression metrics. All functions drop (y, p) pairs where either is NaN."""
from __future__ import annotations

import numpy as np


def _clean(y, p) -> tuple[np.ndarray, np.ndarray]:
    y, p = np.asarray(y, dtype="float64"), np.asarray(p, dtype="float64")
    ok = ~(np.isnan(y) | np.isnan(p))
    return y[ok], p[ok]


def mae(y, p) -> float:
    y, p = _clean(y, p)
    return float(np.mean(np.abs(y - p))) if y.size else float("nan")


def rmse(y, p) -> float:
    y, p = _clean(y, p)
    return float(np.sqrt(np.mean((y - p) ** 2))) if y.size else float("nan")


def masked_mape(y, p, min_true: float = 5.0) -> tuple[float, float]:
    """MAPE (%) over pairs with y >= min_true mph; also returns the excluded fraction.

    Near-zero speeds make percentage errors explode, so they are excluded and the share reported.
    """
    y, p = _clean(y, p)
    if not y.size:
        return float("nan"), float("nan")
    keep = y >= min_true
    excluded = float(1 - keep.mean())
    if not keep.any():
        return float("nan"), excluded
    return float(100 * np.mean(np.abs(y[keep] - p[keep]) / y[keep])), excluded


def smape(y, p) -> float:
    y, p = _clean(y, p)
    if not y.size:
        return float("nan")
    denom = np.abs(y) + np.abs(p)
    with np.errstate(invalid="ignore", divide="ignore"):
        v = np.where(denom == 0, 0.0, 2 * np.abs(y - p) / denom)
    return float(100 * v.mean())


def r2(y, p) -> float:
    y, p = _clean(y, p)
    if y.size < 2:
        return float("nan")
    ss_tot = np.sum((y - y.mean()) ** 2)
    return float(1 - np.sum((y - p) ** 2) / ss_tot) if ss_tot > 0 else float("nan")


def evaluate(y, p) -> dict:
    mape, excl = masked_mape(y, p)
    return {"mae": mae(y, p), "rmse": rmse(y, p), "mape": mape, "mape_excluded_frac": excl,
            "smape": smape(y, p), "r2": r2(y, p), "n": int(_clean(y, p)[0].size)}
