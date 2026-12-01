"""Layer 3 integration tests (F05): multi-turn cross-source investigation.

- Offline (always runs): a recorded multi-step Category C + E investigation
  (SQL drill-down + doc retrieval + chart) replayed through the real graph,
  real DuckDB, real Qdrant hybrid search, and real SqliteSaver memory.
- Live (runs only when DEEPSEEK_API_KEY is configured): the real `deepseek-chat`
  must autonomously combine SQL evidence and document citations.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from backend.app.agent.runtime import build_deepseek_llm, create_agent_runtime
from backend.app.agent.tools import TOOL_GENERATE_CHART, TOOL_QUERY_DATA, TOOL_SEARCH_DOCS
from backend.app.core.config import Settings
from backend.tests.conftest import make_scripted_llm, tool_call

MONTHLY_SQL = (
    "SELECT strftime(tx_date, '%Y-%m') AS month, "
    "ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct "
    "FROM transactions WHERE tx_date >= DATE '2026-10-01' GROUP BY 1 ORDER BY 1"
)
CHANNEL_SQL = (
    "SELECT channel, "
    "ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct "
    "FROM transactions WHERE strftime(tx_date, '%Y-%m') = '2026-11' "
    "GROUP BY channel ORDER BY failure_rate_pct DESC"
)
ERROR_SQL = (
    "SELECT provider, error_code, COUNT(*) AS failed_count FROM transactions "
    "WHERE status = 'FAILED' AND channel = 'Virtual Account' "
    "AND tx_date BETWEEN DATE '2026-11-12' AND DATE '2026-11-26' "
    "GROUP BY provider, error_code ORDER BY failed_count DESC LIMIT 5"
)


def _tool_msgs(messages, name):
    return [m for m in messages if isinstance(m, ToolMessage) and m.name == name]


def test_recorded_category_c_e_investigation_with_follow_up(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    llm = make_scripted_llm(
        [
            # Turn 1 — step 1: compare periods + drill down by channel (parallel calls)
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(TOOL_QUERY_DATA, {"sql_query": MONTHLY_SQL, "analysis_goal": "Okt vs Nov"}, "t1"),
                    tool_call(TOOL_QUERY_DATA, {"sql_query": CHANNEL_SQL, "analysis_goal": "Per channel Nov"}, "t2"),
                ],
            ),
            # step 2: drill into provider/error code and retrieve incident documents
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(TOOL_QUERY_DATA, {"sql_query": ERROR_SQL, "analysis_goal": "Error VA"}, "t3"),
                    tool_call(
                        TOOL_SEARCH_DOCS,
                        {"query": "lonjakan kegagalan BANK_BCA_VA GW_TIMEOUT_504 November 2026", "top_k": 3},
                        "t4",
                    ),
                ],
            ),
            # step 3: chart grounded in SQL rows
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_GENERATE_CHART,
                        {
                            "chart_type": "bar",
                            "title": "Failure rate Okt vs Nov 2026",
                            "x_key": "month",
                            "series": [{"key": "failure_rate_pct", "label": "Failure rate (%)"}],
                            "data": [
                                {"month": "2026-10", "failure_rate_pct": 3.82},
                                {"month": "2026-11", "failure_rate_pct": 7.54},
                            ],
                        },
                        "t5",
                    )
                ],
            ),
            AIMessage(content="Failure rate naik 3,82% -> 7,54% karena insiden INC-2026-1112."),
            # Turn 2 — follow-up on SOP using thread memory
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(TOOL_SEARCH_DOCS, {"query": "prosedur penanganan GW_TIMEOUT_504 Auto-Reversal"}, "t6")
                ],
            ),
            AIMessage(content="Sesuai SOP-OPS-014 Bagian 3.2, lakukan Auto-Reversal maks 1x24 jam."),
        ]
    )
    runtime = create_agent_runtime(
        Settings(DEEPSEEK_API_KEY=""),
        llm=llm,
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=tmp_path / "ckpt.sqlite",
    )
    try:
        state = runtime.invoke_turn(
            "Mengapa tingkat kegagalan transaksi meningkat dibandingkan bulan sebelumnya?", "inv-1"
        )
        msgs = state["messages"]

        sql_msgs = _tool_msgs(msgs, TOOL_QUERY_DATA)
        assert len(sql_msgs) == 3 and all(m.artifact["ok"] for m in sql_msgs)
        monthly = {r["month"]: r["failure_rate_pct"] for r in sql_msgs[0].artifact["rows"]}
        assert monthly == {"2026-10": 3.82, "2026-11": 7.54}
        by_channel = sql_msgs[1].artifact["rows"]
        assert by_channel[0]["channel"] == "Virtual Account"
        assert by_channel[0]["failure_rate_pct"] == 17.01
        top_error = sql_msgs[2].artifact["rows"][0]
        assert (top_error["provider"], top_error["error_code"]) == ("BANK_BCA_VA", "GW_TIMEOUT_504")

        doc_msgs = _tool_msgs(msgs, TOOL_SEARCH_DOCS)
        cited = {c["source_file"] for c in doc_msgs[0].artifact["citations"]}
        assert "Laporan_Insiden_Operasional_Gateway.txt" in cited

        chart_msgs = _tool_msgs(msgs, TOOL_GENERATE_CHART)
        assert chart_msgs[0].artifact["ok"] is True
        assert chart_msgs[0].artifact["chart"]["chart_type"] == "bar"

        assert isinstance(msgs[-1], AIMessage) and "INC-2026-1112" in str(msgs[-1].content)

        # Follow-up turn on the same thread sees prior evidence in its prompt
        prompts_before = len(llm.received)
        state2 = runtime.invoke_turn("Lalu bagaimana SOP penanganannya?", "inv-1")
        follow_prompt = llm.received[prompts_before]
        assert any(
            isinstance(m, HumanMessage) and "Mengapa tingkat kegagalan" in str(m.content)
            for m in follow_prompt
        )
        assert any(isinstance(m, ToolMessage) and "17.01" in str(m.content) for m in follow_prompt)
        sop_citations = _tool_msgs(state2["messages"], TOOL_SEARCH_DOCS)[-1].artifact["citations"]
        assert any(c["source_file"] == "SOP_Penanganan_Transaksi_Gagal.pdf" for c in sop_citations)
        assert "SOP-OPS-014" in str(state2["messages"][-1].content)
    finally:
        runtime.close()


_LIVE_SETTINGS = Settings()


@pytest.mark.skipif(
    not _LIVE_SETTINGS.llm_configured or os.getenv("SKIP_LIVE_LLM") == "1",
    reason="DEEPSEEK_API_KEY not configured (offline CI) or SKIP_LIVE_LLM=1",
)
def test_live_deepseek_cross_source_investigation(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    runtime = create_agent_runtime(
        _LIVE_SETTINGS,
        llm=build_deepseek_llm(_LIVE_SETTINGS, streaming=False),
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=tmp_path / "live_ckpt.sqlite",
    )
    try:
        state = runtime.invoke_turn(
            "Mengapa tingkat kegagalan transaksi bulan November 2026 meningkat dibanding Oktober 2026? "
            "Jelaskan penyebabnya berdasarkan data dan dokumen insiden.",
            "live-1",
        )
        msgs = state["messages"]
        sql_ok = [m for m in _tool_msgs(msgs, TOOL_QUERY_DATA) if m.artifact.get("ok")]
        docs = _tool_msgs(msgs, TOOL_SEARCH_DOCS)
        assert sql_ok, "Agent must ground metrics in at least one successful SQL query"
        assert docs, "Agent must consult operational documents for root cause"
        final = msgs[-1]
        assert isinstance(final, AIMessage) and not final.tool_calls
        answer = str(final.content)
        assert len(answer) > 80
        assert any(k in answer for k in ("Virtual Account", "BANK_BCA_VA", "GW_TIMEOUT_504"))
    finally:
        runtime.close()
