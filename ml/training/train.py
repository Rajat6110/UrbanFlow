"""Train and evaluate all forecasters on a chronological split; write artifacts.

python -m ml.training.train --dataset metr-la [--models ...] [--horizons 15 30 60]

Evaluation rows: origin t with an observed target at t+h AND a recent observation at t (lag_0 not
missing after <= 30-minute past-only fill). Rows inside long outages are not forecastable by any
method and are excluded for every model alike, so all models are scored on identical rows.
"""
from __future__ import annotations

import argparse
import json
import logging
import platform
import subprocess
import time
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd

from ml import config
from ml.evaluation.metrics import evaluate
from ml.features import build, spatial, splits
from ml.preprocessing.pipeline import load_processed
from ml.training.baselines import (
    HistoricalAverageForecaster,
    MovingAverageForecaster,
    PersistenceForecaster,
    historical_average_table,
)
from ml.training.ml_models import LinearForecaster, RandomForestForecaster, XGBoostForecaster

log = logging.getLogger(__name__)

MODEL_CLASSES = {
    "persistence": PersistenceForecaster,
    "moving_average": MovingAverageForecaster,
    "historical_average": HistoricalAverageForecaster,
    "linear": LinearForecaster,
    "random_forest": RandomForestForecaster,
    "xgboost": XGBoostForecaster,
}
BASELINES = ["persistence", "moving_average", "historical_average"]
NEIGHBOURS_K = 3


@dataclass
class Prepared:
    speeds: pd.DataFrame
    sensors: pd.DataFrame
    neighbours: dict[str, list[str]]
    split: splits.Split
    hist_table: pd.DataFrame


def prepare(dataset: str) -> Prepared:
    speeds, sensors, dist = load_processed(dataset)
    nbrs = spatial.nearest_neighbours(dist, list(speeds.columns), k=NEIGHBOURS_K)
    sp = splits.chronological_split(speeds.index)
    table = historical_average_table(speeds[speeds.index <= sp.train_end])
    return Prepared(speeds, sensors, nbrs, sp, table)


def make_model(name: str, xgb_params: dict | None = None):
    if name == "xgboost":
        return XGBoostForecaster(**(xgb_params or {}))
    return MODEL_CLASSES[name]()


def stride_mask(timestamps: pd.Series, stride: int) -> np.ndarray:
    steps = ((timestamps - timestamps.min()) // pd.Timedelta(minutes=config.STEP_MINUTES)).to_numpy()
    return steps % stride == 0


def _git_sha() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=config.ROOT, text=True).strip()
    except Exception:
        return None


