"""Shared pytest fixtures for agent tests (F05): seeded repositories + scripted LLM."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository

RAW_CSV = Path("data/raw/transactions.csv")
DOCS_DIR = Path("data/raw/docs")


class ScriptedChatModel(BaseChatModel):
    """Deterministic chat model replaying pre-recorded AIMessages (offline CI).

    Records every prompt it receives so tests can assert on context/memory.
    """

    responses: list[AIMessage]
    received: list[list[BaseMessage]] = []
    bound_tool_names: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-chat-model"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> ScriptedChatModel:  # type: ignore[override]
        self.bound_tool_names = [getattr(t, "name", str(t)) for t in tools]
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.received.append(list(messages))
        if not self.responses:
            raise AssertionError("ScriptedChatModel ran out of scripted responses.")
        message = self.responses.pop(0)
        return ChatResult(generations=[ChatGeneration(message=message)])


def make_scripted_llm(responses: list[AIMessage]) -> ScriptedChatModel:
    return ScriptedChatModel(responses=list(responses), received=[], bound_tool_names=[])


def tool_call(name: str, args: dict[str, Any], call_id: str) -> dict[str, Any]:
    return {"name": name, "args": args, "id": call_id, "type": "tool_call"}


@pytest.fixture(scope="session")
def seeded_duck_repo(tmp_path_factory: pytest.TempPathFactory) -> DuckDBRepository:
    db_dir = tmp_path_factory.mktemp("agent_duckdb")
    repo = DuckDBRepository(db_dir / "analytics.duckdb")
    assert repo.ingest_csv(RAW_CSV, table_name="transactions") == 15_200
    return repo


@pytest.fixture(scope="session")
def seeded_qdrant_repo() -> Iterator[QdrantHybridRepository]:
    repo = QdrantHybridRepository(storage_path=None)
    repo.ingest_directory(DOCS_DIR)
    yield repo
    repo.close()
