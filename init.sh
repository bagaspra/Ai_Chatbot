#!/usr/bin/env bash
set -e
set -uo pipefail

echo "=== Project Initialization: AI-Powered Data Analytics Chatbot ==="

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

echo "=== [1/4] Validating Project Files ==="
"$PY" -c "
import pathlib, sys
for required in ['README.md', 'requirements.txt']:
    if not pathlib.Path(required).is_file():
        sys.exit(f'Missing required root file: {required}')
print('Project files OK.')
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
  echo "No Python source files under backend/ yet - skipping backend checks."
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
  echo "frontend/package.json not found - skipping frontend checks."
fi

echo "=== [4/4] Architectural Boundary Check ==="
if [ -f "$ROOT_DIR/scripts/check-arch.sh" ]; then
  bash "$ROOT_DIR/scripts/check-arch.sh"
else
  echo "scripts/check-arch.sh not found - skipping architecture check."
fi

echo "=== Verification Complete (Clean Restartable State) ==="
echo ""
echo "Next steps:"
echo "1. Backend: python -m uvicorn backend.app.main:app --reload --port 8000"
echo "2. Frontend: cd frontend && npm run dev"
echo "3. Open http://localhost:3000"