def _versions() -> dict:
    import sklearn
    import xgboost

    return {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__,
            "scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__}


def _segment_metrics(y, p, X) -> dict:
    peak = X["is_peak"].to_numpy() == 1
    return {"all": evaluate(y, p), "peak": evaluate(y[peak], p[peak]), "offpeak": evaluate(y[~peak], p[~peak])}


def _walk_forward(prep: Prepared, horizon_min: int, models: list[str], stride: int, xgb_params, n_folds=3) -> dict:
    idx = prep.speeds.index
    until = idx[idx <= prep.split.val_end]
    days_available = (until[-1] - until[0]).days
    val_days = int(min(7, max(1, days_available // (n_folds + 2))))
    folds = splits.walk_forward_folds(until, n_folds=n_folds, val_days=val_days)
    out = {"horizon": horizon_min, "val_days": val_days, "folds": [], "summary": {}}
    for k, (tr_end, v0, v1) in enumerate(folds):
        table = historical_average_table(prep.speeds[idx <= tr_end])  # refit per fold: no look-ahead
        X, y, meta = build.build_supervised(prep.speeds[idx <= v1], prep.neighbours, prep.sensors,
                                            config.HORIZONS[horizon_min], hist_avg=table)
        usable = X["lag_0"].notna().to_numpy()
        ts = meta["timestamp"]
        tr = ((ts <= tr_end).to_numpy() & usable & stride_mask(ts, stride))
        va = ((ts >= v0) & (ts <= v1)).to_numpy() & usable
        fold = {"fold": k + 1, "train_end": str(tr_end), "val_start": str(v0), "val_end": str(v1), "models": {}}
        for name in models:
            m = make_model(name, xgb_params)
            # early stopping uses the fold's validation rows; with fixed params this mimics model selection
            m.fit(X[tr], y[tr], meta[tr], X_val=X[va], y_val=y[va])
            fold["models"][name] = evaluate(y[va].to_numpy(), m.predict(X[va], meta[va]))
        out["folds"].append(fold)
        log.info("walk-forward fold %d done", k + 1)
    for name in models:
        maes = [f["models"][name]["mae"] for f in out["folds"]]
        out["summary"][name] = {"mae_mean": float(np.mean(maes)), "mae_std": float(np.std(maes)),
                                "rmse_mean": float(np.mean([f["models"][name]["rmse"] for f in out["folds"]]))}
    return out


def run(dataset: str, models: list[str] | None = None, horizons: list[int] | None = None, train_stride: int = 3,
        xgb_params: dict | None = None, walk_forward: bool = True) -> dict:
    models = models or list(MODEL_CLASSES)
    horizons = horizons or list(config.HORIZONS)
    out = config.artifacts_dir(dataset)
    (out / "models").mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    prep = prepare(dataset)
    prep.hist_table.to_parquet(out / "historical_average.parquet", index=False)

    metrics: dict = {"dataset": dataset, "split": prep.split.as_dict(), "horizons": {}, "by_hour": {}}
    meta_info: dict = {"dataset": dataset, "git_sha": _git_sha(), "versions": _versions(), "seed": config.SEED,
                       "train_stride": train_stride, "split": prep.split.as_dict(), "rows": {}, "fit_seconds": {},
                       "xgboost_best_iteration": {}, "neighbours_k": NEIGHBOURS_K}
    test_frames, val_frames, sensor_rows = [], [], []

    for h_min in horizons:
        steps = config.HORIZONS[h_min]
        X, y, meta = build.build_supervised(prep.speeds, prep.neighbours, prep.sensors, steps, hist_avg=prep.hist_table)
        lab = splits.assign(meta["timestamp"], prep.split).to_numpy()
        usable = X["lag_0"].notna().to_numpy()
        tr = (lab == "train") & usable & stride_mask(meta["timestamp"], train_stride)
        va = (lab == "val") & usable
        te = (lab == "test") & usable
        meta_info["rows"][str(h_min)] = {"train": int(tr.sum()), "val": int(va.sum()), "test": int(te.sum()),
                                         "excluded_no_recent_obs": int((~usable & (lab != "embargo")).sum())}
        y_np = y.to_numpy()
        hm = {}
        test_df = meta[te].reset_index(drop=True).assign(horizon=h_min, y_true=y_np[te])
        val_df = meta[va].reset_index(drop=True).assign(horizon=h_min, y_true=y_np[va])
        target_hour = (meta.loc[te, "timestamp"] + pd.Timedelta(minutes=h_min)).dt.hour.to_numpy()
        by_hour = {}
        for name in models:
            t0 = time.time()
            m = make_model(name, xgb_params)
            m.fit(X[tr], y[tr], meta[tr], X_val=X[va], y_val=y[va])
            meta_info["fit_seconds"][f"{name}_h{h_min}"] = round(time.time() - t0, 1)
            if name == "xgboost":
                meta_info["xgboost_best_iteration"][str(h_min)] = m.best_iteration
                m.model.save_model(out / "models" / f"xgboost_h{h_min}.json")
            joblib.dump(m, out / "models" / f"{name}_h{h_min}.joblib", compress=3)
            pv, pt = m.predict(X[va], meta[va]), m.predict(X[te], meta[te])
            hm[name] = {"val": evaluate(y_np[va], pv), "test": evaluate(y_np[te], pt),
                        "test_segments": _segment_metrics(y_np[te], pt, X[te])}
            test_df[name] = pt
            if name in ("xgboost", "persistence", "linear"):
                val_df[name] = pv
            err = pd.DataFrame({"h": target_hour, "ae": np.abs(y_np[te] - pt)})
            by_hour[name] = err.groupby("h")["ae"].mean().round(4).to_dict()
            per_sensor = pd.DataFrame({"sensor_id": meta.loc[te, "sensor_id"].to_numpy(), "e": y_np[te] - pt})
            g = per_sensor.groupby("sensor_id")["e"]
            sensor_rows.append(pd.DataFrame({"sensor_id": g.size().index, "horizon": h_min, "model": name,
                                             "mae": g.apply(lambda e: np.abs(e).mean()).to_numpy(),
                                             "rmse": g.apply(lambda e: np.sqrt((e ** 2).mean())).to_numpy(),
                                             "n": g.size().to_numpy()}))
            log.info("h=%d %-18s test MAE %.3f RMSE %.3f (%.0fs)", h_min, name, hm[name]["test"]["mae"],
                     hm[name]["test"]["rmse"], time.time() - t0)
        metrics["horizons"][str(h_min)] = hm
        metrics["by_hour"][str(h_min)] = {k: {str(h): v for h, v in d.items()} for k, d in by_hour.items()}
        test_frames.append(test_df)
        val_frames.append(val_df)
        del X, y, meta

    if walk_forward:
        wf_h = 30 if 30 in horizons else horizons[0]
        wf_models = [m for m in ("persistence", "linear", "xgboost") if m in models]
        metrics["walk_forward"] = _walk_forward(prep, wf_h, wf_models, train_stride, xgb_params)

    pd.concat(test_frames, ignore_index=True).to_parquet(out / "test_predictions.parquet", index=False)
    pd.concat(val_frames, ignore_index=True).to_parquet(out / "val_predictions.parquet", index=False)
    pd.concat(sensor_rows, ignore_index=True).to_parquet(out / "per_sensor_metrics.parquet", index=False)
    (out / "feature_config.json").write_text(json.dumps({
        "feature_columns": build.FEATURE_COLUMNS, "horizons": {str(k): v for k, v in config.HORIZONS.items()},
        "trained_horizons": horizons, "models": models, "sensor_order": list(prep.speeds.columns),
        "neighbours": prep.neighbours, "impute_limit_steps": config.IMPUTE_LIMIT_STEPS, "train_stride": train_stride,
    }, indent=1))
    meta_info["total_seconds"] = round(time.time() - t_start, 1)
    (out / "training_metadata.json").write_text(json.dumps(meta_info, indent=1))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    return metrics


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="metr-la")
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--horizons", nargs="*", type=int, default=None)
    ap.add_argument("--stride", type=int, default=3)
    ap.add_argument("--no-walk-forward", action="store_true")
    a = ap.parse_args()
    run(a.dataset, a.models, a.horizons, a.stride, walk_forward=not a.no_walk_forward)
