import json

import numpy as np
import pandas as pd
import pytest

from ml import config
from ml.training import train
from ml.training.ml_models import LinearForecaster, XGBoostForecaster

from .conftest import make_synthetic_distances, make_synthetic_sensors, make_synthetic_speeds

FAST_XGB = {"n_estimators": 60, "max_depth": 4, "early_stopping_rounds": 10}


def write_processed(root, name="toy", days=21):
    d = root / "processed" / name
    d.mkdir(parents=True)
    make_synthetic_speeds(days=days).to_parquet(d / "speed.parquet")
    make_synthetic_sensors().to_parquet(d / "sensors.parquet", index=False)
    make_synthetic_distances().to_parquet(d / "distances.parquet", index=False)


@pytest.fixture
def toy_env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(config, "ARTIFACTS_DIR", tmp_path / "artifacts")
    write_processed(tmp_path)
    return tmp_path


def test_run_writes_all_artifacts(toy_env):
    res = train.run("toy", models=["persistence", "historical_average", "linear", "xgboost"], horizons=[15],
                    xgb_params=FAST_XGB, walk_forward=True)
    out = toy_env / "artifacts" / "toy"
    for f in ["models/xgboost_h15.joblib", "models/xgboost_h15.json", "models/linear_h15.joblib",
              "feature_config.json", "metrics.json", "per_sensor_metrics.parquet",
              "test_predictions.parquet", "val_predictions.parquet", "training_metadata.json",
              "historical_average.parquet"]:
        assert (out / f).exists(), f
    metrics = json.loads((out / "metrics.json").read_text())
    for model in ["persistence", "historical_average", "linear", "xgboost"]:
        test = metrics["horizons"]["15"][model]["test"]
        assert np.isfinite(test["mae"]) and test["n"] > 0
    wf = metrics["walk_forward"]
    assert wf["horizon"] == 15 and len(wf["folds"]) == 3
    assert set(wf["summary"]) == {"xgboost", "linear", "persistence"}
    preds = pd.read_parquet(out / "test_predictions.parquet")
    assert {"timestamp", "sensor_id", "horizon", "y_true", "xgboost", "persistence"} <= set(preds.columns)
    assert res["horizons"]["15"]["xgboost"]["test"]["mae"] == metrics["horizons"]["15"]["xgboost"]["test"]["mae"]


def _xy(n=2000, seed=0):
    rng = np.random.default_rng(seed)
    from ml.features.build import FEATURE_COLUMNS
    X = pd.DataFrame(rng.normal(50, 5, (n, len(FEATURE_COLUMNS))).astype("float32"), columns=FEATURE_COLUMNS)
    y = pd.Series(0.8 * X["lag_0"] + 0.2 * X["hist_avg"] + rng.normal(0, 1, n))
    meta = pd.DataFrame({"timestamp": pd.date_range("2012-03-01", periods=n, freq="5min"), "sensor_id": "a"})
    return X, y, meta


def test_xgboost_predictions_depend_on_input():
    X, y, meta = _xy()
    m = XGBoostForecaster(**FAST_XGB).fit(X, y, meta, X_val=X, y_val=y)
    p1 = m.predict(X, meta)
    X2 = X.copy()
    X2["lag_0"] = X2["lag_0"].sample(frac=1, random_state=1).to_numpy()
    assert np.abs(p1 - m.predict(X2, meta)).mean() > 0.5
    assert np.std(p1) > 1.0  # not a constant


def test_training_is_deterministic():
    X, y, meta = _xy()
    a = XGBoostForecaster(**FAST_XGB).fit(X, y, meta, X_val=X, y_val=y).predict(X, meta)
    b = XGBoostForecaster(**FAST_XGB).fit(X, y, meta, X_val=X, y_val=y).predict(X, meta)
    np.testing.assert_array_equal(a, b)


def test_linear_handles_nan_features():
    X, y, meta = _xy()
    X.iloc[::7, 3] = np.nan
    p = LinearForecaster().fit(X, y, meta).predict(X, meta)
    assert np.isfinite(p).all()
