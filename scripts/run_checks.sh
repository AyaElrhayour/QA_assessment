#!/usr/bin/env bash
# One command: start an isolated service (via the pytest harness) and run every
# required check. Local: PYTHON=.venv/bin/python bash scripts/run_checks.sh
# No -e on purpose: every step runs so its evidence is produced; rc carries failure.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PY=${PYTHON:-python}
rc=0

# Remove stale outputs so a failed run can never leave old evidence that looks current.
rm -rf reports/coverage/.coverage* test-results reports/eval/run-* reports/eval/SUMMARY.md reports/RUN_SUMMARY.md
mkdir -p reports/coverage test-results

"$PY" -m coverage run --rcfile=.coveragerc -m pytest \
  --junitxml=test-results/junit.xml --tracing retain-on-failure --output test-results/playwright || rc=1

"$PY" -m evaluation.run_eval --runs 3 --out reports/eval || rc=1

"$PY" -m coverage combine --rcfile=.coveragerc || rc=1
"$PY" -m coverage report --rcfile=.coveragerc | tee reports/coverage/report.txt
[ "${PIPESTATUS[0]}" -eq 0 ] || rc=1
"$PY" -m coverage html --rcfile=.coveragerc -d reports/coverage/html || rc=1

"$PY" -m harness.summary > reports/RUN_SUMMARY.md || rc=1

exit $rc
