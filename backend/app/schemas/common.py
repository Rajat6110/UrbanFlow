from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def clean(obj: Any) -> Any:
    """Recursively convert numpy/pandas scalars to Python and NaN/inf to None (valid JSON)."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(obj).isoformat()
    if obj is pd.NaT:
        return None
    return obj


def records(df: pd.DataFrame) -> list[dict]:
    return clean(df.to_dict(orient="records"))


LOCAL_TZ = "America/Los_Angeles"


def local_naive(dt) -> pd.Timestamp | None:
    """Request datetime -> naive local (Los Angeles) Timestamp, the convention of the dataset.

    Naive inputs are taken as local time; timezone-aware inputs (e.g. '...Z') are converted.
    """
    if dt is None:
        return None
    ts = pd.Timestamp(dt)
    if ts.tzinfo is not None:
        ts = ts.tz_convert(LOCAL_TZ).tz_localize(None)
    return ts
