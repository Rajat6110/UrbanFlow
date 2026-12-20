"""Generate and execute the analysis notebooks from the `ml` package.

Notebooks are thin: every computation lives in `ml/` (tested); notebooks narrate and display.
Usage: python scripts/make_notebooks.py [01 02 ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NB_DIR = ROOT / "notebooks"

SETUP = """import sys, json, warnings
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, matplotlib.pyplot as plt
warnings.filterwarnings("ignore", category=FutureWarning)
pd.set_option("display.precision", 2)
from ml import config
DATASET = "metr-la"
"""

M, C = "md", "code"

NOTEBOOKS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "01": ("01_data_exploration.ipynb", [
        (M, "# 01 · Data exploration — METR-LA\n\nFirst look at the raw DCRNN release: what the file "
            "actually contains, how missing data is encoded, and how the sensors relate to the road network. "
            "See `docs/data_card.md` for the summary."),
        (C, SETUP),
        (C, "from ml.preprocessing.ingest import load_speeds, load_sensor_locations, load_distances\n"
            "spec = config.DATASETS[DATASET]\nraw = load_speeds(spec)\nraw.iloc[:5, :8]"),
        (C, "print(raw.shape, raw.index.min(), raw.index.max())\n"
            "print('interval counts:', raw.index.to_series().diff().value_counts().to_dict())\n"
            "print('duplicate timestamps:', raw.index.duplicated().sum())"),
        (M, "## How is missing data encoded?\nThere are no NaNs in the file. Readings of exactly **0 mph** appear in "
            "8% of cells and frequently for *every* sensor at once — a system outage, not stopped traffic."),
        (C, "v = raw.to_numpy()\nprint('NaN:', np.isnan(v).sum(), '| zero share: %.2f%%' % (100*(v==0).mean()))\n"
            "all_zero = (v == 0).all(axis=1)\nprint('timestamps where all 207 sensors read 0:', all_zero.sum())\n"
            "pd.Series(v[v>0]).describe()"),
        (C, "from ml.preprocessing.clean import zeros_to_nan, regularize, quality_report\n"
            "speeds = regularize(zeros_to_nan(raw))\nq = quality_report(raw, speeds)\n"
            "{k: v for k, v in q.items() if not isinstance(v, dict)}"),
        (C, "gaps = pd.Series(q['longest_gap_steps_by_sensor']).sort_values(ascending=False)\n"
            "miss = pd.Series(q['missing_pct_by_sensor']).sort_values(ascending=False)\n"
            "pd.DataFrame({'missing_pct': miss, 'longest_gap_steps': gaps}).head(10)"),
        (M, "## Sensor metadata and road network"),
        (C, "loc = load_sensor_locations(spec); dist = load_distances(spec)\n"
            "print(len(loc), 'sensors located;', dist.shape[0], 'directed road distances')\nloc.describe()"),
        (C, "ids = set(raw.columns)\nd = dist[dist['from'].isin(ids) & dist['to'].isin(ids) & (dist['from'] != dist['to'])]\n"
            "print('pairs among the 207 sensors:', len(d))\n(d['cost']/1000).describe()"),
        (M, "**Take-aways.** Speed in mph only; 0 = missing; long outage blocks must be excluded from "
            "evaluation rather than imputed; road distances allow neighbour features based on the network, not "
            "straight-line distance."),
    ]),
    "02": ("02_eda.ipynb", [
        (M, "# 02 · Exploratory data analysis\n\nThe narrative report is `docs/eda_report.md`; this notebook "
            "reproduces its tables and figures from `ml.eda`."),
        (C, SETUP),
        (C, "from ml.eda import aggregates as agg\nfrom ml.eda.report import load_processed, train_slice\n"
            "speeds, sensors, dist = load_processed(DATASET)\nspeeds.shape"),
        (C, "hp = agg.hourly_profile(speeds)\nax = hp.plot(x='hour', y='mean', figsize=(7,3), legend=False, title='Mean speed by hour')\n"
            "ax.fill_between(hp['hour'], hp['p10'], hp['p90'], alpha=.2); hp.round(1).T"),
        (C, "dh = agg.day_hour_matrix(speeds)\nplt.figure(figsize=(8,3)); plt.imshow(dh, aspect='auto', cmap='Blues_r'); "
            "plt.colorbar(label='mph'); plt.yticks(range(7), ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']); plt.title('Day × hour');"),
        (C, "ww = agg.weekday_weekend_profile(speeds)\nww.set_index('time_of_day').plot(figsize=(8,3), title='Weekday vs weekend');"),
        (C, "ss = agg.sensor_summary(speeds, sensors)\nss.nsmallest(10, 'peak_mean')[['sensor_id','peak_mean','offpeak_mean','peak_drop','missing_pct']]"),
        (C, "nc = agg.neighbour_correlation(train_slice(speeds), dist, k=5)\n"
            "nc.groupby(pd.cut(nc.distance_m, [0,1000,2000,4000,8000,np.inf]), observed=True)[['corr','corr_level']].median()"),
        (C, "ds = agg.daily_series(speeds)\nds.plot(x='date', y='mean', figsize=(9,3), legend=False, title='Daily mean speed');"),
        (C, "stats = json.loads((config.artifacts_dir(DATASET)/'analytics'/'eda_stats.json').read_text())\n"
            "{k: v for k, v in stats.items() if not isinstance(v, (list, dict))}"),
    ]),
}


def build(key: str) -> Path:
    fname, cells = NOTEBOOKS[key]
    nb = nbformat.v4.new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.cells = [nbformat.v4.new_markdown_cell(s) if t == M else nbformat.v4.new_code_cell(s) for t, s in cells]
    NotebookClient(nb, timeout=1800, kernel_name="python3", resources={"metadata": {"path": str(NB_DIR)}}).execute()
    path = NB_DIR / fname
    nbformat.write(nb, path)
    return path


if __name__ == "__main__":
    NB_DIR.mkdir(exist_ok=True)
    for k in sys.argv[1:] or sorted(NOTEBOOKS):
        print("executed", build(k))
