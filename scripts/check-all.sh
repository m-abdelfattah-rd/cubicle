#!/usr/bin/env bash
# One command for every local check. ci.yml and quality-gate.yml both call it. No network, no model calls, no secrets.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
step() { echo; echo "=== $1"; shift; if "$@"; then echo "--- ok"; else echo "--- FAILED: $1"; fail=1; fi; }
step "unit tests" python3 -m unittest discover -s ci -p "test_*.py"
step "python syntax" python3 -m compileall -q ci $(ls -d exp eval scripts 2>/dev/null | grep -v '^scripts$' || true)
step "javascript syntax" bash -c 'for f in public/index.js public/themes/*.js; do [ -f "$f" ] && node --check "$f"; done; true'
step "workflow policy" python3 ci/check_workflows.py
step "secret and answer-key scan" python3 ci/scan_secrets.py
step "version single source" bash scripts/check-version.sh
step "review provenance" python3 ci/check_provenance.py
step "site and data checks" python3 ci/check_site.py
echo; if [ "$fail" = 0 ]; then echo "check-all: OK"; else echo "check-all: FAILED"; fi
exit $fail
