# Evaluator Rubric

Score every completed feature across all 5 dimensions before closing the sprint. **Passing threshold: Every dimension MUST achieve Grade A or B.** Any **C** or **D** blocks feature completion until remediated.

| Dimension | Grade A (Excellent) | Grade B (Passing) | Grade C (Revise) | Grade D (Block) |
|---|---|---|---|---|
| **1. Correctness & Grounding** | Exact match to feature spec; zero hallucinated SQL/RAG behavior; edge cases handled | Matches spec with minor non-critical UX/formatting rough edges | Partial behavior or ungrounded fallback | Broken or missing core behavior |
| **2. Architectural Compliance** | Zero boundary violations (`make check-arch` green); strict `WIP=1` scope | Clean boundaries; minor internal helper cleanup needed | Leaky layer imports or out-of-scope edits | Violates Hard Constraints in `AGENTS.md` |
| **3. Test Coverage & Determinism** | Automated unit + integration tests cover happy path and failure/guardrail cases | Core behavior and primary guardrails covered by deterministic tests | Happy-path only; missing guardrail tests | Untested or flaky tests |
| **4. Verification Evidence** | All 3 layers executed in order; exact command & output logged in `feature_list.json` | All 3 layers executed and recorded cleanly | Incomplete layer run or missing log entry | Claimed done without running checks |
| **5. Handoff & Clean State** | `PROGRESS.md`, `session-handoff.md`, and `docs/quality-document.md` updated; `make clean-check` exits `0` | State files updated and repo restartable via `./init.sh` | Stale progress/docs left behind | Dirty worktree or broken `./init.sh` |
