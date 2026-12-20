from __future__ import annotations

from fastapi import HTTPException, Request

from backend.app.services.store import ArtifactStore


def get_store(request: Request) -> ArtifactStore:
    store = getattr(request.app.state, "store", None)
    if store is None:
        missing = getattr(request.app.state, "missing", [])
        raise HTTPException(503, detail={"message": "artifacts not loaded; run scripts/run_pipeline.py", "missing": missing})
    return store


def require_sensor(store: ArtifactStore, sensor_id: str) -> None:
    if not store.has_sensor(sensor_id):
        raise HTTPException(404, detail=f"unknown sensor '{sensor_id}'")
