"""SHAP explanations (TreeExplainer) for the XGBoost forecasters.

SHAP values split a prediction into the model's average prediction (base value) plus one
contribution per feature, in mph: positive pushes the forecast speed up, negative pulls it down.
"""
from __future__ import annotations

import json
import logging

import joblib
import numpy as np
import pandas as pd

from ml import config
from ml.features.build import FEATURE_COLUMNS

log = logging.getLogger(__name__)

FEATURE_LABELS = {
    "lag_0": "Current speed", "lag_1": "Speed 5 min ago", "lag_3": "Speed 15 min ago",
    "lag_6": "Speed 30 min ago", "lag_12": "Speed 60 min ago", "lag_1d": "Speed at this time yesterday",
    "roll_mean_3": "Average speed, last 15 min", "roll_mean_6": "Average speed, last 30 min",
    "roll_mean_12": "Average speed, last hour", "roll_std_6": "Speed variability, last 30 min",
    "roll_std_12": "Speed variability, last hour", "diff_1": "Change over last 5 min",
    "diff_3": "Change over last 15 min", "pct_change_3": "Relative change over last 15 min",
    "lag_0_missing": "Current reading missing", "nbr_mean_lag_0": "Neighbouring sensors' current speed",
    "nbr_mean_diff_3": "Neighbours' change over last 15 min", "nbr_gap": "Gap to neighbours' speed",
    "sensor_code": "Sensor identity", "latitude": "Latitude", "longitude": "Longitude",
    "hour": "Hour of day", "dow": "Day of week", "is_weekend": "Weekend", "month": "Month",
    "is_peak": "Weekday peak hour", "is_holiday": "Public holiday", "tod_sin": "Time of day (cycle, sin)",
    "tod_cos": "Time of day (cycle, cos)", "hist_avg": "Typical speed for the target time",
}
FEATURE_GROUPS = {
    **{f: "Recent speed" for f in ["lag_0", "lag_1", "lag_3", "lag_6", "lag_12", "roll_mean_3", "roll_mean_6",
                                   "roll_mean_12", "lag_0_missing"]},
    **{f: "Recent trend" for f in ["diff_1", "diff_3", "pct_change_3", "roll_std_6", "roll_std_12"]},
    **{f: "Neighbouring sensors" for f in ["nbr_mean_lag_0", "nbr_mean_diff_3", "nbr_gap"]},
    **{f: "Location & sensor identity" for f in ["sensor_code", "latitude", "longitude"]},
    **{f: "Time & calendar" for f in ["hour", "dow", "is_weekend", "month", "is_peak", "is_holiday", "tod_sin", "tod_cos"]},
    **{f: "Typical speed for this time" for f in ["hist_avg", "lag_1d"]},
}


def _explainer(model):
    import shap

    exp = getattr(model, "_shap_explainer", None)
    if exp is None:
        exp = shap.TreeExplainer(model.model)
        model._shap_explainer = exp
    return exp


def _base(exp) -> float:
    return float(np.ravel(exp.expected_value)[0])


def shap_values(model, X: pd.DataFrame) -> tuple[np.ndarray, float]:
    exp = _explainer(model)
    return np.asarray(exp.shap_values(X[FEATURE_COLUMNS])), _base(exp)


def explain_row(model, x: pd.DataFrame) -> dict:
    sv, base = shap_values(model, x.iloc[[0]])
    vals = x.iloc[0][FEATURE_COLUMNS]
    contrib = [{"feature": f, "label": FEATURE_LABELS[f], "group": FEATURE_GROUPS[f],
                "value": None if pd.isna(vals[f]) else float(vals[f]), "shap": float(sv[0, i])}
               for i, f in enumerate(FEATURE_COLUMNS)]
    contrib.sort(key=lambda c: abs(c["shap"]), reverse=True)
    return {"base_value": base, "prediction": float(model.predict(x.iloc[[0]], None)[0]), "contributions": contrib}


def global_importance(model, X_sample: pd.DataFrame, n_dependence: int = 6, max_points: int = 1000) -> dict:
    sv, base = shap_values(model, X_sample)
    mean_abs = np.abs(sv).mean(axis=0)
    feats = sorted(({"feature": f, "label": FEATURE_LABELS[f], "group": FEATURE_GROUPS[f],
                     "mean_abs_shap": float(mean_abs[i])} for i, f in enumerate(FEATURE_COLUMNS)),
                   key=lambda r: r["mean_abs_shap"], reverse=True)
    grp = pd.DataFrame(feats).groupby("group")["mean_abs_shap"].sum().sort_values(ascending=False)
    rng = np.random.default_rng(config.SEED)
    take = rng.choice(len(X_sample), size=min(max_points, len(X_sample)), replace=False)
    dependence = []
    for r in feats[:n_dependence]:
        i = FEATURE_COLUMNS.index(r["feature"])
        xv = X_sample[r["feature"]].to_numpy()[take]
        pts = [{"x": float(a), "shap": float(b)} for a, b in zip(xv, sv[take, i], strict=False) if not np.isnan(a)]
        dependence.append({"feature": r["feature"], "label": r["label"], "points": pts})
    return {"base_value": base, "n_rows": int(len(X_sample)), "features": feats,
            "groups": [{"group": g, "mean_abs_shap": float(v)} for g, v in grp.items()], "dependence": dependence}


def run(dataset: str, n_rows: int = 2000) -> dict:
    from ml.features import build
    from ml.training.train import prepare

    prep = prepare(dataset)
    out = config.artifacts_dir(dataset)
    rng = np.random.default_rng(config.SEED)
    result = {}
    for h_min, steps in config.HORIZONS.items():
        path = out / "models" / f"xgboost_h{h_min}.joblib"
        if not path.exists():
            continue
        model = joblib.load(path)
        test_idx = prep.speeds.index[prep.speeds.index >= prep.split.test_start]
        origins = rng.choice(test_idx[:-steps], size=min(len(test_idx) - steps, n_rows // 10), replace=False)
        X, y, meta = build.build_supervised(prep.speeds, prep.neighbours, prep.sensors, steps,
                                            timestamps=np.sort(origins), hist_avg=prep.hist_table)
        ok = X["lag_0"].notna().to_numpy()
        X = X[ok].reset_index(drop=True)
        X = X.iloc[rng.choice(len(X), size=min(n_rows, len(X)), replace=False)]
        g = global_importance(model, X)
        g["horizon"] = h_min
        g["split"] = "test"
        (out / f"explainability_h{h_min}.json").write_text(json.dumps(g))
        result[h_min] = [f["feature"] for f in g["features"][:5]]
        log.info("SHAP h=%d top: %s", h_min, result[h_min])
    return result
