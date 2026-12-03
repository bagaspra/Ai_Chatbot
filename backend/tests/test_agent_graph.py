"""Layer 2 tests (F05): graph state transitions, tool schemas, SQL retry cap, memory.

All tests are deterministic and offline: the LLM is a ScriptedChatModel replaying
recorded tool-calling turns, while tools hit the real seeded DuckDB/Qdrant repos.
"""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from backend.app.agent.graph import (
    SQL_RETRY_LIMIT_ERROR,
    build_agent_graph,
    count_failed_sql_calls,
    thread_config,
)
from backend.app.agent.prompts import build_system_prompt, format_docs_block
from backend.app.agent.runtime import create_agent_runtime
from backend.app.agent.tools import (
    TOOL_GENERATE_CHART,
    TOOL_NAMES,
    TOOL_QUERY_DATA,
    TOOL_SEARCH_DOCS,
    GenerateChartArgs,
    build_agent_tools,
    run_generate_chart,
    run_query_operational_data,
)
from backend.app.core.config import Settings
from backend.tests.conftest import make_scripted_llm, tool_call

MONTHLY_FAILURE_SQL = (
    "SELECT strftime(tx_date, '%Y-%m') AS month, "
    "ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct "
    "FROM transactions GROUP BY 1 ORDER BY 1"
)


def _tools(duck, qdrant):
    return build_agent_tools(duck, qdrant)


def test_exactly_three_orthogonal_tools_with_json_schemas(
    seeded_duck_repo, seeded_qdrant_repo
) -> None:
    tools = _tools(seeded_duck_repo, seeded_qdrant_repo)
    assert tuple(t.name for t in tools) == TOOL_NAMES
    schemas = {t.name: t.args_schema.model_json_schema() for t in tools}  # type: ignore[union-attr]
    assert set(schemas[TOOL_QUERY_DATA]["required"]) == {"sql_query", "analysis_goal"}
    assert schemas[TOOL_SEARCH_DOCS]["required"] == ["query"]
    assert set(schemas[TOOL_GENERATE_CHART]["required"]) == {
        "chart_type",
        "title",
        "x_key",
        "series",
        "data",
    }
    assert all(t.response_format == "content_and_artifact" for t in tools)


def test_query_tool_returns_rows_and_rejects_mutations(seeded_duck_repo) -> None:
    content, artifact = run_query_operational_data(
        seeded_duck_repo, MONTHLY_FAILURE_SQL, "Tren failure rate bulanan"
    )
    payload = json.loads(content)
    assert payload["status"] == "ok"
    rates = {r["month"]: r["failure_rate_pct"] for r in artifact["rows"]}
    assert rates["2026-10"] == 3.82
    assert rates["2026-11"] == 7.54
    assert artifact["ok"] is True and artifact["sql"]

    content, artifact = run_query_operational_data(
        seeded_duck_repo, "DROP TABLE transactions", "Hapus tabel"
    )
    assert json.loads(content)["status"] == "error"
    assert artifact["ok"] is False and artifact["hint"]


def test_chart_tool_validation() -> None:
    ok_args = GenerateChartArgs(
        chart_type="line",
        title="Failure rate bulanan",
        x_key="month",
        series=[{"key": "failure_rate_pct", "label": "Failure Rate (%)"}],
        data=[{"month": "2026-10", "failure_rate_pct": 3.82}, {"month": "2026-11", "failure_rate_pct": 7.54}],
    )
    _, artifact = run_generate_chart(ok_args)
    assert artifact["ok"] is True
    assert artifact["chart"]["series"][0]["label"] == "Failure Rate (%)"

    bad_cases = [
        {"data": []},
        {"data": [{"month": "2026-10", "failure_rate_pct": "tinggi"}]},
        {"data": [{"bulan": "2026-10", "failure_rate_pct": 3.8}]},
        {
            "chart_type": "pie",
            "series": [{"key": "a"}, {"key": "b"}],
            "data": [{"month": "x", "a": 1, "b": 2}],
        },
    ]
    for bad in bad_cases:
        args = GenerateChartArgs.model_validate({**ok_args.model_dump(), **bad})
        _, artifact = run_generate_chart(args)
        assert artifact["ok"] is False and artifact["errors"], bad


