"""Dependency container managing lazy repositories and per-provider AgentRuntimes."""

from __future__ import annotations

from fastapi import Request
from langgraph.checkpoint.sqlite import SqliteSaver

from backend.app.agent.runtime import (
    AgentRuntime,
    LLMProvider,
    bootstrap_repositories,
    create_agent_runtime,
    open_checkpointer,
)
from backend.app.core.config import Settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository


class AppContainer:
    """Application-scoped container decoupling FastAPI routes from storage internals."""

    def __init__(
        self,
        settings: Settings,
        runtime: AgentRuntime | None = None,
        duck_repo: DuckDBRepository | None = None,
        qdrant_repo: QdrantHybridRepository | None = None,
    ) -> None:
        self.settings = settings
        self._injected_runtime = runtime
        self._runtimes_by_provider: dict[str, AgentRuntime] = {}
        self._shared_checkpointer: SqliteSaver | None = None
        self._duck_repo = duck_repo or (runtime.duck_repo if runtime is not None else None)
        self._qdrant_repo = qdrant_repo or (runtime.qdrant_repo if runtime is not None else None)
        self._owns_repositories = runtime is None and duck_repo is None and qdrant_repo is None

    def get_repositories(self) -> tuple[DuckDBRepository, QdrantHybridRepository]:
        """Lazily initialize or return the DuckDB and Qdrant repositories."""
        if self._duck_repo is None or self._qdrant_repo is None:
            boot_duck, boot_qdrant = bootstrap_repositories(self.settings)
            self._duck_repo = self._duck_repo or boot_duck
            self._qdrant_repo = self._qdrant_repo or boot_qdrant
        return self._duck_repo, self._qdrant_repo

    def _resolve_provider(self, provider: LLMProvider | None) -> LLMProvider:
        if provider is not None:
            return provider
        if self.settings.llm_configured:
            return "deepseek"
        if self.settings.openrouter_configured:
            return "openrouter"
        return "deepseek"

    def get_runtime(self, provider: LLMProvider | None = None) -> AgentRuntime:
        """Lazily initialize or return the LangGraph AgentRuntime for `provider`."""
        if self._injected_runtime is not None:
            return self._injected_runtime

        resolved_provider = self._resolve_provider(provider)
        if resolved_provider not in self._runtimes_by_provider:
            duck_repo, qdrant_repo = self.get_repositories()
            if self._shared_checkpointer is None:
                self._shared_checkpointer = open_checkpointer(self.settings.checkpoint_db_path)
            self._runtimes_by_provider[resolved_provider] = create_agent_runtime(
                settings=self.settings,
                duck_repo=duck_repo,
                qdrant_repo=qdrant_repo,
                provider=resolved_provider,
                checkpointer=self._shared_checkpointer,
            )
        return self._runtimes_by_provider[resolved_provider]

    def refresh_agent_if_ready(self) -> None:
        """Refresh compiled agent prompts when new data/documents are uploaded."""
        if self._injected_runtime is not None:
            self._injected_runtime.refresh_prompt()
        for rt in self._runtimes_by_provider.values():
            rt.refresh_prompt()

    def close(self) -> None:
        """Close owned runtime and storage resources on application shutdown."""
        if self._shared_checkpointer is not None:
            self._shared_checkpointer.conn.close()
            self._shared_checkpointer = None
        if self._qdrant_repo is not None and self._owns_repositories:
            self._qdrant_repo.close()


def get_container(request: Request) -> AppContainer:
    """FastAPI dependency returning the application's `AppContainer`."""
    return request.app.state.container
