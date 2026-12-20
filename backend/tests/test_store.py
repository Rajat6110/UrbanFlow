import numpy as np
import pandas as pd
import pytest

from backend.app.services import forecast as fc
from backend.app.services.store import ArtifactsMissingError, ArtifactStore


def test_store_has_models_and_data(store):
    assert ("xgboost", 30) in store.models and ("persistence", 60) in store.models
    assert store.speeds.shape[1] == 6
    assert store.latest_timestamp <= store.speeds.index[-1]


def test_missing_artifacts_raise(settings, tmp_path):
    bad = settings.model_copy(update={"artifacts_dir": tmp_path / "nothing"})
    with pytest.raises(ArtifactsMissingError) as e:
        ArtifactStore.load(bad)
    assert "metrics.json" in str(e.value)


def test_forecast_matches_offline_prediction(store):
    preds = pd.read_parquet(store.artifacts / "test_predictions.parquet")
    row = preds[(preds.horizon == 30)].iloc[100]
    res = fc.forecast(store, row.sensor_id, 30, pd.Timestamp(row.timestamp), ["xgboost", "persistence"])
    assert res["predictions"]["xgboost"] == pytest.approx(float(row.xgboost), abs=1e-3)
    assert res["predictions"]["persistence"] == pytest.approx(float(row.persistence), abs=1e-4)
    assert res["actual"] == pytest.approx(float(row.y_true), abs=1e-4)


def test_forecast_has_congestion_probabilities_and_explanation(store):
    res = fc.forecast(store, "s1", 15, None, None)
    probs = res["congestion"]["probabilities"]
    assert set(probs) == {"Free flow", "Moderate", "Heavy", "Severe"}
    assert sum(probs.values()) == pytest.approx(1.0)
    assert res["explanation"]["contributions"]


def test_insufficient_data_raises(store):
    t = pd.Timestamp("2012-03-20 11:30")  # inside the synthetic outage
    with pytest.raises(fc.InsufficientDataError):
        fc.forecast(store, "s1", 15, t, ["xgboost"])


def test_unknown_sensor_raises(store):
    with pytest.raises(KeyError):
        fc.forecast(store, "nope", 15, None, None)


def test_dataset_end_has_null_actual(store):
    t = store.speeds.index[-1]
    if np.isnan(store.speeds.loc[t, "s1"]):
        pytest.skip("last reading missing")
    res = fc.forecast(store, "s1", 60, t, ["persistence"])
    assert res["actual"] is None


def test_forecast_reports_which_split_the_origin_is_in(store):
    sp = store.split
    early = fc.forecast(store, "s1", 15, store.speeds.index[400], ["persistence"])
    assert early["origin_split"] == "train"
    late = fc.forecast(store, "s1", 15, sp["test_start"] + pd.Timedelta(hours=2), ["persistence"])
    assert late["origin_split"] == "test"
