"""UrbanFlow API. Run: uvicorn backend.app.main:app --reload"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api import anomalies, forecast, health, models_perf, overview, sensors, traffic
from backend.app.core.config import Settings
from backend.app.services.store import ArtifactsMissingError, ArtifactStore

log = logging.getLogger("urbanflow")

DESCRIPTION = """
Traffic-speed analytics and short-term forecasts for the **METR-LA** loop-detector network
(Los Angeles, Mar–Jun 2012). The data are **historical**: "latest" means the latest *recorded*
conditions, not live traffic. All values are sensor-level observations in mph.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        try:
            app.state.store = ArtifactStore.load(settings)
            app.state.missing = []
        except ArtifactsMissingError as e:
            log.error(str(e))
            app.state.store, app.state.missing = None, e.missing
        yield

    app = FastAPI(title="UrbanFlow API", version="1.0.0", description=DESCRIPTION, lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"], allow_headers=["*"])
    for r in (health, overview, sensors, traffic, forecast, anomalies, models_perf):
        app.include_router(r.router, prefix="/api")
    return app


app = create_app()
