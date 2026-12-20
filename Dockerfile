# syntax=docker/dockerfile:1
# Python image for the API (target: api) and the data-science pipeline (target: pipeline).
FROM python:3.13-slim AS base
ENV URBANFLOW_DATA_DIR=/app/data URBANFLOW_ARTIFACTS_DIR=/app/artifacts PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY pyproject.toml ./
COPY ml ./ml
COPY backend ./backend
RUN pip install -e . && pip install "fastapi>=0.115" "uvicorn[standard]>=0.30" "pydantic-settings>=2.3"

FROM base AS pipeline
RUN pip install -e ".[ts,notebooks]"
COPY scripts ./scripts
COPY docs ./docs
ENTRYPOINT ["python", "scripts/run_pipeline.py"]
CMD ["--dataset", "metr-la"]

FROM base AS api
RUN useradd --create-home --uid 1000 urbanflow
USER urbanflow
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD python -c "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://localhost:8000/api/health').status != 200)"
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
