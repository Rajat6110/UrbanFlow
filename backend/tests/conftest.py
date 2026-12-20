"""Builds a complete artifact set from SYNTHETIC data by running the real pipeline steps.

Synthetic data exists only inside tests; the API never ships with it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tests.conftest import make_synthetic_distances, make_synthetic_sensors, make_synthetic_speeds  # noqa: E402

FAST_XGB = {"n_estimators": 60, "max_depth": 4, "early_stopping_rounds": 10}


@pytest.fixture(scope="session")
def artifact_root(tmp_path_factory):
    from ml import config

    root = tmp_path_factory.mktemp("uf")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "PROCESSED_DIR", root / "processed")
    mp.setattr(config, "ARTIFACTS_DIR", root / "artifacts")
    d = root / "processed" / "toy"
    d.mkdir(parents=True)
    speeds = make_synthetic_speeds(days=21)
    # an outage block near the end and a missing final-hour sensor reading for edge-case tests
    speeds.loc["2012-03-20 10:00":"2012-03-20 12:00", :] = float("nan")
    speeds.to_parquet(d / "speed.parquet")
    make_synthetic_sensors().to_parquet(d / "sensors.parquet", index=False)
    make_synthetic_distances().to_parquet(d / "distances.parquet", index=False)

    from ml.analytics import congestion, spatial
    from ml.anomaly_detection import detect
    from ml.eda.report import write_eda
    from ml.explainability import shap_explain
    from ml.training import train

    write_eda("toy", fig_dir=root / "figures")
    train.run("toy", models=["persistence", "moving_average", "historical_average", "linear", "xgboost"],
              xgb_params=FAST_XGB, walk_forward=False)
    congestion.run("toy")
    detect.run("toy")
    spatial.run("toy")
    shap_explain.run("toy", n_rows=200)
    yield root
    mp.undo()


@pytest.fixture(scope="session")
def settings(artifact_root):
    from backend.app.core.config import Settings

    return Settings(dataset="toy", data_dir=artifact_root, artifacts_dir=artifact_root / "artifacts")


@pytest.fixture(scope="session")
def store(settings):
    from backend.app.services.store import ArtifactStore

    return ArtifactStore.load(settings)


@pytest.fixture(scope="session")
def client(settings):
    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    with TestClient(create_app(settings)) as c:
        yield c
