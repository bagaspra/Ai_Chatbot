"""Unit and runtime tests for FastAPI configuration and /api/health endpoint."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


def test_health_endpoint_default_offline_readiness(tmp_path: Path) -> None:
    """GET /api/health returns 200 OK without network calls or configured API key."""
    settings = Settings(
        APP_NAME="Test Analytics Service",
        APP_VERSION="0.1.0",
        ENVIRONMENT="test",
        DEEPSEEK_API_KEY="",
        DATA_DIR=tmp_path,
        DUCKDB_PATH=tmp_path / "analytics.duckdb",
        QDRANT_PATH=tmp_path / "qdrant_storage",
    )
    client = TestClient(create_app(settings=settings))

    response = client.get("/api/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "Test Analytics Service"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "test"
    assert payload["llm_provider"] == "deepseek"
    assert payload["llm_model"] == "deepseek-chat"
    assert payload["llm_configured"] is False
    assert payload["storage"]["duckdb_initialized"] is False
    assert payload["storage"]["qdrant_initialized"] is False


def test_health_detects_configured_deepseek_key_and_storage(tmp_path: Path) -> None:
    """Health payload reflects configured LLM key (ignoring placeholder) and initialized stores."""
    duckdb_file = tmp_path / "analytics.duckdb"
    duckdb_file.write_bytes(b"")
    qdrant_dir = tmp_path / "qdrant_storage"
    qdrant_dir.mkdir(parents=True)

    placeholder_settings = Settings(DEEPSEEK_API_KEY="your_deepseek_api_key_here")
    assert placeholder_settings.llm_configured is False

    real_settings = Settings(
        DEEPSEEK_API_KEY="sk-live-test-token",
        DATA_DIR=tmp_path,
        DUCKDB_PATH=duckdb_file,
        QDRANT_PATH=qdrant_dir,
    )
    client = TestClient(create_app(settings=real_settings))
    payload = client.get("/api/health").json()

    assert payload["llm_configured"] is True
    assert payload["storage"]["duckdb_initialized"] is True
    assert payload["storage"]["qdrant_initialized"] is True


def test_cors_preflight_allows_nextjs_origin() -> None:
    """CORS middleware permits configured Next.js localhost origin."""
    settings = Settings(BACKEND_CORS_ORIGINS=["http://localhost:3000"])
    client = TestClient(create_app(settings=settings))

    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
