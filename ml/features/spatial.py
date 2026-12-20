"""Road-network neighbours (driving distance from the DCRNN sensor graph)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def nearest_by_road(distances: pd.DataFrame, sensor_ids, k: int) -> pd.DataFrame:
    """k nearest sensors by road distance in either direction (self excluded).

    Columns: from, to, distance_m. Distance is the shorter of the two directed costs.
    """
    ids = set(sensor_ids)
    d = distances[(distances["from"] != distances["to"]) & distances["from"].isin(ids) & distances["to"].isin(ids)]
    both = pd.concat([d, d.rename(columns={"from": "to", "to": "from"})], ignore_index=True)
    both = both.groupby(["from", "to"], as_index=False)["cost"].min()
    both = both.sort_values(["from", "cost", "to"]).groupby("from").head(k)
    return both.rename(columns={"cost": "distance_m"}).reset_index(drop=True)


def nearest_neighbours(distances: pd.DataFrame, sensor_ids: list[str], k: int = 3) -> dict[str, list[str]]:
    pairs = nearest_by_road(distances, sensor_ids, k)
    out = {s: [] for s in sensor_ids}
    for a, b in zip(pairs["from"], pairs["to"], strict=False):
        out[a].append(b)
    return out


def neighbour_mean(wide: pd.DataFrame, neighbours: dict[str, list[str]]) -> pd.DataFrame:
    """NaN-aware mean over each sensor's neighbours, for a wide (time x sensor) frame."""
    cols = list(wide.columns)
    pos = {c: i for i, c in enumerate(cols)}
    w = np.zeros((len(cols), len(cols)), dtype="float32")
    for s, nb in neighbours.items():
        if s in pos:
            for n in nb:
                if n in pos:
                    w[pos[s], pos[n]] = 1.0
    v = wide.to_numpy(dtype="float32")
    valid = ~np.isnan(v)
    num = np.nan_to_num(v) @ w.T
    den = valid.astype("float32") @ w.T
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(den > 0, num / den, np.nan)
    return pd.DataFrame(out.astype("float32"), index=wide.index, columns=cols)
