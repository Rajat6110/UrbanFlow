"""Dataset acquisition and reading of the original DCRNN files.

The DCRNN ``*.h5`` files were written by pandas 0.15 in the HDF "fixed" format. Current
pandas cannot read them (byte-string attributes), so we read the PyTables nodes directly:
``axis0`` = sensor ids, ``axis1`` = int64 nanosecond timestamps, ``block0_values`` = speeds.
"""
from __future__ import annotations

import hashlib
import logging
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import tables

from ml import config
from ml.config import DATASETS, DCRNN_GRAPH_URL, DatasetSpec

log = logging.getLogger(__name__)


class ChecksumError(RuntimeError):
    pass


def _decode_ids(ids: np.ndarray) -> list[str]:
    return [i.decode() if isinstance(i, bytes) else str(i) for i in ids.tolist()]


def read_legacy_hdf(path: Path, group: str) -> pd.DataFrame:
    """Read a pandas-0.15 fixed-format frame. Raw values (including 0 = missing) are kept."""
    with tables.open_file(str(path), "r") as h:
        node = h.get_node("/" + group)
        ids = node.axis0.read()
        ts = node.axis1.read()
        values = node.block0_values.read()
        items = node.block0_items.read()
    if not np.array_equal(ids, items):
        raise ValueError("block0_items does not match axis0; unexpected multi-block layout")
    index = pd.DatetimeIndex(pd.to_datetime(ts, unit="ns"), name="timestamp")
    df = pd.DataFrame(values.astype("float32"), index=index, columns=_decode_ids(ids))
    df.columns.name = "sensor_id"
    return df


def verify_checksum(path: Path, sha256: str) -> None:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    if h.hexdigest() != sha256:
        raise ChecksumError(f"{path}: sha256 {h.hexdigest()} != expected {sha256}")


def load_sensor_locations(spec: DatasetSpec) -> pd.DataFrame:
    path = config.raw_dir(spec.name) / spec.locations_file
    if spec.locations_has_header:
        df = pd.read_csv(path, dtype={"sensor_id": str})
    else:
        df = pd.read_csv(path, header=None, names=["sensor_id", "latitude", "longitude"],
                         dtype={"sensor_id": str})
    return df[["sensor_id", "latitude", "longitude"]].reset_index(drop=True)


def load_distances(spec: DatasetSpec) -> pd.DataFrame:
    """Road-network driving distances between sensors (metres), directed."""
    path = config.raw_dir(spec.name) / spec.distances_file
    with open(path) as f:
        has_header = f.readline().strip().lower().startswith("from")
    df = pd.read_csv(path, header=0 if has_header else None, names=["from", "to", "cost"],
                     dtype={"from": str, "to": str})
    df["cost"] = df["cost"].astype(float)
    return df[["from", "to", "cost"]]


def load_speeds(spec: DatasetSpec) -> pd.DataFrame:
    return read_legacy_hdf(config.raw_dir(spec.name) / spec.h5_file, spec.h5_group)


def download_dataset(name: str, force: bool = False) -> Path:
    spec = DATASETS[name]
    out = config.raw_dir(name)
    out.mkdir(parents=True, exist_ok=True)
    h5 = out / spec.h5_file
    if force or not h5.exists():
        import gdown

        log.info("Downloading %s from Google Drive (DCRNN release)", spec.h5_file)
        gdown.download(id=spec.gdrive_id, output=str(h5), quiet=False)
    verify_checksum(h5, spec.sha256)
    for fname in (spec.locations_file, spec.distances_file):
        target = out / fname
        if force or not target.exists():
            log.info("Downloading %s", fname)
            urllib.request.urlretrieve(DCRNN_GRAPH_URL + fname, target)
    return out
