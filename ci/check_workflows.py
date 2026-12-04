"""Workflow policy checks (no network): every workflow parses; a workflow that uses GEMINI_API_KEY must be manual (workflow_dispatch only, no push/PR/schedule);
no schedule at all unless listed in ci/schedule_allowlist.txt; writers must declare concurrency; no literal secrets. usage: python3 ci/check_workflows.py"""
import glob, os, re, sys, yaml
allow = set()
if os.path.exists("ci/schedule_allowlist.txt"): allow = {l.strip() for l in open("ci/schedule_allowlist.txt") if l.strip() and not l.startswith("#")}
bad = []
for f in sorted(glob.glob(".github/workflows/*.yml")):
    raw = open(f, encoding="utf-8").read(); name = os.path.basename(f)
    try: d = yaml.safe_load(raw)
    except Exception as e: bad.append("%s: yaml error %s" % (name, e)); continue
    on = d.get(True, d.get("on")) or {}
    if isinstance(on, str): on = {on: None}
    if isinstance(on, list): on = {k: None for k in on}
    uses_model = "GEMINI_API_KEY" in raw
    if uses_model and set(on) - {"workflow_dispatch"}: bad.append("%s: uses the model key but has triggers %s (must be workflow_dispatch only)" % (name, sorted(set(on) - {"workflow_dispatch"})))
    if "schedule" in on and name not in allow: bad.append("%s: has a schedule and is not in ci/schedule_allowlist.txt" % name)
    pushes = "git push" in raw
    if pushes and "concurrency" not in d: bad.append("%s: pushes to the repo without a concurrency group (race risk)" % name)
    if re.search(r"AIza[0-9A-Za-z_-]{30,}|ghp_[0-9A-Za-z]{30,}|github_pat_[0-9A-Za-z_]{30,}", raw): bad.append("%s: looks like a literal secret" % name)
    print("checked", name, "model" if uses_model else "", "sched" if "schedule" in on else "")
for b in bad: print("::error::" + b)
print("problems:", len(bad)); sys.exit(1 if bad else 0)
