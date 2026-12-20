"""Traffic anomaly detection with three detectors and a sensor-fault screen.

Unit of analysis: one sensor-hour. For each, compared with the sensor's own normal profile
(median and MAD per weekday/weekend 5-minute slot, fitted on the TRAINING period only):

1. Statistical rolling deviation: robust z-score (x - median) / max(1.4826*MAD, 2 mph);
   score = |hourly mean z|, flagged above the 99th percentile of training-hour scores.
2. Isolation Forest and 3. Local Outlier Factor on the hourly feature vector
   [mean speed, mean z, min z, max |5-min change|, own mean z - neighbours' mean z],
   fitted on training hours; flagged above the 99th percentile of training scores.
All three detectors are therefore calibrated to flag ~1% of training sensor-hours.

Categories (rules, not ground truth - METR-LA has no incident labels):
* sensor_fault - the hour contains a physically implausible pattern: a spike (|change| > 30 mph that
  reverses by > 25 mph on the next reading) or a stuck run (>= 24 identical readings below 69 mph);
* traffic - the deviation is shared by road neighbours (their mean z <= -2 for a slowdown, >= 2 for
  a speed-up): consistent with real traffic conditions;
* local - deviation at one sensor only, no fault signature: a localised incident or an undetected
  sensor problem; cannot be told apart from speed data alone.
Severity = number of detectors that agree (1 low, 2 medium, 3 high). Spikes are identified using the
next reading, so this is a retrospective (historical) monitor, not a real-time alarm.
Missing-data dropouts are data-quality statistics, reported per sensor, not anomaly events.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler

from ml import config
from ml.features.spatial import neighbour_mean
from ml.preprocessing.clean import STUCK_CAP, STUCK_MIN_RUN, outage_mask

log = logging.getLogger(__name__)

Z_SCALE_FLOOR = 2.0
SPIKE_JUMP, SPIKE_REVERSAL = 30.0, 25.0
MODEL_FEATURES = ["mean_speed", "z_mean", "z_min", "max_abs_change", "nbr_z_gap"]


@dataclass
class Profile:
    median: pd.DataFrame  # index: profile key (is_weekend*288 + slot), columns: sensors
    mad: pd.DataFrame


def _key(index: pd.DatetimeIndex) -> np.ndarray:
    return ((index.day_of_week >= 5).astype(int) * 288 + index.hour * 12 + index.minute // 5).to_numpy()


def reference_profile(speeds_train: pd.DataFrame) -> Profile:
    g = speeds_train.groupby(_key(speeds_train.index))
    med = g.median()
    mad = g.agg(lambda x: np.nanmedian(np.abs(x - np.nanmedian(x))))
    return Profile(med.reindex(range(576)), mad.reindex(range(576)))


def robust_zscores(speeds: pd.DataFrame, profile: Profile) -> pd.DataFrame:
    k = _key(speeds.index)
    med = profile.median.reindex(columns=speeds.columns).to_numpy()[k]
    scale = np.maximum(1.4826 * profile.mad.reindex(columns=speeds.columns).to_numpy()[k], Z_SCALE_FLOOR)
    return pd.DataFrame((speeds.to_numpy() - med) / scale, index=speeds.index, columns=speeds.columns)


def _stuck_mask(v: np.ndarray) -> np.ndarray:
    """Boolean mask of readings inside runs of >= STUCK_MIN_RUN identical values below the cap."""
    out = np.zeros_like(v, dtype=bool)
    for j in range(v.shape[1]):
        x = v[:, j]
        same = np.zeros(len(x), dtype=bool)
        same[1:] = (x[1:] == x[:-1]) & ~np.isnan(x[1:]) & (x[1:] < STUCK_CAP)
        padded = np.concatenate([[False], same, [False]]).astype(int)
        starts, ends = np.flatnonzero(np.diff(padded) == 1), np.flatnonzero(np.diff(padded) == -1)
        for s, e in zip(starts, ends, strict=False):
            if e - s + 1 >= STUCK_MIN_RUN:
                out[s - 1:e, j] = True
    return out


def fault_flags(speeds: pd.DataFrame, z: pd.DataFrame, neighbours: dict[str, list[str]]) -> pd.DataFrame:
    """Long frame [timestamp, sensor_id, fault_type] of physically implausible readings."""
    v = speeds.to_numpy()
    d1 = np.full_like(v, np.nan)
    d1[1:] = v[1:] - v[:-1]
    d2 = np.full_like(v, np.nan)
    d2[:-1] = v[1:] - v[:-1]
    spike = (np.abs(d1) > SPIKE_JUMP) & (np.abs(d2) > SPIKE_REVERSAL) & (np.sign(d1) != np.sign(d2))
    stuck = _stuck_mask(v)
    frames = []
    for name, mask in (("spike", spike), ("stuck", stuck)):
        r, c = np.nonzero(mask)
        frames.append(pd.DataFrame({"timestamp": speeds.index[r], "sensor_id": speeds.columns[c], "fault_type": name}))
    return pd.concat(frames, ignore_index=True)


def _hourly_features(speeds: pd.DataFrame, z: pd.DataFrame, neighbours, profile: Profile) -> pd.DataFrame:
    zh_mean = z.resample("1h").mean()
    nbr = neighbour_mean(zh_mean, neighbours)
    k = _key(speeds.index)
    expected = pd.DataFrame(profile.median.reindex(columns=speeds.columns).to_numpy()[k], index=speeds.index,
                            columns=speeds.columns).resample("1h").mean()
    parts = {
        "mean_speed": speeds.resample("1h").mean(),
        "expected_speed": expected,
        "z_mean": zh_mean,
        "z_min": z.resample("1h").min(),
        "z_max": z.resample("1h").max(),
        "max_abs_change": speeds.diff().abs().resample("1h").max(),
        "nbr_z_mean": nbr,
        "nbr_z_gap": zh_mean - nbr,
        "coverage": speeds.notna().resample("1h").mean(),
    }
    long = pd.concat({k: v.stack(future_stack=True) for k, v in parts.items()}, axis=1)
    long.index.names = ["timestamp", "sensor_id"]
    return long.reset_index()


def detect_frame(speeds: pd.DataFrame, neighbours: dict[str, list[str]], train_end: pd.Timestamp) -> pd.DataFrame:
    profile = reference_profile(speeds[speeds.index <= train_end])
    z = robust_zscores(speeds, profile)
    feats = _hourly_features(speeds, z, neighbours, profile)
    feats = feats[feats["coverage"] >= 0.5].reset_index(drop=True)
    X = feats[MODEL_FEATURES].fillna(0.0).to_numpy()
    is_train = (feats["timestamp"] <= train_end).to_numpy()
    scaler = StandardScaler().fit(X[is_train])
    Xs = scaler.transform(X)
    rng = np.random.default_rng(config.SEED)
    tr_idx = np.flatnonzero(is_train)
    fit_idx = rng.choice(tr_idx, size=min(len(tr_idx), 50_000), replace=False)
    iso = IsolationForest(n_estimators=200, contamination=0.01, random_state=config.SEED, n_jobs=-1).fit(Xs[fit_idx])
    lof = LocalOutlierFactor(n_neighbors=35, novelty=True).fit(Xs[fit_idx])
    feats["iforest_score"] = -iso.score_samples(Xs)
    feats["lof_score"] = -lof.score_samples(Xs)
    thr_if = np.quantile(feats.loc[is_train, "iforest_score"], 0.99)
    thr_lof = np.quantile(feats.loc[is_train, "lof_score"], 0.99)
    feats["stat_score"] = feats["z_mean"].abs()
    thr_stat = np.quantile(feats.loc[is_train, "stat_score"].dropna(), 0.99)
    feats["stat_flag"] = feats["stat_score"] > thr_stat
    feats["iforest_flag"] = feats["iforest_score"] > thr_if
    feats["lof_flag"] = feats["lof_score"] > thr_lof
    feats["methods_flagged"] = feats[["stat_flag", "iforest_flag", "lof_flag"]].sum(axis=1).astype(int)

    faults = fault_flags(speeds, z, neighbours)
    faults["timestamp"] = faults["timestamp"].dt.floor("h")
    fh = faults.groupby(["timestamp", "sensor_id"])["fault_type"].agg(lambda s: ",".join(sorted(set(s)))).reset_index()
    feats = feats.merge(fh, on=["timestamp", "sensor_id"], how="left")
    feats["fault_types"] = feats["fault_type"].fillna("")
    feats = feats.drop(columns="fault_type")

    events = feats[(feats["methods_flagged"] > 0) | (feats["fault_types"] != "")].copy()
    events["direction"] = np.where(events["z_mean"] < 0, "slowdown", "speed-up")
    shared = np.where(events["direction"] == "slowdown", events["nbr_z_mean"] <= -2, events["nbr_z_mean"] >= 2)
    events["category"] = np.select([events["fault_types"] != "", shared], ["sensor_fault", "traffic"], "local")
    events["severity"] = np.select([events["methods_flagged"] >= 3, events["methods_flagged"] == 2], ["high", "medium"], "low")
    events["period"] = np.where(events["timestamp"] <= train_end, "train", "after_train")
    cols = ["timestamp", "sensor_id", "mean_speed", "expected_speed", "z_mean", "z_min", "nbr_z_mean", "max_abs_change",
            "iforest_score", "lof_score", "stat_flag", "iforest_flag", "lof_flag", "methods_flagged", "fault_types",
            "direction", "category", "severity", "period", "coverage"]
    return events[cols].sort_values(["timestamp", "sensor_id"]).reset_index(drop=True)


def run(dataset: str) -> dict:
    from ml.training.train import prepare

    prep = prepare(dataset)
    out = config.artifacts_dir(dataset)
    ev = detect_frame(prep.speeds, prep.neighbours, prep.split.train_end)
    ev.to_parquet(out / "anomalies.parquet", index=False)
    outage = outage_mask(prep.speeds)
    dropout = prep.speeds[~outage].isna().mean()
    summary = {
        "n_events": int(len(ev)),
        "by_category": ev["category"].value_counts().to_dict(),
        "by_severity": ev["severity"].value_counts().to_dict(),
        "by_direction": ev["direction"].value_counts().to_dict(),
        "by_category_severity": {f"{a}|{b}": int(n) for (a, b), n in ev.groupby(["category", "severity"]).size().items()},
        "fault_types": ev.loc[ev.fault_types != "", "fault_types"].str.split(",").explode().value_counts().to_dict(),
        "sensor_hours_evaluated": int(prep.speeds.resample("1h").mean().notna().sum().sum()),
        "dropout_pct_by_sensor_excluding_outages": {k: float(100 * v) for k, v in dropout.items()},
        "method": __doc__,
    }
    (out / "anomaly_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    log.info("anomalies: %s", summary["by_category"])
    return summary
