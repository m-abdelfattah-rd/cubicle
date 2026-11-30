#!/usr/bin/env bash
# The constitution version lives only in public/version.json. Any other "v6.N" in code, pages or workflows fails unless it is in scripts/version-allowlist.txt
# (format: path<TAB>reason, reason required). Docs and generated drafts are not scanned.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 - <<'PY'
import re, os, sys, json
allow = {}
for l in open("scripts/version-allowlist.txt", encoding="utf-8"):
    l = l.rstrip("\n")
    if not l or l.startswith("#"): continue
    p, _, why = l.partition("\t")
    if not why.strip(): print("::error::allowlist entry without a reason: " + p); sys.exit(1)
    allow[p] = why
ver = json.load(open("public/version.json"))["constitution"]
if not re.fullmatch(r"v6\.\d+(\.\d+)?", ver): print("::error::bad version.json"); sys.exit(1)
bad = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "docs", "work", "work-reviewed", "__pycache__")]
    for f in files:
        p = os.path.join(root, f)[2:]
        if p == "public/version.json" or p in allow or not p.endswith((".html", ".js", ".json", ".yml", ".py", ".sh")) or p == "scripts/check-version.sh": continue
        try: t = open(p, encoding="utf-8", errors="ignore").read()
        except Exception: continue
        for m in re.finditer(r"v6\.\d+(?:\.\d+)?", t): bad.append("%s: %s" % (p, m.group(0)))
for b in bad: print("::error::hard-coded version " + b)
print("version check: current=%s, hard-coded copies=%d" % (ver, len(bad))); sys.exit(1 if bad else 0)
PY
