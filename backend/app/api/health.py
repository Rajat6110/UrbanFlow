from fastapi import APIRouter, Request

from backend.app.schemas.models import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, summary="Service and artifact status")
def health(request: Request) -> Health:
    s = request.app.state
    store = getattr(s, "store", None)
    if store is None:
        return Health(status="degraded", dataset=s.settings.dataset, artifacts_loaded=False,
                      missing_artifacts=getattr(s, "missing", []))
    return Health(status="ok", dataset=store.dataset, artifacts_loaded=True,
                  data_period={"start": store.speeds.index[0].isoformat(), "end": store.speeds.index[-1].isoformat()},
                  latest_recorded=store.latest_timestamp.isoformat(),
                  models=sorted({m for m, _ in store.models}))
