"""Backward-looking traffic history features on a (past-only imputed) wide speed frame."""
from __future__ import annotations

import pandas as pd

LAGS = (1, 3, 6, 12)  # 5, 15, 30, 60 minutes
DAY_STEPS = 288


def history_features(speeds_imputed: pd.DataFrame) -> dict[str, pd.DataFrame]:
    s = speeds_imputed
    f: dict[str, pd.DataFrame] = {"lag_0": s}
    for k in LAGS:
        f[f"lag_{k}"] = s.shift(k)
    f["lag_1d"] = s.shift(DAY_STEPS)  # same time yesterday
    for w in (3, 6, 12):
        f[f"roll_mean_{w}"] = s.rolling(w, min_periods=1).mean()
    for w in (6, 12):
        f[f"roll_std_{w}"] = s.rolling(w, min_periods=2).std()
    f["diff_1"] = s - s.shift(1)
    f["diff_3"] = s - s.shift(3)
    # relative change; clipped because near-zero speeds (0.3 mph readings) explode the ratio
    f["pct_change_3"] = ((s - s.shift(3)) / s.shift(3)).clip(-1.0, 2.0)
    return f
