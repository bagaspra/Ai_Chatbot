#!/usr/bin/env bash
# Runtime session signal collector -> .harness/traces/traces.jsonl
set -euo pipefail

EVENT="${1:-heartbeat}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p "$ROOT_DIR/.harness/traces"

if [ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]; then
  PY="$ROOT_DIR/.venv/Scripts/python.exe"
elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PY="$ROOT_DIR/.venv/bin/python"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PY="$(command -v python)"
else
  PY="$(command -v python3)"
fi

"$PY" - "$EVENT" <<'PYEOF'
import datetime, json, pathlib, subprocess, sys

event = sys.argv[1]
try:
    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL, text=True).strip()
except Exception:
    commit = "uncommitted"

active = None
fl_path = pathlib.Path("feature_list.json")
if fl_path.is_file():
    features = json.loads(fl_path.read_text(encoding="utf-8")).get("features", [])
    active_list = [f["id"] for f in features if f.get("state") == "active" or f.get("status") == "in_progress"]
    active = active_list[0] if active_list else None

record = {
    "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "event": event,
    "active_feature": active,
    "commit": commit,
}
trace_file = pathlib.Path(".harness/traces/traces.jsonl")
with trace_file.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(record) + "\n")
print(f"[trace] Recorded '{event}' (active_feature={active}, commit={commit})")
PYEOF
