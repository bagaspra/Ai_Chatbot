#!/usr/bin/env bash
set -e
set -uo pipefail

echo "=== Harness Initialization: AI-Powered Data Analytics Chatbot ==="

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Prefer project virtualenv Python if present, otherwise first working Python binary
# (avoids the Windows Store 'python3' stub alias that exits non-zero)
if [ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]; then
  PY="$ROOT_DIR/.venv/Scripts/python.exe"
elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PY="$ROOT_DIR/.venv/bin/python"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PY="$(command -v python)"
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
  PY="$(command -v python3)"
else
  echo "ERROR: No working Python interpreter found." >&2
  exit 1
fi

echo "=== [1/4] Validating Harness State Artifacts ==="
"$PY" -c "
import json, pathlib, sys
for required in ['AGENTS.md', 'feature_list.json', 'PROGRESS.md', 'requirements.txt']:
    if not pathlib.Path(required).is_file():
        sys.exit(f'Missing required root file: {required}')
data = json.loads(pathlib.Path('feature_list.json').read_text(encoding='utf-8'))
features = data.get('features', [])
assert isinstance(features, list) and len(features) > 0, 'feature_list.json must contain non-empty features list'
active = [f['id'] for f in features if f.get('state') == 'active' or f.get('status') == 'in_progress']
assert len(active) <= 1, f'WIP=1 violation: multiple active features {active}'
print(f'Harness state OK ({len(features)} features tracked, active={active or \"none\"}).')
"

echo "=== [2/4] Backend Static & Unit Verification ==="
if [ -d "$ROOT_DIR/backend" ] && [ -n "$(find "$ROOT_DIR/backend" -name '*.py' -print -quit 2>/dev/null)" ]; then
  "$PY" -m compileall -q -x '(^|/)(\.?venv|env|node_modules|build|dist|__pycache__)(/|$)' backend
  if "$PY" -m ruff --version >/dev/null 2>&1; then
    "$PY" -m ruff check backend
  fi
  if [ -d "$ROOT_DIR/backend/tests" ]; then
    # Exit code 5 means pytest collected 0 tests (acceptable only before first test is added)
    "$PY" -m pytest backend/tests || [ $? -eq 5 ]
  fi
else
  echo "No Python source files under backend/ yet (scheduled for F01) — skipping backend checks."
fi

echo "=== [3/4] Frontend Static, Test & Build Verification ==="
if [ -f "$ROOT_DIR/frontend/package.json" ]; then
  pushd "$ROOT_DIR/frontend" >/dev/null
  if [ ! -d "node_modules" ]; then
    echo "Installing frontend dependencies with npm..."
    npm install
  fi
  node -e "const s=require('./package.json').scripts||{}; process.exit(s.check?0:1)" && npm run check
  node -e "const s=require('./package.json').scripts||{}; process.exit(s.lint?0:1)" && npm run lint
  node -e "const s=require('./package.json').scripts||{}; process.exit(s.test?0:1)" && npm test
  node -e "const s=require('./package.json').scripts||{}; process.exit(s.build?0:1)" && npm run build
  popd >/dev/null
else
  echo "frontend/package.json not scaffolded yet (scheduled for F01) — skipping frontend checks."
fi

echo "=== [4/4] Architectural Boundary Check ==="
if [ -f "$ROOT_DIR/scripts/check-arch.sh" ]; then
  bash "$ROOT_DIR/scripts/check-arch.sh"
else
  echo "scripts/check-arch.sh not created yet — skipping arch boundary script."
fi

echo "=== Verification Complete (Clean Restartable State) ==="
echo ""
echo "Next steps:"
echo "1. Read PROGRESS.md and feature_list.json to inspect current state"
echo "2. Pick ONE unfinished feature (WIP=1) whose dependencies are passing"
echo "3. Implement within scope and verify Layer 1 -> Layer 2 -> Layer 3"
echo "4. Record Verification Evidence before marking feature passing"
