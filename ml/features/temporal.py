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


def holiday_mask(index: pd.DatetimeIndex) -> np.ndarray:
    from pandas.tseries.holiday import USFederalHolidayCalendar

    hol = USFederalHolidayCalendar().holidays(index.min().normalize(), index.max().normalize())
    return index.normalize().isin(hol)


def calendar_features(index: pd.DatetimeIndex) -> pd.DataFrame:
    """Calendar features at each timestamp. Uses nothing but the timestamp itself."""
    index = pd.DatetimeIndex(index)
    minute_of_day = index.hour * 60 + index.minute
    angle = 2 * np.pi * minute_of_day / 1440
    dow = index.day_of_week
    return pd.DataFrame(
        {
            "hour": index.hour,
            "minute_of_day": minute_of_day,
            "dow": dow,
            "is_weekend": (dow >= 5).astype(int),
            "month": index.month,
            "is_peak": peak_mask(index).astype(int),
            "is_holiday": holiday_mask(index).astype(int),
            "tod_sin": np.sin(angle),
            "tod_cos": np.cos(angle),
        },
        index=index,
    )
