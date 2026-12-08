#!/bin/sh
# Runs the new regression tests against an export of the original baseline commit 3c7a12c with minimal shims that
# model the v1.0.3 behavior (no validation, exit code ignored for recognized analyzer output, no references),
# so every failure is a behavioral assertion, not a missing import.
set -u
REPO="$(cd "$(dirname "$0")/../../../.." && pwd)"
BASE="$(mktemp -d)"
git -C "$REPO" archive 3c7a12c | tar -x -C "$BASE"
cp "$REPO"/tests/test_check_integrity.py "$REPO"/tests/test_analyzer_verdict.py "$REPO"/tests/test_evidence_references.py \
   "$REPO"/tests/test_enumerated_conditions.py "$BASE"/tests/
cp -R "$REPO"/tests/fixtures/analyzer "$REPO"/tests/fixtures/spec "$BASE"/tests/fixtures/
S="$BASE/skills/ai-dev-workflow/scripts/aidw"
cat > "$S/core/command.py" <<'PY'
"""Shim modelling v1.0.3: nothing is validated."""
import shlex
def split_command(command, windows=None): return shlex.split(command, posix=True)
def command_problem(command, windows=None, extra=()): return None
def failure_kind(code, error, output): return ("exit-nonzero", None)
def join_command(args, windows=None): return " ".join(shlex.quote(a) for a in args)
PY
cat >> "$S/core/checks.py" <<'PY'


def analyzer_verdict(output, exit_code, fail_on, command):  # v1.0.3: recognized output decides, the exit code is ignored
    issues, counts = parse_analyzer(output)
    ok = bool(issues) or "no issues found" in output.lower()
    return {"accepted": ok, "reason": None if ok else "unrecognized", "issues": issues, "counts": counts, "tool": "?", "expected": None}
PY
cat >> "$S/core/gates.py" <<'PY'


def check_references(evidence):  # v1.0.3: no references exist
    return [], 0


def reference_problems(repo, state, cfg, rows):
    return [], [], []
PY
cd "$BASE/tests"
for m in test_check_integrity test_analyzer_verdict test_evidence_references test_enumerated_conditions; do
  echo "=== $m"
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v "$m" 2>&1
done
echo "baseline export: $BASE"
