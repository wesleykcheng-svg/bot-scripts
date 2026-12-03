#!/usr/bin/env bash
# Runs every script's unit tests (stdlib unittest; no installs needed). Exit 1 if any fail.
set -u
cd "$(dirname "$0")"
export PYTHONWARNINGS="ignore::ResourceWarning" PYTHONDONTWRITEBYTECODE=1
fail=0
for d in */; do
  d=${d%/}
  [ -d "$d/tests" ] || continue
  echo "== $d"
  if (cd "$d" && python3 -m unittest discover -s tests -v 2>&1); then :; else fail=1; fi
done
[ $fail -eq 0 ] && echo "ALL TESTS PASSED" || echo "SOME TESTS FAILED"
exit $fail
