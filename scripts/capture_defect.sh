#!/usr/bin/env bash
# Usage: scripts/capture_defect.sh <F-ID> <before|after>
# Records the commit and exact command, then the --runxfail output. Always exits 0.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.."
PY=${PYTHON:-python}
fid=${1:?usage: capture_defect.sh <F-ID> <before|after>}
phase=${2:?usage: capture_defect.sh <F-ID> <before|after>}
mkdir -p reports/defects
out="reports/defects/${fid}-${phase}.txt"
cmd=("$PY" -m pytest --runxfail --finding "$fid" -p no:cacheprovider -rA -v)
{
  echo "commit: $(git rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "command: $(printf '%q ' "${cmd[@]}")"
  echo
  "${cmd[@]}" 2>&1
  code=$?
  echo
  echo "pytest exit code: $code"
} > "$out"
exit 0