def test_system_prompt_is_schema_and_docs_grounded(seeded_duck_repo, seeded_qdrant_repo) -> None:
    prompt = build_system_prompt(
        seeded_duck_repo.format_schema_for_prompt(),
        format_docs_block(seeded_qdrant_repo.list_sources()),
        current_date="2026-12-03",
    )
    assert "transactions" in prompt and "error_code" in prompt
    assert "SOP_Penanganan_Transaksi_Gagal.pdf" in prompt
    assert "Bahasa Indonesia" in prompt and "[Sumber:" in prompt
    assert "Tanggal hari ini: 2026-12-03" in prompt
    assert "bulan ini" in prompt and "JANGAN memberi label" in prompt
    assert "Konsistensi aritmetika" in prompt and "X > Y" in prompt
    assert "empat tanda bintang berurutan" in prompt
    assert "Kalibrasi panjang jawaban" in prompt
    assert "Pertanyaan hitung atau definisi sederhana" in prompt


def test_sql_only_turn_cycles_agent_tools_agent(seeded_duck_repo, seeded_qdrant_repo) -> None:
    llm = make_scripted_llm(
        [
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_QUERY_DATA,
                        {"sql_query": MONTHLY_FAILURE_SQL, "analysis_goal": "Tren failure rate"},
                        "c1",
                    )
                ],
            ),
            AIMessage(content="Failure rate naik dari 3,82% (Okt) menjadi 7,54% (Nov)."),
        ]
    )
    graph = build_agent_graph(llm, _tools(seeded_duck_repo, seeded_qdrant_repo), "SYS")
    state = graph.invoke({"messages": [HumanMessage(content="Tren failure rate?")]})

    kinds = [type(m).__name__ for m in state["messages"]]
    assert kinds == ["HumanMessage", "AIMessage", "ToolMessage", "AIMessage"]
    tool_msg = state["messages"][2]
    assert isinstance(tool_msg, ToolMessage) and tool_msg.name == TOOL_QUERY_DATA
    assert tool_msg.artifact["ok"] is True
    assert llm.bound_tool_names == list(TOOL_NAMES)
    # System prompt is always prepended to every LLM call
    assert all(msgs[0].content == "SYS" for msgs in llm.received)


def test_sql_self_correction_is_capped_at_three_failures(
    seeded_duck_repo, seeded_qdrant_repo
) -> None:
    bad_sql = {"sql_query": "SELECT kolom_salah FROM transactions", "analysis_goal": "coba"}
    llm = make_scripted_llm(
        [AIMessage(content="", tool_calls=[tool_call(TOOL_QUERY_DATA, bad_sql, f"bad{i}")]) for i in range(4)]
        + [AIMessage(content="Maaf, query belum berhasil dijalankan.")]
    )
    graph = build_agent_graph(llm, _tools(seeded_duck_repo, seeded_qdrant_repo), "SYS")
    state = graph.invoke({"messages": [HumanMessage(content="Hitung sesuatu")]})

    tool_msgs = [m for m in state["messages"] if isinstance(m, ToolMessage)]
    assert len(tool_msgs) == 4
    assert all(m.artifact["ok"] is False for m in tool_msgs)
    assert not tool_msgs[2].artifact.get("blocked")
    assert tool_msgs[3].artifact["error"] == SQL_RETRY_LIMIT_ERROR
    assert count_failed_sql_calls(state["messages"]) == 4
    assert isinstance(state["messages"][-1], AIMessage)
    assert not state["messages"][-1].tool_calls


