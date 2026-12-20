import json

import numpy as np
import pandas as pd
import tables

from ml import config
from ml.config import DatasetSpec
from ml.preprocessing import pipeline


def test_process_dataset_writes_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    spec = DatasetSpec(name="toy", h5_file="t.h5", h5_group="df", gdrive_id="", sha256="",
                       locations_file="l.csv", locations_has_header=True, distances_file="d.csv")
    monkeypatch.setitem(config.DATASETS, "toy", spec)
    raw = tmp_path / "raw" / "toy"
    raw.mkdir(parents=True)
    ids = np.array([b"1", b"2"])
    ts = pd.DatetimeIndex(["2012-03-01 00:00", "2012-03-01 00:05", "2012-03-01 00:15"]).as_unit("ns").asi8
    with tables.open_file(raw / "t.h5", "w") as h:
        g = h.create_group("/", "df")
        for n, a in [("axis0", ids), ("axis1", ts), ("block0_items", ids),
                     ("block0_values", np.array([[60.0, 0.0], [61.0, 55.0], [0.0, 0.0]]))]:
            h.create_array(g, n, a)
    (raw / "l.csv").write_text("index,sensor_id,latitude,longitude\n0,1,34.0,-118.0\n1,2,34.1,-118.1\n")
    out = pipeline.process_dataset("toy")
    speeds = pd.read_parquet(out / "speed.parquet")
    assert speeds.shape == (4, 2)  # 00:10 inserted
    assert speeds.isna().sum().sum() == 3 + 2  # three zeros + inserted row
    q = json.loads((out / "quality.json").read_text())
    assert q["inserted_timestamps"] == 1
    sensors = pd.read_parquet(out / "sensors.parquet")
    assert sensors.sensor_id.tolist() == ["1", "2"]
