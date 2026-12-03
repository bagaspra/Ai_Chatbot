#!/usr/bin/env bash
# Multi-layer feature verification gate (Layer 1 -> Layer 2 -> Layer 3)
set -euo pipefail

FEATURE_ID="${1:-}"
if [ -z "$FEATURE_ID" ]; then
  echo "Usage: bash scripts/verify-feature.sh <FEATURE_ID> (e.g. F01)" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]; then
  export PATH="$ROOT_DIR/.venv/Scripts:$PATH"
  PY="$ROOT_DIR/.venv/Scripts/python.exe"
elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  export PATH="$ROOT_DIR/.venv/bin:$PATH"
  PY="$ROOT_DIR/.venv/bin/python"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PY="$(command -v python)"
else
  PY="$(command -v python3)"
fi

run_layer() {
  local label="$1"
  local cmd="$2"
  local repair="$3"

  echo "------------------------------------------------------------"
  echo "Running $label"
  echo "Command: $cmd"
  if bash -c "$cmd" </dev/null; then
    echo "[PASS] $label"
  else
    echo ""
    echo "[FAIL] $label failed for feature $FEATURE_ID."
    echo "How to fix: $repair"
    echo "Rule: Do NOT proceed to the next layer until this layer passes."
    exit 1
  fi
}

# Validate dependencies & extract layers as TSV
LAYERS_TSV="$("$PY" - "$FEATURE_ID" <<'PYEOF'
import json, pathlib, sys

fid = sys.argv[1]
data = json.loads(pathlib.Path("feature_list.json").read_text(encoding="utf-8"))
by_id = {f["id"]: f for f in data.get("features", [])}
if fid not in by_id:
    sys.exit(f"ERROR: Feature '{fid}' not found in feature_list.json.")

feat = by_id[fid]
unmet = [dep for dep in feat.get("dependencies", []) if by_id.get(dep, {}).get("state") != "passing"]
if unmet:
    sys.exit(f"ERROR: Cannot verify {fid}; unmet dependencies not yet passing: {unmet}")

for layer in feat.get("layers", []):
    print(f"{layer['label']}\t{layer['cmd']}\t{layer['repair']}")
PYEOF
)"

while IFS=$'\t' read -r label cmd repair; do
  [ -z "$label" ] && continue
  run_layer "$label" "$cmd" "$repair"
done <<< "$LAYERS_TSV"

echo "------------------------------------------------------------"
echo "Running architectural boundary gate..."
bash "$ROOT_DIR/scripts/check-arch.sh"

# Transition state -> passing and record Verification Evidence
"$PY" - "$FEATURE_ID" <<'PYEOF'
import datetime, json, pathlib, subprocess, sys

fid = sys.argv[1]
path = pathlib.Path("feature_list.json")
data = json.loads(path.read_text(encoding="utf-8"))
try:
    commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL, text=True).strip()
except Exception:
    commit = "uncommitted"
ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

for feat in data["features"]:
    if feat["id"] == fid:
        feat["state"] = "passing"
        feat["status"] = "done"
        feat["evidence"] = f"All 3 layers + check-arch passed at {ts} (commit: {commit}) via scripts/verify-feature.sh {fid}"
        break

path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"[SUCCESS] Feature {fid} marked as 'passing' with Verification Evidence recorded.")
PYEOF

if [ -f "$ROOT_DIR/scripts/session-trace.sh" ]; then
  bash "$ROOT_DIR/scripts/session-trace.sh" "verify_pass:$FEATURE_ID" || true
fi
