"""FastAPI application entrypoint and factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.health import router as health_router
from backend.app.core.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    resolved = settings or get_settings()

    application = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        description=(
            "Modular monolith backend for conversational SQL analytics (DuckDB) "
            "and hybrid operational document retrieval (Qdrant Local + FastEmbed)."
        ),
    )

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
    return application


app = create_app()
