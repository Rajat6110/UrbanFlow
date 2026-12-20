"""Common interface for all forecasters (baselines, ML models)."""
from __future__ import annotations

from typing import Protocol, Self, runtime_checkable

import numpy as np
import pandas as pd


@runtime_checkable
class Forecaster(Protocol):
    name: str

    def fit(self, X: pd.DataFrame, y: pd.Series, meta: pd.DataFrame, **kwargs) -> Self: ...

    def predict(self, X: pd.DataFrame, meta: pd.DataFrame) -> np.ndarray: ...
