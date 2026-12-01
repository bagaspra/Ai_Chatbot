#!/usr/bin/env bash
# Idempotent 5-dimension Clean State verifier (L12 Clock-Out Gate)
set -euo pipefail

TARGET_DIR="${1:-.}"
cd "$TARGET_DIR"

if [ -x ".venv/Scripts/python.exe" ]; then
  PY=".venv/Scripts/python.exe"
elif [ -x ".venv/bin/python" ]; then
  PY=".venv/bin/python"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PY="$(command -v python)"
else
  PY="$(command -v python3)"
fi

echo "=== Clean State Protocol Check (5 Dimensions) ==="

echo "[1/5] Checking startup & verification baseline (./init.sh)..."
bash ./init.sh >/dev/null

echo "[2/5] Checking feature_list.json WIP<=1 and schema integrity..."
"$PY" -c "
import json, pathlib, sys
fl = json.loads(pathlib.Path('feature_list.json').read_text(encoding='utf-8'))['features']
active = [f['id'] for f in fl if f.get('state') == 'active' or f.get('status') == 'in_progress']
if len(active) > 1:
    sys.exit(f'FAIL: Multiple active features {active}')
for f in fl:
    if f.get('state') == 'passing' and not f.get('evidence', '').strip():
        sys.exit(f'FAIL: Passing feature {f[\"id\"]} has empty Verification Evidence')
"

echo "[3/5] Checking PROGRESS.md, session-handoff.md & quality-document.md..."
"$PY" -c "
import pathlib, sys
for req in ['PROGRESS.md', 'session-handoff.md', 'docs/quality-document.md']:
    p = pathlib.Path(req)
    if not p.is_file() or len(p.read_text(encoding='utf-8').strip()) < 50:
        sys.exit(f'FAIL: {req} is missing or incomplete')
prog = pathlib.Path('PROGRESS.md').read_text(encoding='utf-8').lower()
for section in ['current state', 'next steps']:
    if section not in prog:
        sys.exit(f'FAIL: PROGRESS.md missing {section} section')
"

echo "[4/5] Scanning for debug artifacts & secret hygiene..."
"$PY" -c "
import pathlib, re, subprocess, sys

pattern = re.compile(r'\b(breakpoint\(\)|pdb\.set_trace\(\)|debugger;)\b')
for root_name in ['backend', 'frontend/src']:
    base = pathlib.Path(root_name)
    if not base.exists():
        continue
    for fp in base.rglob('*'):
        if not fp.is_file() or fp.suffix not in {'.py', '.ts', '.tsx', '.js', '.jsx'}:
            continue
        if any(p in {'.venv', 'venv', 'node_modules', '.next', '__pycache__'} for p in fp.parts):
            continue
        txt = fp.read_text(encoding='utf-8', errors='ignore')
        if pattern.search(txt):
            sys.exit(f'FAIL: Debug artifact found in {fp}')

try:
    tracked = subprocess.check_output(['git', 'ls-files'], stderr=subprocess.DEVNULL, text=True).splitlines()
    if '.env' in tracked:
        sys.exit('FAIL: .env is tracked in git!')
except Exception:
    pass
"

echo "[5/5] Verifying architectural boundaries (scripts/check-arch.sh)..."
bash scripts/check-arch.sh >/dev/null

echo "=== Clean State Check PASSED (All 5 dimensions verified) ==="
