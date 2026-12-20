import json

import pytest

GET_ROUTES = [
    "/api/health", "/api/overview", "/api/sensors", "/api/sensors/s1",
    "/api/traffic/history?sensor_id=s1&start=2012-03-18T00:00:00&end=2012-03-19T00:00:00&resample=15min",
    "/api/traffic/analytics", "/api/traffic/congestion", "/api/traffic/congestion?timestamp=2012-03-18T08:00:00",
    "/api/forecast/s1?horizon_minutes=30", "/api/anomalies", "/api/anomalies?category=traffic&limit=5",
    "/api/anomalies/summary", "/api/models/performance",
    "/api/models/performance/predictions?sensor_id=s1&horizon_minutes=15",
    "/api/models/explainability?horizon_minutes=30",
]


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["dataset"] == "toy" and body["artifacts_loaded"] is True
    assert body["data_period"]["start"].startswith("2012-03-01")


@pytest.mark.parametrize("route", GET_ROUTES)
def test_every_route_200(client, route):
    r = client.get(route)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("route", GET_ROUTES)
def test_no_nan_in_any_endpoint(client, route):
    text = client.get(route).text
    assert "NaN" not in text and "Infinity" not in text
    json.loads(text)


def test_unknown_sensor_404(client):
    assert client.get("/api/sensors/999999").status_code == 404
    assert client.get("/api/forecast/999999?horizon_minutes=15").status_code == 404
    r = client.post("/api/forecast", json={"sensor_id": "999999", "horizon_minutes": 15})
    assert r.status_code == 404


def test_numeric_looking_sensor_id_is_string(client):
    r = client.post("/api/forecast", json={"sensor_id": 1, "horizon_minutes": 15})
    assert r.status_code == 422  # ids are strings; numbers are not silently coerced


def test_invalid_horizon_422(client):
    assert client.get("/api/forecast/s1?horizon_minutes=45").status_code == 422
    assert client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 45}).status_code == 422


def test_history_window_too_long_422(client):
    r = client.get("/api/traffic/history?sensor_id=s1&start=2012-03-01T00:00:00&end=2012-03-20T00:00:00")
    assert r.status_code == 422


def test_forecast_post(client):
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 30,
                                           "as_of": "2012-03-18T08:00:00", "models": ["xgboost", "persistence"]})
    assert r.status_code == 200
    b = r.json()
    assert set(b["predictions"]) == {"xgboost", "persistence"} and b["actual"] is not None
    assert b["target_time"].startswith("2012-03-18T08:30")


def test_forecast_during_outage_returns_422(client):
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 15, "as_of": "2012-03-20T11:30:00"})
    assert r.status_code == 422
    assert "no observation" in r.json()["detail"]


def test_forecast_outside_period_422(client):
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 15, "as_of": "2013-01-01T00:00:00"})
    assert r.status_code == 422


def test_forecast_unknown_model_404(client):
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 15, "models": ["magic"]})
    assert r.status_code == 404


def test_forecast_at_dataset_end_has_null_actual(client):
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 60, "as_of": "2012-03-21T23:55:00"})
    assert r.status_code == 200 and r.json()["actual"] is None


def test_openapi_lists_all_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ["/api/health", "/api/overview", "/api/sensors", "/api/sensors/{sensor_id}", "/api/traffic/history",
              "/api/traffic/analytics", "/api/traffic/congestion", "/api/forecast", "/api/forecast/{sensor_id}",
              "/api/anomalies", "/api/models/performance", "/api/models/explainability"]:
        assert p in paths


def test_store_loaded_once(client, monkeypatch):
    from backend.app.services import store as store_mod

    calls = []
    monkeypatch.setattr(store_mod.ArtifactStore, "load", classmethod(lambda cls, s: calls.append(1)))
    client.get("/api/overview")
    client.get("/api/sensors")
    assert calls == []


def test_overview_content(client):
    b = client.get("/api/overview").json()
    assert b["n_sensors"] == 6 and b["label"].startswith("Latest recorded")
    assert set(b["congestion_distribution"]) == {"Free flow", "Moderate", "Heavy", "Severe", "No data"}
    assert len(b["trend_24h"]) > 0


def test_timespace_matrix(client):
    r = client.get("/api/traffic/timespace?hours=12")
    assert r.status_code == 200
    b = r.json()
    assert len(b["ratio"]) == len(b["sensors"]) == 6
    assert all(len(row) == len(b["timestamps"]) for row in b["ratio"])
    assert len(b["timestamps"]) == 12 * 4  # 15-minute columns
    assert sorted(s["sensor_id"] for s in b["sensors"]) == [f"s{i}" for i in range(6)]
    assert "NaN" not in r.text


def test_timespace_too_long_422(client):
    assert client.get("/api/traffic/timespace?hours=200").status_code == 422


@pytest.mark.parametrize("route", [
    "/api/traffic/history?sensor_id=s1&start=2012-03-18T00:00:00Z&end=2012-03-19T00:00:00Z",
    "/api/traffic/history?sensor_id=s1&start=2012-03-18T00:00:00%2B02:00&end=2012-03-19T00:00:00%2B02:00",
    "/api/traffic/timespace?end=2012-03-19T00:00:00Z&hours=6",
    "/api/traffic/congestion?timestamp=2012-03-18T16:00:00Z",
    "/api/anomalies?start=2012-03-10T00:00:00Z&end=2012-03-20T00:00:00Z",
    "/api/models/performance/predictions?sensor_id=s1&horizon_minutes=15&start=2012-03-19T00:00:00Z",
])
def test_timezone_aware_timestamps_accepted(client, route):
    assert client.get(route).status_code == 200


def test_timezone_aware_as_of_converted_to_local_time(client):
    # 15:00 UTC on 18 March 2012 is 08:00 Pacific Daylight Time (DST began 11 March)
    r = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 15, "as_of": "2012-03-18T15:00:00Z"})
    assert r.status_code == 200
    assert r.json()["as_of"] == "2012-03-18T08:00:00"


def test_forecast_response_includes_origin_split(client):
    b = client.post("/api/forecast", json={"sensor_id": "s1", "horizon_minutes": 15, "as_of": "2012-03-03T10:00:00"}).json()
    assert b["origin_split"] == "train"
