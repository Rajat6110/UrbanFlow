"""Project paths, dataset registry and global constants."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("URBANFLOW_DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
ARTIFACTS_DIR = Path(os.environ.get("URBANFLOW_ARTIFACTS_DIR", ROOT / "artifacts"))
DOCS_DIR = ROOT / "docs"

FREQ = "5min"
STEP_MINUTES = 5
#: forecast horizon in minutes -> number of 5-minute steps ahead
HORIZONS: dict[int, int] = {15: 3, 30: 6, 60: 12}
TRAIN_FRAC, VAL_FRAC = 0.7, 0.1
EMBARGO_STEPS = max(HORIZONS.values())
IMPUTE_LIMIT_STEPS = 6
SEED = 42

DCRNN_GRAPH_URL = "https://raw.githubusercontent.com/liyaguang/DCRNN/master/data/sensor_graph/"


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    h5_file: str
    h5_group: str
    gdrive_id: str
    sha256: str
    locations_file: str
    locations_has_header: bool
    distances_file: str
    description: str = ""


DATASETS: dict[str, DatasetSpec] = {
    "metr-la": DatasetSpec(
        name="metr-la",
        h5_file="metr-la.h5",
        h5_group="df",
        gdrive_id="1pAGRfzMx6K9WWsfDcD1NMbIif0T0saFC",
        sha256="64784b76d6fb8ec9bff4b6decafb354da2bb37840468fdccee5044e511277c05",
        locations_file="graph_sensor_locations.csv",
        locations_has_header=True,
        distances_file="distances_la_2012.csv",
        description="207 loop detectors on Los Angeles County highways, Mar-Jun 2012",
    ),
    "pems-bay": DatasetSpec(
        name="pems-bay",
        h5_file="pems-bay.h5",
        h5_group="speed",
        gdrive_id="1wD-mHlqAb2mtHOe_68fZvDh1LpDegMMq",
        sha256="65d69fb0a2323dba9867179eb7af47c8b814186bc459ff0a4937d21614153c8f",
        locations_file="graph_sensor_locations_bay.csv",
        locations_has_header=False,
        distances_file="distances_bay_2017.csv",
        description="325 Caltrans PeMS sensors in the San Francisco Bay Area, Jan-May 2017",
    ),
}


def raw_dir(name: str) -> Path:
    return RAW_DIR / name


def processed_dir(name: str) -> Path:
    return PROCESSED_DIR / name


def artifacts_dir(name: str) -> Path:
    return ARTIFACTS_DIR / name
