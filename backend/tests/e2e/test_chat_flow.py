"""Layer 3 E2E backend smoke test (F06): HTTP POST /api/chat/stream -> LangGraph -> DuckDB/Qdrant -> SSE."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from backend.app.agent.runtime import create_agent_runtime
from backend.app.agent.tools import TOOL_GENERATE_CHART, TOOL_QUERY_DATA, TOOL_SEARCH_DOCS
from backend.app.core.config import Settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository
from backend.app.main import create_app
from backend.tests.conftest import make_scripted_llm, tool_call
from backend.tests.test_api_sse import parse_sse_events

RAW_CSV = Path("data/raw/transactions.csv")
DOCS_DIR = Path("data/raw/docs")

CHANNEL_NOV_SQL = (
    "SELECT channel, "
    "ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct "
    "FROM transactions WHERE strftime(tx_date, '%Y-%m') = '2026-11' "
    "GROUP BY channel ORDER BY failure_rate_pct DESC"
)


def test_e2e_chat_stream_follow_up_and_live_source_refresh(tmp_path: Path) -> None:
    """Verify full HTTP -> LangGraph -> DuckDB + Qdrant -> SSE -> Thread History -> Upload refresh."""
    duck_repo = DuckDBRepository(tmp_path / "analytics.duckdb")
    duck_repo.ingest_csv(RAW_CSV, table_name="transactions")

    qdrant_repo = QdrantHybridRepository(storage_path=None)
    qdrant_repo.ingest_directory(DOCS_DIR)

    llm = make_scripted_llm(
        [
            # Turn 1: SQL + Incident doc + Chart
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_QUERY_DATA,
                        {"sql_query": CHANNEL_NOV_SQL, "analysis_goal": "Failure rate per kanal Nov"},
                        "e1",
                    ),
                    tool_call(
                        TOOL_SEARCH_DOCS,
                        {"query": "penyebab lonjakan BANK_BCA_VA November 2026", "top_k": 3},
                        "e2",
                    ),
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_GENERATE_CHART,
                        {
                            "chart_type": "bar",
                            "title": "Failure Rate per Kanal (Nov 2026)",
                            "x_key": "channel",
                            "series": [{"key": "failure_rate_pct", "label": "Failure Rate (%)"}],
                            "data": [
                                {"channel": "Virtual Account", "failure_rate_pct": 17.01},
                                {"channel": "Credit Card", "failure_rate_pct": 4.2},
                            ],
                        },
                        "e3",
                    )
                ],
            ),
            AIMessage(
                content=(
                    "Pada November 2026, kanal Virtual Account mencatat failure rate tertinggi "
                    "(17,01%) akibat insiden INC-2026-1112 pada BANK_BCA_VA."
                )
            ),
            # Turn 2: Follow-up SOP question on the same thread
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_SEARCH_DOCS,
                        {"query": "SOP penanganan GW_TIMEOUT_504 Auto-Reversal", "top_k": 2},
                        "e4",
                    )
                ],
            ),
            AIMessage(
                content=(
                    "Sesuai SOP-OPS-014 Bagian 3.2, lakukan rekonsiliasi T+0 dan jalankan "
                    "Auto-Reversal dengan SLA maksimal 1x24 jam."
                )
            ),
        ]
    )

    settings = Settings(DEEPSEEK_API_KEY="", DATA_DIR=tmp_path)
    runtime = create_agent_runtime(
        settings=settings,
        llm=llm,
        duck_repo=duck_repo,
        qdrant_repo=qdrant_repo,
        checkpoint_path=tmp_path / "ckpt.sqlite",
    )

    try:
        app = create_app(settings=settings, runtime=runtime)
        with TestClient(app) as client:
            # Turn 1
            r1 = client.post(
                "/api/chat/stream",
                json={
                    "message": "Kanal apa yang failure rate-nya tertinggi di November 2026 dan mengapa?",
                    "thread_id": "e2e-thread",
                },
            )
            assert r1.status_code == 200
            ev1 = parse_sse_events(r1.text)
            assert any(
                name == "sql_trace" and data["rows"][0]["channel"] == "Virtual Account"
                for name, data in ev1
            )
            assert any(
                name == "doc_citation"
                and any(
                    c["source_file"] == "Laporan_Insiden_Operasional_Gateway.txt"
                    for c in data["citations"]
                )
                for name, data in ev1
            )
            assert any(name == "chart" and data["chart_type"] == "bar" for name, data in ev1)
            assert ev1[-1][0] == "done"

            # Turn 2 (same thread)
            r2 = client.post(
                "/api/chat/stream",
                json={"message": "Bagaimana SOP penanganannya?", "thread_id": "e2e-thread"},
            )
            assert r2.status_code == 200
            ev2 = parse_sse_events(r2.text)
            assert any(
                name == "doc_citation"
                and any(
                    c["source_file"] == "SOP_Penanganan_Transaksi_Gagal.pdf"
                    for c in data["citations"]
                )
                for name, data in ev2
            )
            assert ev2[-1][0] == "done"

            # Persisted thread history contains both turns + full evidence
            hist = client.get("/api/threads/e2e-thread").json()
            assert len(hist["messages"]) == 4
            assert hist["messages"][1]["sql_traces"][0]["rows"][0]["failure_rate_pct"] == 17.01
            assert hist["messages"][3]["doc_citations"][0]["citations"][0]["source_file"]

            # Uploading a new CSV refreshes the live agent's schema prompt
            up = client.post(
                "/api/sources/upload",
                files={"file": ("sla_overrides.csv", b"channel,target\nQRIS,97.5\n", "text/csv")},
            )
            assert up.status_code == 200
            assert "sla_overrides" in runtime.system_prompt
    finally:
        runtime.close()
        qdrant_repo.close()
