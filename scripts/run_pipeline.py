"""End-to-end reproducible pipeline.

python scripts/run_pipeline.py --dataset metr-la                 # all steps
python scripts/run_pipeline.py --dataset metr-la --steps train   # selected steps
"""
from __future__ import annotations

import argparse
import logging
import time

STEPS = ["ingest", "clean", "eda", "train", "ts", "congestion", "anomaly", "spatial", "shap"]


def run_step(step: str, dataset: str) -> None:
    if step == "ingest":
        from ml.preprocessing.ingest import download_dataset
        download_dataset(dataset)
    elif step == "clean":
        from ml.preprocessing.pipeline import process_dataset
        process_dataset(dataset)
    elif step == "eda":
        from ml.eda.report import write_eda
        write_eda(dataset)
    elif step == "train":
        from ml.training.train import run
        run(dataset)
    elif step == "ts":
        from ml.training.timeseries_models import run as run_ts
        run_ts(dataset)
    elif step == "congestion":
        from ml.analytics.congestion import run as run_congestion
        run_congestion(dataset)
    elif step == "anomaly":
        from ml.anomaly_detection.detect import run as run_anomaly
        run_anomaly(dataset)
    elif step == "spatial":
        from ml.analytics.spatial import run as run_spatial
        run_spatial(dataset)
    elif step == "shap":
        from ml.explainability.shap_explain import run as run_shap
        run_shap(dataset)
    else:
        raise ValueError(step)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="metr-la")
    ap.add_argument("--steps", default=",".join(STEPS), help=f"comma-separated subset of {STEPS}")
    a = ap.parse_args()
    for s in a.steps.split(","):
        t = time.time()
        logging.info("=== step %s ===", s)
        run_step(s.strip(), a.dataset)
        logging.info("=== step %s done in %.0fs ===", s, time.time() - t)
