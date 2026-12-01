"""Dependency container managing lazy repositories and AgentRuntime lifecycle."""

from __future__ import annotations

from fastapi import Request

from backend.app.agent.runtime import (
    AgentRuntime,
    bootstrap_repositories,
    create_agent_runtime,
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
        self._runtime = runtime
        self._duck_repo = duck_repo or (runtime.duck_repo if runtime is not None else None)
        self._qdrant_repo = qdrant_repo or (runtime.qdrant_repo if runtime is not None else None)
        self._owns_repositories = runtime is None and duck_repo is None and qdrant_repo is None
        self._owns_runtime = runtime is None

    def get_repositories(self) -> tuple[DuckDBRepository, QdrantHybridRepository]:
        """Lazily initialize or return the DuckDB and Qdrant repositories."""
        if self._duck_repo is None or self._qdrant_repo is None:
            boot_duck, boot_qdrant = bootstrap_repositories(self.settings)
            self._duck_repo = self._duck_repo or boot_duck
            self._qdrant_repo = self._qdrant_repo or boot_qdrant
        return self._duck_repo, self._qdrant_repo

    def get_runtime(self) -> AgentRuntime:
        """Lazily initialize or return the LangGraph AgentRuntime."""
        if self._runtime is None:
            duck_repo, qdrant_repo = self.get_repositories()
            self._runtime = create_agent_runtime(
                settings=self.settings,
                duck_repo=duck_repo,
                qdrant_repo=qdrant_repo,
            )
            self._owns_runtime = True
        return self._runtime

    def refresh_agent_if_ready(self) -> None:
        """Refresh the compiled agent prompt when new data/documents are uploaded."""
        if self._runtime is not None:
            self._runtime.refresh_prompt()

    def close(self) -> None:
        """Close owned runtime and storage resources on application shutdown."""
        if self._runtime is not None and self._owns_runtime:
            self._runtime.close()
        elif self._qdrant_repo is not None and self._owns_repositories:
            self._qdrant_repo.close()


def get_container(request: Request) -> AppContainer:
    """FastAPI dependency returning the application's `AppContainer`."""
    return request.app.state.container