def test_tool_round_cap_forces_final_synthesis(seeded_duck_repo, seeded_qdrant_repo) -> None:
    search = {"query": "GW_TIMEOUT_504", "top_k": 2}
    llm = make_scripted_llm(
        [AIMessage(content="", tool_calls=[tool_call(TOOL_SEARCH_DOCS, search, f"s{i}")]) for i in range(2)]
        # Even if the model tries another tool call after the cap, it is stripped.
        + [AIMessage(content="Ringkasan akhir.", tool_calls=[tool_call(TOOL_SEARCH_DOCS, search, "s9")])]
    )
    graph = build_agent_graph(
        llm, _tools(seeded_duck_repo, seeded_qdrant_repo), "SYS", max_tool_rounds=2
    )
    state = graph.invoke({"messages": [HumanMessage(content="Jelaskan GW_TIMEOUT_504")]})
    final = state["messages"][-1]
    assert isinstance(final, AIMessage) and not final.tool_calls
    assert final.content == "Ringkasan akhir."
    assert "Batas langkah" in str(llm.received[-1][-1].content)


def test_unknown_tool_and_invalid_args_are_reported_not_raised(
    seeded_duck_repo, seeded_qdrant_repo
) -> None:
    llm = make_scripted_llm(
        [
            AIMessage(
                content="",
                tool_calls=[
                    tool_call("drop_database", {}, "u1"),
                    tool_call(TOOL_GENERATE_CHART, {"chart_type": "radar"}, "u2"),
                ],
            ),
            AIMessage(content="Tidak bisa membuat grafik tersebut."),
        ]
    )
    graph = build_agent_graph(llm, _tools(seeded_duck_repo, seeded_qdrant_repo), "SYS")
    state = graph.invoke({"messages": [HumanMessage(content="Buat grafik radar")]})
    tool_msgs = [m for m in state["messages"] if isinstance(m, ToolMessage)]
    assert [m.status for m in tool_msgs] == ["error", "error"]
    assert tool_msgs[0].artifact["error"] == "unknown_tool"


def test_sqlite_checkpointer_persists_threads_across_runtimes(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    ckpt = tmp_path / "checkpoints.sqlite"
    settings = Settings(DEEPSEEK_API_KEY="", CHECKPOINT_DB_PATH=ckpt)

    rt1 = create_agent_runtime(
        settings,
        llm=make_scripted_llm([AIMessage(content="Halo A1"), AIMessage(content="Halo B1")]),
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=ckpt,
    )
    rt1.invoke_turn("Pertanyaan pertama thread A", "thread-A")
    rt1.invoke_turn("Pertanyaan thread B", "thread-B")
    rt1.close()
    assert ckpt.is_file()

    llm2 = make_scripted_llm([AIMessage(content="Jawaban lanjutan A")])
    rt2 = create_agent_runtime(
        settings,
        llm=llm2,
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=ckpt,
    )
    state = rt2.invoke_turn("Lanjutan untuk thread A", "thread-A")
    contents = [m.content for m in state["messages"]]
    assert contents == [
        "Pertanyaan pertama thread A",
        "Halo A1",
        "Lanjutan untuk thread A",
        "Jawaban lanjutan A",
    ]
    # Thread isolation: thread B history never leaks into thread A's prompt
    prompt_text = " ".join(str(m.content) for m in llm2.received[0])
    assert "thread B" not in prompt_text

    snapshot = rt2.graph.get_state(thread_config("thread-B"))
    assert [m.content for m in snapshot.values["messages"]] == ["Pertanyaan thread B", "Halo B1"]
    rt2.close()
    # Injected repositories are not owned by the runtime and remain usable
    assert seeded_qdrant_repo.count_chunks() > 0


def test_agent_graph_falls_back_to_backup_llm_when_primary_fails(
    seeded_duck_repo, seeded_qdrant_repo
) -> None:
    """When primary model raises (e.g. OpenRouter 429/502), backup model answers seamlessly."""
    broken_primary = make_scripted_llm([])  # Raises AssertionError on invoke
    backup_1 = make_scripted_llm([])  # Also fails -> tests chain to backup #2
    backup_2 = make_scripted_llm([AIMessage(content="Jawaban dari model backup #2.")])

    graph = build_agent_graph(
        llm=broken_primary,
        tools=_tools(seeded_duck_repo, seeded_qdrant_repo),
        system_prompt="SYS",
        fallback_llms=[backup_1, backup_2],
    )
    state = graph.invoke({"messages": [HumanMessage(content="Halo")]})
    assert state["messages"][-1].content == "Jawaban dari model backup #2."
