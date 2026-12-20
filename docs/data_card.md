# Data card

UrbanFlow uses the two benchmark traffic datasets released with DCRNN
(Li, Yu, Shahabi & Liu, *Diffusion Convolutional Recurrent Neural Network: Data-Driven Traffic
Forecasting*, ICLR 2018). Repository: <https://github.com/liyaguang/DCRNN>, MIT licence.
The sensor readings come from loop detectors in Los Angeles County (METR-LA) and from Caltrans
PeMS (PeMS-BAY).

All figures below were measured on the downloaded files with `ml.preprocessing.ingest`.
They were not copied from papers.

## Acquisition

| File | Source | SHA-256 |
|------|--------|---------|
| `metr-la.h5` | DCRNN Google Drive folder, file id `1pAGRfzMx6K9WWsfDcD1NMbIif0T0saFC` | `64784b76…77c05` |
| `pems-bay.h5` | same folder, file id `1wD-mHlqAb2mtHOe_68fZvDh1LpDegMMq` | `65d69fb0…53c8f` |
| `graph_sensor_locations.csv`, `distances_la_2012.csv` | `DCRNN/data/sensor_graph/` | (from GitHub) |
| `graph_sensor_locations_bay.csv`, `distances_bay_2017.csv` | `DCRNN/data/sensor_graph/` | (from GitHub) |

`python scripts/download_data.py --dataset metr-la` downloads the files and verifies their checksums.
Raw files go in `data/raw/<dataset>/` and are not committed.

### File format
The `.h5` files are pandas 0.15 "fixed" frames, and pandas ≥ 2 cannot read them. We read the
PyTables nodes directly:

| Node | METR-LA (`/df`) | PeMS-BAY (`/speed`) |
|------|-----------------|---------------------|
| `axis0` (columns) | sensor ids, `bytes` (`b'773869'`) | sensor ids, `int64` |
| `axis1` (index) | int64 nanoseconds since epoch | same |
| `block0_values` | float64 `(T, N)` speeds | same |

Sensor ids are normalised to strings in both datasets.

## METR-LA (primary dataset)

| Property | Value |
|----------|-------|
| Sensors | 207 (all with coordinates) |
| Period | 2012-03-01 00:00 → 2012-06-27 23:55 |
| Interval | 5 minutes, 34,272 timestamps, no duplicates, no irregular steps |
| Measurement | **average speed, miles per hour** |
| Range of non-zero values | 0.33 – 70.0 mph (70 is a cap: 0.47% of values are exactly 70) |
| Mean / median of non-zero values | 58.46 / 63.22 mph |
| Values equal to 0 | **8.11%**, which we treat as **missing** (see below) |
| Timestamps where every sensor is 0 | 2,148, in 97 separate outage spans (longest 381 steps ≈ 31.75 h, 2012-03-26 08:25 → 03-27 16:05) |
| Zeros outside full-network outages | 1.97% |
| Per-sensor zero share | min 6.27%, median 6.97%, max 20.1% |
| Coordinates | lat 34.043 – 34.222, lon −118.537 – −118.183 (WGS84) |
| Road distances | 295,374 directed sensor-to-sensor driving distances (metres) |

### Interpretation decisions
- **Zero = missing.** A speed of exactly 0 for a 5-minute average on a highway detector does not
  represent stationary traffic. The zeros cluster in whole-network outages and in long per-sensor
  runs, which is how detector or communication failure looks, not real traffic. The DCRNN
  authors also mask zeros as missing in their evaluation. We convert 0 to NaN at the start of
  cleaning and never treat it as a speed.
- **Timezone.** The timestamps are naive. METR-LA has no gap at the 2012-03-11 DST change, so its
  clock convention cannot be confirmed from the data. We keep the timestamps as given and read
  them as local time for hour-of-day features.

## PeMS-BAY (secondary dataset, pipeline only)

| Property | Value |
|----------|-------|
| Sensors | 325 (all with coordinates) |
| Period | 2017-01-01 00:00 → 2017-06-30 23:55 |
| Interval | 5 minutes, 52,116 timestamps; one 65-minute step at 2017-03-12 03:00 (DST spring-forward) |
| Measurement | average speed, mph; non-zero range 3.0 – 85.1, mean 62.62 |
| Values equal to 0 | 0.003% |
| Road distances | 8,358 rows, **no header row** (unlike METR-LA) |

PeMS-BAY has a gap at the DST change, so its timestamps are local time. Regularising to a 5-minute
grid inserts the missing slots as NaN.

## What is **not** in the data
- Traffic volume, vehicle counts, occupancy or lane counts.
- Weather, incidents, events, road works or road attributes such as lanes, speed limits or road class.
- Road geometry: the files give point locations of sensors and driving distances between them.
  There are no road polylines.
- Ground-truth labels for incidents or anomalies.

Calendar features (hour, weekday, US federal holidays) come from the timestamps; they are not
external data. Any congestion level or anomaly label in UrbanFlow is **derived from speed** using
rules documented in `docs/methodology.md`.
