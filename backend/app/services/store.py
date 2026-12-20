"""Loads processed data, trained models and precomputed analytics ONCE at startup."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from backend.app.core.config import Settings
from ml.analytics.congestion import LEVELS, classify

log = logging.getLogger(__name__)

REQUIRED = ["metrics.json", "feature_config.json", "historical_average.parquet", "free_flow.parquet",
            "residual_pools.npz", "congestion.json", "anomalies.parquet", "anomaly_summary.json",
            "spatial.json", "sensors.geojson", "test_predictions.parquet", "per_sensor_metrics.parquet",
            "congestion_timeline.parquet", "training_metadata.json", "analytics/eda_stats.json"]
ANALYTICS = ["hourly_profile", "day_hour", "weekday_weekend", "sensor_summary", "daily_series",
             "neighbour_correlation", "missingness_hourly", "eda_stats"]


def corridor_order(sensor_ids: list[str], distances: pd.DataFrame | None) -> list[str]:
    """Order sensors so that sensors close along the road network are adjacent.

    Average-linkage hierarchical clustering of symmetric driving distances; leaf order approximates
    corridors (there is no route geometry in the data). Falls back to the given order.
    """
    if distances is None or len(sensor_ids) < 3:
        return list(sensor_ids)
    from scipy.cluster.hierarchy import leaves_list, linkage
    from scipy.spatial.distance import squareform

    pos = {s: i for i, s in enumerate(sensor_ids)}
    n = len(sensor_ids)
    d = distances[distances["from"].isin(pos) & distances["to"].isin(pos)]
    m = np.full((n, n), np.inf)
    m[d["from"].map(pos).to_numpy(), d["to"].map(pos).to_numpy()] = d["cost"].to_numpy()
    m = np.minimum(m, m.T)
    finite = m[np.isfinite(m)]
    m[~np.isfinite(m)] = (finite.max() if finite.size else 1.0) * 2
    np.fill_diagonal(m, 0.0)
    return [sensor_ids[i] for i in leaves_list(linkage(squareform(m, checks=False), method="average"))]


class ArtifactsMissingError(RuntimeError):
    def __init__(self, missing: list[str]):
        self.missing = missing
        super().__init__(f"missing artifacts: {', '.join(missing)} - run scripts/run_pipeline.py")


@dataclass
class ArtifactStore:
    dataset: str
    artifacts: Path
    speeds: pd.DataFrame
    sensors: pd.DataFrame
    neighbours: dict[str, list[str]]
    feature_config: dict
    hist_table: pd.DataFrame
    free_flow: pd.Series
    residual_pools: dict[int, dict[int, np.ndarray]]
    models: dict[tuple[str, int], object]
    json: dict[str, object] = field(default_factory=dict)
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    latest_timestamp: pd.Timestamp | None = None
    corridor_order: list[str] = field(default_factory=list)
    split: dict[str, pd.Timestamp] = field(default_factory=dict)

    @classmethod
    def load(cls, settings: Settings) -> ArtifactStore:
        art = Path(settings.artifacts_dir) / settings.dataset
        proc = Path(settings.data_dir) / "processed" / settings.dataset
        missing = [f for f in REQUIRED if not (art / f).exists()]
        missing += [f"processed/{f}" for f in ("speed.parquet", "sensors.parquet") if not (proc / f).exists()]
        if missing:
            raise ArtifactsMissingError(missing)
        fc = json.loads((art / "feature_config.json").read_text())
        speeds = pd.read_parquet(proc / "speed.parquet")
        sensors = pd.read_parquet(proc / "sensors.parquet")
        models = {}
        for name in settings.serve_models:
            for h in fc["trained_horizons"]:
                p = art / "models" / f"{name}_h{h}.joblib"
                if p.exists():
                    models[(name, int(h))] = joblib.load(p)
        npz = np.load(art / "residual_pools.npz")
        pools: dict[int, dict[int, np.ndarray]] = {}
        for key in npz.files:
            h, lv = key[1:].split("_l")
            pools.setdefault(int(h), {})[int(lv)] = npz[key]
        js = {n: json.loads((art / f).read_text()) for n, f in [
            ("metrics", "metrics.json"), ("congestion", "congestion.json"), ("anomaly_summary", "anomaly_summary.json"),
            ("spatial", "spatial.json"), ("geojson", "sensors.geojson"), ("training_metadata", "training_metadata.json")]}
        for n in ANALYTICS:
            p = art / "analytics" / f"{n}.json"
            if p.exists():
                js[f"analytics.{n}"] = json.loads(p.read_text())
        for h in fc["trained_horizons"]:
            p = art / f"explainability_h{h}.json"
            if p.exists():
                js[f"explainability.{h}"] = json.loads(p.read_text())
        frames = {
            "anomalies": pd.read_parquet(art / "anomalies.parquet"),
            "test_predictions": pd.read_parquet(art / "test_predictions.parquet"),
            "per_sensor_metrics": pd.read_parquet(art / "per_sensor_metrics.parquet"),
            "congestion_timeline": pd.read_parquet(art / "congestion_timeline.parquet"),
        }
        ff = pd.read_parquet(art / "free_flow.parquet").set_index("sensor_id")["free_flow"]
        coverage = speeds.notna().mean(axis=1)
        latest = coverage[coverage >= 0.5].index.max()
        store = cls(settings.dataset, art, speeds, sensors, fc["neighbours"], fc,
                    pd.read_parquet(art / "historical_average.parquet"), ff, pools, models, js, frames, latest)
        store.split = {k: pd.Timestamp(v) for k, v in js["metrics"].get("split", {}).items()}
        dist_path = proc / "distances.parquet"
        store.corridor_order = corridor_order(list(speeds.columns), pd.read_parquet(dist_path) if dist_path.exists() else None)
        log.info("artifact store loaded: %d models, latest recorded %s", len(models), latest)
        return store

    # --- helpers used by several endpoints -----------------------------------------------------------
    def levels_at(self, t: pd.Timestamp) -> pd.DataFrame:
        row = self.speeds.loc[t]
        ff = self.free_flow.reindex(row.index)
        lv = classify(row.to_numpy(), ff.to_numpy())
        return pd.DataFrame({"sensor_id": row.index, "speed": row.to_numpy(), "free_flow": ff.to_numpy(),
                             "level_code": lv, "level": [LEVELS[i] if i >= 0 else None for i in lv]})

    def split_of(self, t: pd.Timestamp) -> str | None:
        """Which chronological split a forecast origin belongs to (train/val/test/embargo)."""
        s = self.split
        if not s:
            return None
        if t <= s["train_end"]:
            return "train"
        if s["val_start"] <= t <= s["val_end"]:
            return "val"
        if t >= s["test_start"]:
            return "test"
        return "embargo"

    def has_sensor(self, sensor_id: str) -> bool:
        return sensor_id in self.speeds.columns
