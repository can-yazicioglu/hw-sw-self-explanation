#!/usr/bin/env bash
# Usage: scripts/gate.sh N
# Runs every check of phase N and appends a dated entry to docs/VERIFICATION.md.
# Exit status 0 only if every check passed.
set -u
cd "$(dirname "$0")/.."
N="${1:?usage: scripts/gate.sh N}"
PY="${PYTHON:-python3}"
LOG="docs/VERIFICATION.md"
FAILED=0
LINES=()

run() {
  # run "label" command...
  local label="$1"
  shift
  local out
  if out="$("$@" 2>&1)"
  then
    LINES+=("- PASS: ${label}")
  else
    LINES+=("- FAIL: ${label}")
    echo "---- FAIL: ${label}"
    echo "${out}" | tail -n 40
    FAILED=1
  fi
}

case "$N" in
  0)
    run "phase 0 documents exist and every source has a mark" "$PY" scripts/checks.py docs0
    run "prose style of the documents" "$PY" scripts/checks.py style
    run "papers folder is ignored and not tracked" "$PY" scripts/checks.py papers
    ;;
  1)
    run "lint" "$PY" -m ruff check src tests scripts
    run "Mealy machine tests (hand-worked and property-based)" "$PY" -m pytest -q tests/test_mealy.py
    run "planted fault: wrong transition is caught" "$PY" scripts/planted_faults.py mealy
    ;;
  2)
    run "lint" "$PY" -m ruff check src tests scripts
    run "formula interpreters and solver-free checkers" "$PY" -m pytest -q tests/test_explicit.py
    run "engine S against the oracles" "$PY" -m pytest -q tests/test_engine_s.py
    run "wind park reconstruction returns the reported explanation" "$PY" -m pytest -q tests/test_windpark.py
    run "planted faults: wrong transition, missing assumption, wrong bound" "$PY" scripts/planted_faults.py engine
    run "planted faults inside engine S and the oracle" "$PY" scripts/planted_faults.py internals
    ;;
  3)
    run "lint" "$PY" -m ruff check src tests scripts
    run "UART device, driver view and scenarios" "$PY" -m pytest -q tests/test_uart.py
    run "planted faults on the UART use case" "$PY" scripts/planted_faults.py uart
    ;;
  4)
    run "lint" "$PY" -m ruff check src tests scripts
    run "engine G against the oracle and the error-free run question" "$PY" -m pytest -q tests/test_engine_g.py
    run "wind turbine controller of [1]: Fig. 3, trace, belief, search" "$PY" -m pytest -q tests/test_turbine_controller.py
    run "UART from the driver's side" "$PY" -m pytest -q tests/test_uart_driver.py
    run "planted faults in engine G, its oracle and its models" "$PY" scripts/planted_faults.py g
    ;;
  5)
    run "comparison and measurements: tests" "$PY" -m pytest -q tests/test_measure.py
    run "results regenerate and match the stored ones" "$PY" scripts/run_all.py --check
    run "two-method rule: quoted numbers recomputed from raw logs" "$PY" scripts/recompute_from_logs.py
    ;;
  6)
    run "full test suite" "$PY" -m pytest -q
    run "results regenerate and match the committed ones (run 1)" "$PY" scripts/run_all.py --check
    run "results regenerate and match the committed ones (run 2)" "$PY" scripts/run_all.py --check
    run "two-method rule: README numbers recomputed from raw logs" "$PY" scripts/recompute_from_logs.py
    run "README numbers match the results" "$PY" scripts/check_readme.py
    run "every claim row points to an existing file or test" "$PY" scripts/checks.py claims
    run "relative links and paths in the documents" "$PY" scripts/check_links.py
    run "prose style of the documents" "$PY" scripts/checks.py style
    run "spelling" "$PY" scripts/checks.py spelling
    run "static part of the release audit" "$PY" scripts/release_audit.py static-no-tree
    ;;
  7)
    run "review log has at least two rounds and a clean final round" "$PY" scripts/checks.py review
    ;;
  8)
    run "release audit" "$PY" scripts/release_audit.py
    ;;
  *)
    echo "unknown gate $N"
    exit 2
    ;;
esac

STAMP="$(TZ=Europe/London date '+%Y-%m-%d %H:%M %Z')"
if [ "$FAILED" -eq 0 ]
then
  RESULT="PASSED"
else
  RESULT="FAILED"
fi
{
  echo ""
  echo "## Gate ${N}: ${RESULT} (${STAMP})"
  echo ""
  printf '%s\n' "${LINES[@]}"
} >> "$LOG"
echo "Gate ${N}: ${RESULT} (${STAMP})"
printf '%s\n' "${LINES[@]}"
exit "$FAILED"
