# Clean State Checklist

A session is **not** complete until all five clean-state dimensions pass (`make clean-check` exits `0`):

1. **Build Passes:** Backend Python modules compile cleanly and Frontend Next.js build/typecheck (`npm run check` / `npm run build` when present) succeeds.
2. **Tests Pass:** Required `pytest` and frontend unit test suites exit `0` without skipped critical gates.
3. **Feature List & Progress Updated:** `feature_list.json` (`WIP<=1`), `PROGRESS.md` (`Current State` + `Next Steps`), `session-handoff.md`, and `docs/quality-document.md` accurately reflect verified reality.
4. **No Debug Artifacts:** Zero stray `breakpoint()`, `pdb.set_trace()`, temporary scratch scripts at root, or leaked `.env` secrets.
5. **Startup Path Works:** `./init.sh` runs idempotently from a clean shell and exits `0`.
