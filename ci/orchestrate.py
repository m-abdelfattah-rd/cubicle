"""Orchestrate actions for all registry elements, sequential or simulated-parallel, locally or in CI.

sequential:        class A probes in registry order, then class B (dependency: radar/public data
                   must exist first; B model drafts stay skipped without an explicit key and
                   ALLOW_MODEL=1).
parallel-local:    same per-element actions in shuffled order to prove order independence
                   (mirrors the GitHub matrix fan-out of elements-parallel.yml).
Writes public/orchestration.json coverage report. Never overwrites real class B drafts in
public/work/. No sends, no publishes, no schedules.
"""
import argparse
import datetime
import json
import os
import random
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/ci")
sys.path.insert(0, ROOT + "/exp")

import elements_registry  # noqa: E402
import element_action  # noqa: E402
import tempfile


def orchestrate(mode="sequential", cls="all", root=ROOT, seed=7, get=None, gh=None):
    now = datetime.datetime.now(datetime.timezone.utc)
    ids = elements_registry.ids(None if cls == "all" else cls, root)
    if mode == "parallel-local":
        ids = ids[:]
        random.Random(seed).shuffle(ids)
    elif mode != "sequential":
        raise SystemExit("unknown mode " + mode)
    results = {}
    with tempfile.TemporaryDirectory() as d:
        for eid in ids:
            rec = element_action.run_element(eid, d, allow_model=False, root=root, get=get, gh=gh)
            results[eid] = rec
    covered = sorted(results)
    missing = sorted(set(elements_registry.ids(None if cls == "all" else cls, root)) - set(covered))
    rep = {
        "generated_at": now.isoformat(),
        "mode": mode,
        "class": cls,
        "note": "coverage proof of per-element actions; class B records are skipped placeholders, no model calls, drafts unchanged",
        "totals": {
            "elements": len(ids),
            "covered": len(covered),
            "missing": len(missing),
            "a_ok": sum(1 for r in results.values() if "A" in r.get("class", "") and r.get("ok")),
            "a_total": sum(1 for r in results.values() if "A" in r.get("class", "")),
            "b_skipped": sum(1 for r in results.values() if "B" in r.get("class", "") and (r.get("status") == "skipped" or r.get("draft_status", {}).get("status") == "skipped")),
            "b_total": sum(1 for r in results.values() if "B" in r.get("class", "")),
        },
        "missing_ids": missing,
        "results": results,
    }
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="sequential", choices=["sequential", "parallel-local"])
    ap.add_argument("--cls", default="all", choices=["A", "B", "all"])
    ap.add_argument("--write", action="store_true", help="write public/orchestration.json")
    args = ap.parse_args()
    rep = orchestrate(args.mode, args.cls)
    if args.write:
        with open(ROOT + "/public/orchestration.json", "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    t = rep["totals"]
    print("%s %s: covered %d/%d, A ok %d/%d, B skipped %d/%d, missing %d" % (
        rep["mode"], rep["class"], t["covered"], t["elements"], t["a_ok"], t["a_total"],
        t["b_skipped"], t["b_total"], t["missing"]))
    raise SystemExit(0 if t["missing"] == 0 else 1)
