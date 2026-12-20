"""Speed-based congestion levels (project-defined, NOT an official standard).

METR-LA has speed only, so congestion is defined relative to each sensor's own free-flow speed:
    ratio = speed / free_flow,   free_flow = 85th percentile of the sensor's training-period speeds
    ratio >= 0.85 -> Free flow | >= 0.65 -> Moderate | >= 0.45 -> Heavy | < 0.45 -> Severe
Using each sensor's own reference avoids labelling chronically slow locations as permanently
congested. Probabilities for a forecast come from the empirical distribution of validation-period
forecast errors, pooled by predicted level (errors are larger in congestion than in free flow).
"""
from __future__ import annotations

import json
import logging

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score

from ml import config

log = logging.getLogger(__name__)

LEVELS = ["Free flow", "Moderate", "Heavy", "Severe"]
BANDS = (0.85, 0.65, 0.45)
FREE_FLOW_QUANTILE = 0.85


def free_flow_speeds(speeds_train: pd.DataFrame) -> pd.Series:
    return speeds_train.quantile(FREE_FLOW_QUANTILE).astype("float64").rename("free_flow")


def classify(speed, free_flow) -> np.ndarray:
    speed = np.asarray(speed, dtype="float64")
    ratio = speed / np.asarray(free_flow, dtype="float64")
    lv = np.full(speed.shape, 3, dtype=int)
    lv[ratio >= BANDS[2]] = 2
    lv[ratio >= BANDS[1]] = 1
    lv[ratio >= BANDS[0]] = 0
    lv[np.isnan(ratio)] = -1
    return lv


def residual_pools(y, p, free_flow, min_size: int = 30) -> dict[int, np.ndarray]:
    """Validation residuals (y - p) grouped by the level of the prediction p."""
    y, p, ff = (np.asarray(a, dtype="float64") for a in (y, p, free_flow))
    ok = ~(np.isnan(y) | np.isnan(p))
    r, lv = (y - p)[ok], classify(p[ok], ff[ok])
    pools = {k: np.sort(r[lv == k]) for k in range(4)}
    for k in range(4):
        if pools[k].size < min_size:  # too few to estimate a distribution: fall back to all residuals
            pools[k] = np.sort(r)
    return pools


def class_probabilities(pred, free_flow, residuals) -> np.ndarray:
    """P(level) for each prediction = share of (pred + residual) falling in each level's speed band."""
    pred = np.asarray(pred, dtype="float64")
    ff = np.asarray(free_flow, dtype="float64")
    pools = residuals if isinstance(residuals, dict) else {k: np.sort(np.asarray(residuals, float)) for k in range(4)}
    pred_lv = classify(pred, ff)
    out = np.zeros((len(pred), 4))
    for i in range(len(pred)):
        if pred_lv[i] < 0:
            out[i] = np.nan
            continue
        r = pools[pred_lv[i]]
        # share of outcomes with ratio >= each band edge
        ge = [1 - np.searchsorted(r, b * ff[i] - pred[i], side="left") / r.size for b in BANDS]
        out[i] = [ge[0], ge[1] - ge[0], ge[2] - ge[1], 1 - ge[2]]
    return out


def evaluate_classification(preds: pd.DataFrame, free_flow: pd.Series, models=("xgboost", "persistence")) -> dict:
    result = {}
    ff_all = preds["sensor_id"].map(free_flow).to_numpy()
    for h, sub in preds.groupby("horizon"):
        ff = ff_all[sub.index] if len(ff_all) == len(preds) else sub["sensor_id"].map(free_flow).to_numpy()
        true = classify(sub["y_true"].to_numpy(), ff)
        res = {}
        for m in models:
            if m not in sub:
                continue
            pl = classify(sub[m].to_numpy(), ff)
            ok = (true >= 0) & (pl >= 0)
            cm = confusion_matrix(true[ok], pl[ok], labels=[0, 1, 2, 3])
            res[m] = {
                "accuracy": float((true[ok] == pl[ok]).mean()),
                "macro_f1": float(f1_score(true[ok], pl[ok], labels=[0, 1, 2, 3], average="macro", zero_division=0)),
                "recall_by_level": {LEVELS[k]: float(cm[k, k] / cm[k].sum()) if cm[k].sum() else None for k in range(4)},
                "confusion": cm.tolist(),
                "n": int(ok.sum()),
            }
        res["true_level_share"] = {LEVELS[k]: float((true[true >= 0] == k).mean()) for k in range(4)}
        result[str(h)] = res
    return result


