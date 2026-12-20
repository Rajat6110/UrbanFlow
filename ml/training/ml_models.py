"""Machine-learning forecasters: one *global* model per horizon across all sensors.

Global models share what is common (daily cycle, response to neighbour slowdowns) and use
sensor identity / location / historical-average features for what is sensor-specific.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from ml.config import SEED
from ml.features.build import FEATURE_COLUMNS

# Features that are identifiers, not quantities: a linear model cannot use a sensor code as a number.
LINEAR_EXCLUDE = ["sensor_code"]


class LinearForecaster:
    name = "linear"

    def __init__(self):
        self.columns_ = [c for c in FEATURE_COLUMNS if c not in LINEAR_EXCLUDE]
        self.model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())

    def fit(self, X, y, meta, **kwargs):
        self.model.fit(X[self.columns_], np.asarray(y))
        return self

    def predict(self, X: pd.DataFrame, meta: pd.DataFrame) -> np.ndarray:
        return self.model.predict(X[self.columns_]).astype("float32")


class RandomForestForecaster:
    name = "random_forest"

    def __init__(self, n_estimators=100, max_depth=18, min_samples_leaf=20, max_samples=0.3, n_jobs=-1):
        self.model = RandomForestRegressor(
            n_estimators=n_estimators, max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            max_samples=max_samples, n_jobs=n_jobs, random_state=SEED,
        )
        self.imputer = SimpleImputer(strategy="median")

    def fit(self, X, y, meta, **kwargs):
        self.model.fit(self.imputer.fit_transform(X[FEATURE_COLUMNS]), np.asarray(y))
        return self

    def predict(self, X, meta) -> np.ndarray:
        return self.model.predict(self.imputer.transform(X[FEATURE_COLUMNS])).astype("float32")


class XGBoostForecaster:
    """Gradient-boosted trees; missing values handled natively; early stopping on validation."""

    name = "xgboost"
    DEFAULTS = dict(n_estimators=2000, learning_rate=0.05, max_depth=8, subsample=0.8, colsample_bytree=0.8,
                    min_child_weight=10, tree_method="hist", early_stopping_rounds=50)

    def __init__(self, **params):
        p = {**self.DEFAULTS, **params}
        self.model = XGBRegressor(**p, random_state=SEED, n_jobs=4, objective="reg:squarederror")

    def fit(self, X, y, meta, X_val=None, y_val=None, **kwargs):
        eval_set = [(X_val[FEATURE_COLUMNS], np.asarray(y_val))] if X_val is not None else None
        if eval_set is None:
            self.model.set_params(early_stopping_rounds=None)
        self.model.fit(X[FEATURE_COLUMNS], np.asarray(y), eval_set=eval_set, verbose=False)
        return self

    @property
    def best_iteration(self) -> int | None:
        return getattr(self.model, "best_iteration", None)

    def predict(self, X, meta) -> np.ndarray:
        return self.model.predict(X[FEATURE_COLUMNS]).astype("float32")
