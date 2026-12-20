"""API settings from environment variables (prefix URBANFLOW_), see .env.example."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="URBANFLOW_", env_file=".env", extra="ignore")

    dataset: str = "metr-la"
    data_dir: Path = ROOT / "data"
    artifacts_dir: Path = ROOT / "artifacts"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]
    serve_models: list[str] = ["persistence", "moving_average", "historical_average", "linear", "xgboost"]
