"""Agent runtime factory: wires settings, repositories, DeepSeek LLM, and SqliteSaver.

This is the single composition root used by the API layer (F06) and evaluation (F08).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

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

LLMProvider = Literal["deepseek", "openrouter"]


class LLMNotConfiguredError(RuntimeError):
    """Raised when a live LLM provider is requested without its API key."""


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


def build_openrouter_llms(
    settings: Settings, streaming: bool = True
) -> tuple[ChatOpenAI, list[ChatOpenAI]]:
    """Create primary + backup free OpenRouter clients with automatic fallback."""
    if not settings.openrouter_configured:
        raise LLMNotConfiguredError(
            "OPENROUTER_API_KEY belum dikonfigurasi di .env."
        )
    models_list = [m.strip() for m in settings.openrouter_models if m.strip()]
    if not models_list:
        raise LLMNotConfiguredError("Daftar OPENROUTER_MODELS tidak boleh kosong.")

    default_headers = {
        "HTTP-Referer": "http://localhost:3000",
        "X-Title": settings.app_name,
    }
    clients: list[ChatOpenAI] = []
    for idx, model_id in enumerate(models_list):
        extra: dict[str, Any] = {}
        if idx == 0 and len(models_list) > 1:
            # Server-side fallback on OpenRouter plus client-side fallback in graph.py
            extra = {"models": models_list, "route": "fallback"}
        clients.append(
            ChatOpenAI(
                model=model_id,
                api_key=settings.openrouter_api_key,  # type: ignore[arg-type]
                base_url=settings.openrouter_base_url,
                temperature=0,
                streaming=streaming,
                max_retries=1,
                timeout=60,
                default_headers=default_headers,
                extra_body=extra or None,
            )
        )
    return clients[0], clients[1:]


def build_llm_for_provider(
    settings: Settings,
    provider: LLMProvider = "deepseek",
    streaming: bool = True,
) -> tuple[BaseChatModel, list[BaseChatModel]]:
    """Return `(primary_llm, fallback_llms)` for the chosen provider."""
    if provider == "openrouter":
        primary, backups = build_openrouter_llms(settings, streaming=streaming)
        return primary, list(backups)
    return build_deepseek_llm(settings, streaming=streaming), []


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
    fallback_llms: list[BaseChatModel] = field(default_factory=list)
    provider: LLMProvider = "deepseek"
    owns_repositories: bool = True
    owns_checkpointer: bool = True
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
            fallback_llms=self.fallback_llms,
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

    def delete_thread(self, thread_id: str) -> bool:
        """Delete all persisted checkpoints and writes for `thread_id`."""
        try:
            with self.checkpointer.conn:
                cur = self.checkpointer.conn.execute(
                    "DELETE FROM checkpoints WHERE thread_id = ?",
                    (thread_id,),
                )
                self.checkpointer.conn.execute(
                    "DELETE FROM writes WHERE thread_id = ?",
                    (thread_id,),
                )
            return cur.rowcount > 0
        except sqlite3.Error:
            return False

    def close(self) -> None:
        if self._closed:
            return
        if self.owns_repositories:
            self.qdrant_repo.close()
        if self.owns_checkpointer:
            self.checkpointer.conn.close()
        self._closed = True


def create_agent_runtime(
    settings: Settings,
    llm: BaseChatModel | None = None,
    duck_repo: DuckDBRepository | None = None,
    qdrant_repo: QdrantHybridRepository | None = None,
    checkpoint_path: Path | str | None = None,
    provider: LLMProvider = "deepseek",
    fallback_llms: list[BaseChatModel] | None = None,
    checkpointer: SqliteSaver | None = None,
) -> AgentRuntime:
    """Compose the full agent runtime; dependencies are injectable for tests."""
    owns_repositories = duck_repo is None and qdrant_repo is None
    if duck_repo is None or qdrant_repo is None:
        boot_duck, boot_qdrant = bootstrap_repositories(settings)
        duck_repo = duck_repo or boot_duck
        qdrant_repo = qdrant_repo or boot_qdrant

    if llm is not None:
        resolved_llm = llm
        resolved_fallbacks = list(fallback_llms or [])
    else:
        resolved_llm, resolved_fallbacks = build_llm_for_provider(
            settings, provider=provider, streaming=True
        )

    system_prompt = build_system_prompt(
        schema_block=duck_repo.format_schema_for_prompt(),
        docs_block=format_docs_block(qdrant_repo.list_sources()),
    )
    owns_checkpointer = checkpointer is None
    resolved_checkpointer = checkpointer or open_checkpointer(
        checkpoint_path or settings.checkpoint_db_path
    )
    graph = build_agent_graph(
        llm=resolved_llm,
        tools=build_agent_tools(duck_repo, qdrant_repo),
        system_prompt=system_prompt,
        checkpointer=resolved_checkpointer,
        fallback_llms=resolved_fallbacks,
    )
    return AgentRuntime(
        graph=graph,
        llm=resolved_llm,
        duck_repo=duck_repo,
        qdrant_repo=qdrant_repo,
        checkpointer=resolved_checkpointer,
        system_prompt=system_prompt,
        fallback_llms=resolved_fallbacks,
        provider=provider,
        owns_repositories=owns_repositories,
        owns_checkpointer=owns_checkpointer,
    )
