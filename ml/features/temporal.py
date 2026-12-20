"""Calendar features derived from timestamps only."""
from __future__ import annotations

import numpy as np
import pandas as pd

#: weekday peak hours (inclusive hour-of-day ranges): 07:00-09:59 and 16:00-18:59
PEAK_HOURS = (range(7, 10), range(16, 19))


def peak_mask(index: pd.DatetimeIndex) -> np.ndarray:
    hour = index.hour
    in_peak = np.zeros(len(index), dtype=bool)
    for r in PEAK_HOURS:
        in_peak |= (hour >= r.start) & (hour < r.stop)
    return in_peak & (index.day_of_week < 5)
