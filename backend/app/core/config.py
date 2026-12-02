"""Application settings managed via pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for the modular monolith backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Neural Operational Analytics Chatbot", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    environment: str = Field(default="development", alias="ENVIRONMENT")

    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_BASE_URL")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")

    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL"
    )
    openrouter_models: list[str] = Field(
        default=[
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "nvidia/nemotron-3.5-super-vl:free",
            "nvidia/nemotron-3.5-lightning:free",
        ],
        alias="OPENROUTER_MODELS",
    )

    backend_cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"],
        alias="BACKEND_CORS_ORIGINS",
    )

    data_dir: Path = Field(default=Path("data"), alias="DATA_DIR")
    duckdb_path: Path = Field(default=Path("data/analytics.duckdb"), alias="DUCKDB_PATH")
    qdrant_path: Path = Field(default=Path("data/qdrant_storage"), alias="QDRANT_PATH")
    checkpoint_db_path: Path = Field(
        default=Path("data/checkpoints.sqlite"),
        alias="CHECKPOINT_DB_PATH",
    )

    @property
    def llm_configured(self) -> bool:
        """Return True when a non-placeholder DeepSeek API key is present."""
        cleaned = self.deepseek_api_key.strip()
        return bool(cleaned and cleaned != "your_deepseek_api_key_here")

    @property
    def openrouter_configured(self) -> bool:
        """Return True when a non-placeholder OpenRouter API key is present."""
        cleaned = self.openrouter_api_key.strip()
        return bool(cleaned and cleaned != "your_openrouter_api_key_here")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
