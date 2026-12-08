#!/usr/bin/env bash
# One-command regression runner (P0-4). Zero third-party dependencies.
# Usage: bash scripts/run_tests.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "== Python version =="
python3 --version

echo "== Unit tests =="
python3 -m unittest discover -s tests -v

echo "== Gate self-check on sample report =="
python3 scripts/validate_report.py assets/examples/customer-service-sample-report.md

echo "== Consistency check (single source of truth) =="
python3 scripts/check_consistency.py

echo "== Goldenset (analysis correctness) =="
python3 scripts/check_goldenset.py

echo "== Performance regression check =="
python3 scripts/bench_gate.py --repeat 2 --check docs/perf-baseline.json >/dev/null

echo "== Mutation regression check =="
python3 scripts/mutation_test.py --check docs/mutation-baseline.json | tail -1

echo "ALL GREEN"
