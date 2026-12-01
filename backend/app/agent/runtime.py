"""Agent runtime factory: wires settings, repositories, DeepSeek LLM, and SqliteSaver.

This is the single composition root used by the API layer (F06) and evaluation (F08).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.state import CompiledStateGraph

from backend.app.agent.graph import build_agent_graph, thread_config
from backend.app.agent.prompts import build_system_prompt, format_docs_block
from backend.app.agent.tools import build_agent_tools
from backend.app.core.config import Settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository


class LLMNotConfiguredError(RuntimeError):
    """Raised when a live DeepSeek LLM is requested without DEEPSEEK_API_KEY."""


def build_deepseek_llm(settings: Settings, streaming: bool = True) -> ChatOpenAI:
    """Create the DeepSeek `deepseek-chat` client via its OpenAI-compatible API."""
    if not settings.llm_configured:
        raise LLMNotConfiguredError(
            "DEEPSEEK_API_KEY belum dikonfigurasi. Salin .env.example ke .env dan isi API key."
        )
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,  # type: ignore[arg-type]
        base_url=settings.deepseek_base_url,
        temperature=0,
        streaming=streaming,
        max_retries=2,
        timeout=60,
    )


def bootstrap_repositories(
    settings: Settings,
) -> tuple[DuckDBRepository, QdrantHybridRepository]:
    """Open repositories, ingesting seeded raw data on first run (idempotent)."""
    raw_dir = Path(settings.data_dir) / "raw"

    duck_repo = DuckDBRepository(Path(settings.duckdb_path))
    if not Path(settings.duckdb_path).exists() or not duck_repo.list_tables():
        duck_repo.ingest_directory(raw_dir)

    qdrant_repo = QdrantHybridRepository(storage_path=Path(settings.qdrant_path))
    if qdrant_repo.count_chunks() == 0 and (raw_dir / "docs").is_dir():
        qdrant_repo.ingest_directory(raw_dir / "docs")

    return duck_repo, qdrant_repo


def open_checkpointer(db_path: Path | str) -> SqliteSaver:
    """Open a thread-safe SqliteSaver for multi-turn conversation memory."""
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path_str, check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver


@dataclass
class AgentRuntime:
    """Bundle of the compiled graph and the resources it owns."""

    graph: CompiledStateGraph
    llm: BaseChatModel
    duck_repo: DuckDBRepository
    qdrant_repo: QdrantHybridRepository
    checkpointer: SqliteSaver
    system_prompt: str
    owns_repositories: bool = True
    _closed: bool = field(default=False, repr=False)

    def invoke_turn(self, message: str, thread_id: str) -> dict[str, Any]:
        """Run one blocking user turn and return the final graph state."""
        return self.graph.invoke(
            {"messages": [HumanMessage(content=message)]},
            config=thread_config(thread_id),
        )

    def refresh_prompt(self) -> str:
        """Rebuild the schema/document-grounded system prompt and graph after source uploads."""
        self.system_prompt = build_system_prompt(
            schema_block=self.duck_repo.format_schema_for_prompt(),
            docs_block=format_docs_block(self.qdrant_repo.list_sources()),
        )
        self.graph = build_agent_graph(
            llm=self.llm,
            tools=build_agent_tools(self.duck_repo, self.qdrant_repo),
            system_prompt=self.system_prompt,
            checkpointer=self.checkpointer,
        )
        return self.system_prompt

    def list_thread_ids(self, limit: int = 50) -> list[str]:
        """Return distinct persisted thread IDs ordered by most recent checkpoint."""
        try:
            cursor = self.checkpointer.conn.execute(
                "SELECT thread_id FROM checkpoints GROUP BY thread_id "
                "ORDER BY MAX(checkpoint_id) DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            )
            return [str(row[0]) for row in cursor.fetchall()]
        except sqlite3.Error:
            return []

    def close(self) -> None:
        if self._closed:
            return
        if self.owns_repositories:
            self.qdrant_repo.close()
        self.checkpointer.conn.close()
        self._closed = True


def create_agent_runtime(
    settings: Settings,
    llm: BaseChatModel | None = None,
    duck_repo: DuckDBRepository | None = None,
    qdrant_repo: QdrantHybridRepository | None = None,
    checkpoint_path: Path | str | None = None,
) -> AgentRuntime:
    """Compose the full agent runtime; dependencies are injectable for tests."""
    owns_repositories = duck_repo is None and qdrant_repo is None
    if duck_repo is None or qdrant_repo is None:
        boot_duck, boot_qdrant = bootstrap_repositories(settings)
        duck_repo = duck_repo or boot_duck
        qdrant_repo = qdrant_repo or boot_qdrant

    resolved_llm = llm or build_deepseek_llm(settings)
    system_prompt = build_system_prompt(
        schema_block=duck_repo.format_schema_for_prompt(),
        docs_block=format_docs_block(qdrant_repo.list_sources()),
    )
    checkpointer = open_checkpointer(checkpoint_path or settings.checkpoint_db_path)
    graph = build_agent_graph(
        llm=resolved_llm,
        tools=build_agent_tools(duck_repo, qdrant_repo),
        system_prompt=system_prompt,
        checkpointer=checkpointer,
    )
    return AgentRuntime(
        graph=graph,
        llm=resolved_llm,
        duck_repo=duck_repo,
        qdrant_repo=qdrant_repo,
        checkpointer=checkpointer,
        system_prompt=system_prompt,
        owns_repositories=owns_repositories,
    )