def _brier(probs: np.ndarray, true: np.ndarray) -> float:
    onehot = np.eye(4)[true]
    return float(np.mean(np.sum((probs - onehot) ** 2, axis=1)))


def run(dataset: str, model: str = "xgboost", prob_sample: int = 200_000) -> dict:
    from ml.training.train import prepare

    prep = prepare(dataset)
    out = config.artifacts_dir(dataset)
    ff = free_flow_speeds(prep.speeds[prep.speeds.index <= prep.split.train_end])
    ff.rename_axis("sensor_id").reset_index().to_parquet(out / "free_flow.parquet", index=False)

    val = pd.read_parquet(out / "val_predictions.parquet")
    test = pd.read_parquet(out / "test_predictions.parquet")
    pools_all = {}
    for h, sub in val.groupby("horizon"):
        pools_all[int(h)] = residual_pools(sub["y_true"], sub[model], sub["sensor_id"].map(ff))
    np.savez_compressed(out / "residual_pools.npz", **{f"h{h}_l{k}": v for h, p in pools_all.items() for k, v in p.items()})

    report = {"levels": LEVELS, "bands": list(BANDS), "free_flow_quantile": FREE_FLOW_QUANTILE,
              "definition": "project-defined: ratio of speed to sensor free-flow speed (85th pct of train speeds)",
              "classification": evaluate_classification(test.reset_index(drop=True), ff,
                                                        models=[m for m in ("xgboost", "linear", "persistence", "historical_average") if m in test]),
              "probability_calibration": {}}
    rng = np.random.default_rng(config.SEED)
    for h, sub in test.groupby("horizon"):
        s = sub.iloc[rng.choice(len(sub), size=min(prob_sample, len(sub)), replace=False)]
        f = s["sensor_id"].map(ff).to_numpy()
        true = classify(s["y_true"].to_numpy(), f)
        probs = class_probabilities(s[model].to_numpy(), f, pools_all[int(h)])
        ok = true >= 0
        conf = probs[ok].max(axis=1)
        hit = probs[ok].argmax(axis=1) == true[ok]
        bins = pd.cut(conf, [0, .5, .6, .7, .8, .9, 1.0001])
        rel = pd.DataFrame({"bin": bins, "conf": conf, "hit": hit}).groupby("bin", observed=True).agg(
            mean_confidence=("conf", "mean"), accuracy=("hit", "mean"), n=("hit", "size"))
        report["probability_calibration"][str(h)] = {
            "brier": _brier(probs[ok], true[ok]),
            "reliability": [{"bin": str(i), **{k: float(v) for k, v in r.items()}} for i, r in rel.iterrows()],
        }

    # network congestion shares over time (hourly), observed data
    lv = pd.DataFrame(classify(prep.speeds.to_numpy(), ff.reindex(prep.speeds.columns).to_numpy()[None, :]),
                      index=prep.speeds.index, columns=prep.speeds.columns)
    shares = pd.DataFrame({LEVELS[k]: (lv == k).sum(axis=1) for k in range(4)})
    obs = (lv >= 0).sum(axis=1)
    shares = shares.div(obs.replace(0, np.nan), axis=0).resample("1h").mean()
    shares.reset_index().to_parquet(out / "congestion_timeline.parquet", index=False)
    (out / "congestion.json").write_text(json.dumps(report, indent=1))
    log.info("congestion artifacts written")
    return report
