"""Download and verify a dataset: python scripts/download_data.py --dataset metr-la"""
import argparse
import logging

from ml.config import DATASETS
from ml.preprocessing.ingest import download_dataset

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=sorted(DATASETS), default="metr-la")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    print(download_dataset(a.dataset, force=a.force))
