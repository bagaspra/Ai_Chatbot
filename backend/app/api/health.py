"""Service health and readiness endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.core.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["health"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


class StorageReadiness(BaseModel):
    """Configured paths and existence flags for embedded local stores."""

    data_dir: str
    duckdb_path: str
    duckdb_initialized: bool
    qdrant_path: str
    qdrant_initialized: bool


class HealthResponse(BaseModel):
    """Structured readiness response for /api/health."""

    status: str
    service: str
    version: str
    environment: str
    llm_provider: str
    llm_model: str
    llm_configured: bool
    openrouter_configured: bool = False
    openrouter_models: list[str] = []
    storage: StorageReadiness


@router.get("/health", response_model=HealthResponse)
async def get_health(settings: SettingsDep) -> HealthResponse:
    """Return service health and configuration readiness without external network calls."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        llm_provider="deepseek",
        llm_model=settings.deepseek_model,
        llm_configured=settings.llm_configured,
        openrouter_configured=settings.openrouter_configured,
        openrouter_models=list(settings.openrouter_models),
        storage=StorageReadiness(
            data_dir=settings.data_dir.as_posix(),
            duckdb_path=settings.duckdb_path.as_posix(),
            duckdb_initialized=settings.duckdb_path.exists(),
            qdrant_path=settings.qdrant_path.as_posix(),
            qdrant_initialized=settings.qdrant_path.exists(),
        ),
    )
