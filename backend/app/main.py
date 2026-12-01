"""FastAPI application entrypoint and factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.agent.runtime import AgentRuntime
from backend.app.api.chat import router as chat_router
from backend.app.api.deps import AppContainer
from backend.app.api.health import router as health_router
from backend.app.api.sources import router as sources_router
from backend.app.core.config import Settings, get_settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository


def create_app(
    settings: Settings | None = None,
    runtime: AgentRuntime | None = None,
    duck_repo: DuckDBRepository | None = None,
    qdrant_repo: QdrantHybridRepository | None = None,
) -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    resolved = settings or get_settings()
    container = AppContainer(
        settings=resolved,
        runtime=runtime,
        duck_repo=duck_repo,
        qdrant_repo=qdrant_repo,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        container.close()

    application = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        description=(
            "Modular monolith backend for conversational SQL analytics (DuckDB) "
            "and hybrid operational document retrieval (Qdrant Local + FastEmbed)."
        ),
        lifespan=lifespan,
    )
    application.state.container = container

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: resolved

    application.include_router(health_router)
    application.include_router(chat_router)
    application.include_router(sources_router)
    return application


app = create_app()
