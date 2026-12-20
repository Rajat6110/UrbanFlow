"""Raw -> processed: python -m ml.preprocessing.pipeline --dataset metr-la"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from ml import config
from ml.preprocessing import clean, ingest

log = logging.getLogger(__name__)


def load_processed(name: str):
    """(speeds wide frame, sensors, distances) for a processed dataset."""
    import pandas as pd

    d = config.processed_dir(name)
    return (pd.read_parquet(d / "speed.parquet"), pd.read_parquet(d / "sensors.parquet"),
            pd.read_parquet(d / "distances.parquet"))


def process_dataset(name: str) -> Path:
    spec = config.DATASETS[name]
    raw = ingest.load_speeds(spec)
    speeds = clean.regularize(clean.zeros_to_nan(raw)).astype("float32")
    locations = ingest.load_sensor_locations(spec).set_index("sensor_id")
    missing = [s for s in speeds.columns if s not in locations.index]
    if missing:
        raise ValueError(f"{len(missing)} sensors without coordinates: {missing[:5]}")
    sensors = locations.loc[list(speeds.columns)].reset_index()

    out = config.processed_dir(name)
    out.mkdir(parents=True, exist_ok=True)
    speeds.to_parquet(out / "speed.parquet")
    sensors.to_parquet(out / "sensors.parquet", index=False)
    dist_path = config.raw_dir(name) / spec.distances_file
    if dist_path.exists():
        d = ingest.load_distances(spec)
        keep = set(speeds.columns)
        d = d[d["from"].isin(keep) & d["to"].isin(keep)]
        d.to_parquet(out / "distances.parquet", index=False)
    report = clean.quality_report(raw, speeds)
    (out / "quality.json").write_text(json.dumps(report, indent=2))
    log.info("%s: %d x %d, %.2f%% missing", name, *speeds.shape, report["missing_pct_overall"])
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="metr-la", choices=sorted(config.DATASETS))
    print(process_dataset(ap.parse_args().dataset))
