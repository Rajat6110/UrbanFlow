import numpy as np
import pandas as pd
import pytest

from ml.explainability import shap_explain as se
from ml.features.build import FEATURE_COLUMNS
from ml.training.ml_models import XGBoostForecaster


@pytest.fixture(scope="module")
def model_and_x():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(50, 5, (1500, len(FEATURE_COLUMNS))).astype("float32"), columns=FEATURE_COLUMNS)
    y = 0.7 * X["lag_0"] + 0.3 * X["nbr_mean_lag_0"] + rng.normal(0, 1, len(X))
    meta = pd.DataFrame({"sensor_id": ["a"] * len(X)})
    m = XGBoostForecaster(n_estimators=80, max_depth=4).fit(X, y, meta)
    return m, X


def test_shap_additivity(model_and_x):
    m, X = model_and_x
    e = se.explain_row(m, X.iloc[[5]])
    total = e["base_value"] + sum(c["shap"] for c in e["contributions"])
    assert total == pytest.approx(e["prediction"], abs=1e-2)
    assert e["prediction"] == pytest.approx(float(m.predict(X.iloc[[5]], None)[0]), abs=1e-4)
    shaps = [abs(c["shap"]) for c in e["contributions"]]
    assert shaps == sorted(shaps, reverse=True)


def test_every_feature_has_group_and_label():
    for f in FEATURE_COLUMNS:
        assert f in se.FEATURE_GROUPS and f in se.FEATURE_LABELS


def test_global_importance_ranks_driver_first(model_and_x):
    m, X = model_and_x
    g = se.global_importance(m, X.iloc[:400])
    assert g["features"][0]["feature"] == "lag_0"
    groups = {r["group"]: r["mean_abs_shap"] for r in g["groups"]}
    assert groups["Recent speed"] > groups["Time & calendar"]
    assert len(g["dependence"]) == 6 and len(g["dependence"][0]["points"]) <= 1000
