# Sprint Contract Template

Fill or verify this contract mentally/explicitly before writing application code for the single active feature (`WIP=1`).

## 1. Target Feature

- **Feature ID & Name:** `FXX — <Feature Name from feature_list.json>`
- **Dependencies Verified Passing:** `[ ] Yes`

## 2. In-Scope Deliverables

- Exact files/modules to create or modify:
  - `...`
- Target observable runtime behavior:
  - `...`

## 3. Explicit Exclusions (Out of Scope)

- Do **NOT** implement downstream features or speculative abstractions (e.g., no extra agents, no external DB servers, no unrelated UI pages).
- Do **NOT** bypass read-only SQL or local FastEmbed constraints.

## 4. Three-Layer Definition of Done

1. **Layer 1 (Static/Syntax):** Lint, compile, typecheck, and `make check-arch` exit `0`.
2. **Layer 2 (Runtime/Unit):** Feature unit tests pass with deterministic assertions and clean side effects.
3. **Layer 3 (System/E2E):** End-to-end integration / build check passes and `make verify-feature F=FXX` records Verification Evidence.
