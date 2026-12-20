import hashlib

import numpy as np
import pandas as pd
import pytest
import tables

from ml import config
from ml.config import DATASETS, DatasetSpec
from ml.preprocessing import ingest


def _write_legacy(path, group, ids, ts_ns, values):
    with tables.open_file(path, "w") as h:
        g = h.create_group("/", group)
        h.create_array(g, "axis0", ids)
        h.create_array(g, "axis1", ts_ns)
        h.create_array(g, "block0_items", ids)
        h.create_array(g, "block0_values", values)


def test_read_legacy_hdf_bytes_ids(tmp_path):
    p = tmp_path / "x.h5"
    ids = np.array([b"773869", b"767541"], dtype="|S6")
    ts = pd.date_range("2012-03-01", periods=3, freq="5min").as_unit("ns").asi8
    vals = np.array([[60.0, 0.0], [61.0, 55.5], [0.0, 50.0]])
    _write_legacy(p, "df", ids, ts, vals)
    df = ingest.read_legacy_hdf(p, "df")
    assert pd.api.types.is_datetime64_any_dtype(df.index)
    assert df.index.name == "timestamp"
    assert list(df.columns) == ["773869", "767541"]
    assert df.iloc[0, 1] == 0.0  # zeros preserved at ingestion
    assert df.iloc[1, 1] == pytest.approx(55.5)
    assert df.index[1] == pd.Timestamp("2012-03-01 00:05")


def test_read_legacy_hdf_int_ids(tmp_path):
    p = tmp_path / "y.h5"
    ids = np.array([400001, 400017], dtype="int64")
    ts = pd.date_range("2017-01-01", periods=2, freq="5min").as_unit("ns").asi8
    _write_legacy(p, "speed", ids, ts, np.ones((2, 2)))
    df = ingest.read_legacy_hdf(p, "speed")
    assert list(df.columns) == ["400001", "400017"]


def test_verify_checksum_mismatch_raises(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"hello")
    ingest.verify_checksum(p, hashlib.sha256(b"hello").hexdigest())
    with pytest.raises(ingest.ChecksumError):
        ingest.verify_checksum(p, "0" * 64)


def test_locations_with_and_without_header(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    (raw / "a").mkdir(parents=True)
    (raw / "b").mkdir(parents=True)
    (raw / "a" / "loc.csv").write_text("index,sensor_id,latitude,longitude\n0,773869,34.1,-118.3\n")
    (raw / "b" / "loc.csv").write_text("400001,37.36,-121.90\n")
    monkeypatch.setattr(config, "RAW_DIR", raw)
    base = dict(h5_file="x.h5", h5_group="df", gdrive_id="", sha256="", distances_file="d.csv")
    a = ingest.load_sensor_locations(DatasetSpec(name="a", locations_file="loc.csv", locations_has_header=True, **base))
    b = ingest.load_sensor_locations(DatasetSpec(name="b", locations_file="loc.csv", locations_has_header=False, **base))
    for df in (a, b):
        assert list(df.columns) == ["sensor_id", "latitude", "longitude"]
        assert isinstance(df.sensor_id.iloc[0], str)
    assert a.sensor_id.iloc[0] == "773869" and b.latitude.iloc[0] == pytest.approx(37.36)


def test_registry_has_both_datasets():
    assert set(DATASETS) == {"metr-la", "pems-bay"}
    assert DATASETS["metr-la"].h5_group == "df" and DATASETS["pems-bay"].h5_group == "speed"


def test_distances_with_and_without_header(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    (raw / "a").mkdir(parents=True)
    (raw / "b").mkdir(parents=True)
    (raw / "a" / "d.csv").write_text("from,to,cost\n1201054,1201066,2610.9\n")
    (raw / "b" / "d.csv").write_text("400001,400017,812.5\n")
    monkeypatch.setattr(config, "RAW_DIR", raw)
    base = dict(h5_file="x.h5", h5_group="df", gdrive_id="", sha256="", locations_file="l.csv",
                locations_has_header=True, distances_file="d.csv")
    a = ingest.load_distances(DatasetSpec(name="a", **base))
    b = ingest.load_distances(DatasetSpec(name="b", **base))
    assert a.iloc[0].tolist() == ["1201054", "1201066", 2610.9]
    assert b.iloc[0].tolist() == ["400001", "400017", 812.5]
