"""EDA figures (docs/figures) and analytics JSON (artifacts/<dataset>/analytics).

Descriptive aggregates use the full period. Anything that informs modelling choices
(neighbour correlations) uses only the training period (first 70% of timestamps).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from ml import config  # noqa: E402
from ml.eda import aggregates as agg  # noqa: E402
from ml.features.temporal import peak_mask  # noqa: E402

log = logging.getLogger(__name__)

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
# sequential: light = fast/free, dark = slow (magnitude of slowness)
SLOW_CMAP = LinearSegmentedColormap.from_list(
    "slow", ["#0e3d7e", "#1b64be", "#338ced", "#84b9f3", "#cce3fd"]
)
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": INK2,
        "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "semibold",
        "axes.titlelocation": "left", "legend.frameon": False,
    })


def load_processed(name: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    d = config.processed_dir(name)
    speeds = pd.read_parquet(d / "speed.parquet")
    sensors = pd.read_parquet(d / "sensors.parquet")
    dist = pd.read_parquet(d / "distances.parquet")
    return speeds, sensors, dist


def train_slice(speeds: pd.DataFrame) -> pd.DataFrame:
    return speeds.iloc[: int(len(speeds) * config.TRAIN_FRAC)]


def _records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", date_format="iso"))


def _day_mean(net: pd.Series, day: str) -> float | None:
    sel = net[net.index.normalize() == pd.Timestamp(day)]
    return float(sel.mean()) if len(sel) else None


def _save(fig, path: Path):
    fig.savefig(path)
    plt.close(fig)


def write_eda(name: str, fig_dir: Path | None = None) -> dict:
    _style()
    speeds, sensors, dist = load_processed(name)
    fig_dir = fig_dir or (config.DOCS_DIR / "figures")
    fig_dir.mkdir(parents=True, exist_ok=True)
    out = config.artifacts_dir(name) / "analytics"
    out.mkdir(parents=True, exist_ok=True)
    pfx = name.replace("-", "_")

    hp = agg.hourly_profile(speeds)
    dh = agg.day_hour_matrix(speeds)
    ww = agg.weekday_weekend_profile(speeds)
    ss = agg.sensor_summary(speeds, sensors)
    ds = agg.daily_series(speeds)
    nc = agg.neighbour_correlation(train_slice(speeds), dist, k=5)
    missing_hourly = speeds.isna().mean(axis=1).resample("1h").mean()

    # --- JSON artifacts for the API ---------------------------------------------------
    (out / "hourly_profile.json").write_text(json.dumps(_records(hp)))
    dh_long = dh.stack().rename("mean_speed").reset_index().rename(columns={"level_1": "hour"})
    (out / "day_hour.json").write_text(json.dumps(_records(dh_long)))
    (out / "weekday_weekend.json").write_text(json.dumps(_records(ww)))
    (out / "sensor_summary.json").write_text(json.dumps(_records(ss)))
    (out / "daily_series.json").write_text(json.dumps(_records(ds)))
    (out / "neighbour_correlation.json").write_text(json.dumps(_records(nc)))
    mh = missing_hourly.rename("missing_share").reset_index()
    (out / "missingness_hourly.json").write_text(json.dumps(_records(mh)))

    vals = speeds.to_numpy().ravel()
    vals = vals[~np.isnan(vals)]
    peak = peak_mask(speeds.index)
    net = speeds.mean(axis=1)
    stats = {
        "n_readings_observed": int(vals.size),
        "speed_mean": float(vals.mean()), "speed_median": float(np.median(vals)),
        "speed_p05": float(np.percentile(vals, 5)), "speed_p95": float(np.percentile(vals, 95)),
        "share_below_40": float((vals < 40).mean()), "share_below_20": float((vals < 20).mean()),
        "share_at_70": float((vals >= 70).mean()),
        "network_peak_mean": float(net[peak].mean()), "network_offpeak_mean": float(net[~peak].mean()),
        "weekday_mean": float(net[net.index.day_of_week < 5].mean()),
        "weekend_mean": float(net[net.index.day_of_week >= 5].mean()),
        "slowest_hour_weekday": int(dh.loc[0:4].mean().idxmin()),
        "slowest_cell": {"dow": int(dh.stack().idxmin()[0]), "hour": int(dh.stack().idxmin()[1]),
                         "speed": float(dh.stack().min())},
        "neighbour_corr_median": float(nc["corr"].median()),
        "neighbour_corr_level_median": float(nc["corr_level"].median()),
        "neighbour_corr_level_by_distance": {
            str(k): float(v) for k, v in nc.groupby(
                pd.cut(nc["distance_m"], [0, 1000, 2000, 4000, 8000, np.inf]), observed=True
            )["corr_level"].median().items()
        },
        "neighbour_corr_by_distance": {
            str(k): float(v) for k, v in nc.groupby(
                pd.cut(nc["distance_m"], [0, 1000, 2000, 4000, 8000, np.inf]), observed=True
            )["corr"].median().items()
        },
        "top_congested_peak": _records(ss.nsmallest(10, "peak_mean")[["sensor_id", "peak_mean", "offpeak_mean", "peak_drop", "latitude", "longitude"]]),
        "largest_peak_drop": _records(ss.nlargest(10, "peak_drop")[["sensor_id", "peak_mean", "offpeak_mean", "peak_drop"]]),
        "daily_min_date": str(ds.loc[ds["mean"].idxmin(), "date"].date()),
        "daily_min_mean": float(ds["mean"].min()),
        "monthly_mean": {str(k.date()): float(v) for k, v in net.resample("MS").mean().items()},
        "holiday_2012_05_28_mean": _day_mean(net, "2012-05-28"),
        "mondays_mean": float(net[net.index.day_of_week == 0].mean()),
    }
    (out / "eda_stats.json").write_text(json.dumps(stats, indent=2))

    # --- Figures ------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.hist(vals, bins=np.arange(0, 72, 1), color=BLUE, edgecolor="white", linewidth=0.3)
    ax.set(title="Distribution of observed 5-minute speeds (all sensors)", xlabel="Speed (mph)", ylabel="Readings")
    ax.axvline(np.median(vals), color=INK, lw=1, ls="--")
    ax.annotate(f"median {np.median(vals):.1f} mph", (np.median(vals), ax.get_ylim()[1] * 0.9),
                xytext=(-6, 0), textcoords="offset points", ha="right", color=INK)
    _save(fig, fig_dir / f"{pfx}_speed_distribution.png")

    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.fill_between(hp["hour"], hp["p10"], hp["p90"], color=BLUE, alpha=0.18, lw=0, label="10th–90th percentile")
    ax.plot(hp["hour"], hp["mean"], color=BLUE, lw=2, label="Mean")
    ax.set(title="Speed by hour of day (all sensors, all days)", xlabel="Hour of day", ylabel="Speed (mph)", xticks=range(0, 24, 2))
    ax.legend(loc="lower left")
    _save(fig, fig_dir / f"{pfx}_hourly_profile.png")

    fig, ax = plt.subplots(figsize=(8, 3.2))
    im = ax.imshow(dh.to_numpy(), aspect="auto", cmap=SLOW_CMAP)
    ax.set(title="Mean network speed by day and hour", yticks=range(7), yticklabels=DOW, xticks=range(0, 24, 2), xlabel="Hour of day")
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, pad=0.01)
    cb.set_label("mph (darker = slower)")
    _save(fig, fig_dir / f"{pfx}_day_hour_heatmap.png")

    fig, ax = plt.subplots(figsize=(7, 3.4))
    x = np.arange(len(ww))
    ax.plot(x, ww["weekday"], color=BLUE, lw=2)
    ax.plot(x, ww["weekend"], color=ORANGE, lw=2)
    ax.set(title="Network mean speed: weekday vs weekend", ylabel="Speed (mph)",
           xticks=x[::36], xticklabels=ww["time_of_day"].iloc[::36], xlim=(0, len(ww)))
    ax.plot([], [], color=BLUE, label="Weekday"); ax.plot([], [], color=ORANGE, label="Weekend")
    ax.legend(loc="lower left")
    _save(fig, fig_dir / f"{pfx}_weekday_weekend.png")

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw={"width_ratios": [2.2, 1]})
    axes[0].plot(missing_hourly.index, 100 * missing_hourly.to_numpy(), color=BLUE, lw=0.8)
    axes[0].set(title="Share of sensors missing, hourly", ylabel="% sensors missing")
    axes[0].tick_params(axis="x", rotation=30)
    axes[1].hist(ss["missing_pct"], bins=30, color=BLUE, edgecolor="white", linewidth=0.3)
    axes[1].set(title="Missing share per sensor", xlabel="% of timestamps missing", ylabel="Sensors")
    _save(fig, fig_dir / f"{pfx}_missingness.png")

    top = ss.nsmallest(15, "peak_mean").iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 4.6))
    y = np.arange(len(top))
    ax.hlines(y, top["peak_mean"], top["offpeak_mean"], color=GRID, lw=3)
    ax.scatter(top["offpeak_mean"], y, color=BLUE, s=28, zorder=3, label="Off-peak mean")
    ax.scatter(top["peak_mean"], y, color=ORANGE, s=28, zorder=3, label="Weekday peak mean")
    ax.set(yticks=y, yticklabels=top["sensor_id"], xlabel="Speed (mph)", title="15 sensors with the lowest weekday-peak speed")
    ax.legend(loc="lower right")
    _save(fig, fig_dir / f"{pfx}_congested_sensors.png")

    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.scatter(nc["distance_m"] / 1000, nc["corr"], s=10, color=BLUE, alpha=0.5, edgecolor="none")
    ax.set(title="Neighbour correlation of 5-min speed changes vs road distance (train period)",
           xlabel="Road distance to neighbour (km)", ylabel="Pearson r")
    ax.title.set_fontsize(9.5)
    _save(fig, fig_dir / f"{pfx}_neighbour_correlation.png")

    order = ss.sort_values("longitude")["sensor_id"].to_list()
    sub = order[:: max(1, len(order) // 30)]
    cm = train_slice(speeds)[sub].corr()
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    im = ax.imshow(cm.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set(title="Speed correlation, 30 sensors ordered west→east (train period)", xticks=[], yticks=[])
    ax.title.set_fontsize(9.5); ax.grid(False)
    fig.colorbar(im, ax=ax, pad=0.01, label="Pearson r")
    _save(fig, fig_dir / f"{pfx}_correlation_matrix.png")

    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    sc = ax.scatter(ss["longitude"], ss["latitude"], c=ss["peak_mean"], cmap=SLOW_CMAP, s=30, edgecolor="white", linewidth=0.5)
    ax.set(title="Sensor locations coloured by weekday-peak mean speed", xlabel="Longitude", ylabel="Latitude")
    ax.set_aspect(1 / np.cos(np.deg2rad(ss["latitude"].mean())))
    fig.colorbar(sc, ax=ax, pad=0.01, label="mph (darker = slower)", shrink=0.8)
    _save(fig, fig_dir / f"{pfx}_geographic.png")

    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.plot(ds["date"], ds["mean"], color=BLUE, lw=1.6)
    for d0 in ds["date"][ds["date"].dt.day_of_week == 5]:
        ax.axvspan(d0, d0 + pd.Timedelta(days=2), color=GRID, lw=0)
    ax.set(title="Daily mean network speed (weekends shaded)", ylabel="Speed (mph)")
    _save(fig, fig_dir / f"{pfx}_daily_trend.png")

    wk = speeds.loc["2012-04-02":"2012-04-08"] if name == "metr-la" else speeds.iloc[288 * 7: 288 * 14]
    pick = [top["sensor_id"].iloc[-1], ss.nlargest(1, "peak_mean")["sensor_id"].iloc[0]]
    fig, ax = plt.subplots(figsize=(9, 3.2))
    for s, c in zip(pick, [ORANGE, BLUE]):
        ax.plot(wk.index, wk[s], color=c, lw=1, label=f"sensor {s}")
    ax.set(title="One week of 5-minute speeds: most-congested vs least-congested sensor", ylabel="Speed (mph)")
    ax.legend(loc="lower left", ncols=2)
    _save(fig, fig_dir / f"{pfx}_sample_week.png")

    log.info("EDA written: %s, %s", fig_dir, out)
    return stats


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="metr-la")
    print(json.dumps(write_eda(ap.parse_args().dataset), indent=1, default=str)[:6000])
