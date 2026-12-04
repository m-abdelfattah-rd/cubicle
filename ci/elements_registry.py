"""Unified element registry: single source for class A (keyless probes) and class B (model drafts).

Class A: public/elements-map.json (84 elements, layers 0-9, keyless public probes).
Class B: public/elements-b.json (30 elements, guarded Gemini drafts).
No model calls here. Pure data + validation.
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

EXPECTED_A = 133
EXPECTED_B = 30
EXPECTED_TOTAL = 156  # union; 7 elements (el7, el10, el24, el25, el26, el43, el47) have both a probe and a draft task


def load_a(root=ROOT):
    d = json.load(open(os.path.join(root, "public/elements-map.json"), encoding="utf-8"))
    return d["elements"]


def load_b(root=ROOT):
    d = json.load(open(os.path.join(root, "public/elements-b.json"), encoding="utf-8"))
    return d["elements"]


def all_elements(root=ROOT):
    """Union by id. Elements in both classes carry classes ['A','B'] and both payloads."""
    out = {}
    for e in load_a(root):
        out[e["id"]] = {"id": e["id"], "classes": ["A"], "code": e["code"], "layer": e["layer"], "k": e["k"]}
    for e in load_b(root):
        if e["id"] in out:
            out[e["id"]]["classes"].append("B")
            out[e["id"]].update({"name": e["name"], "task": e["task"]})
        else:
            out[e["id"]] = {"id": e["id"], "classes": ["B"], "code": e["code"], "name": e["name"], "task": e["task"]}
    return list(out.values())


def ids(cls=None, root=ROOT):
    if cls == "A":
        return [e["id"] for e in load_a(root)]
    if cls == "B":
        return [e["id"] for e in load_b(root)]
    return [e["id"] for e in all_elements(root)]


def validate(root=ROOT):
    """Return list of problems; empty means registry is consistent."""
    problems = []
    a, b = load_a(root), load_b(root)
    if len(a) != EXPECTED_A:
        problems.append("class A count %d != %d" % (len(a), EXPECTED_A))
    if len(b) != EXPECTED_B:
        problems.append("class B count %d != %d" % (len(b), EXPECTED_B))
    for group, label in ((a, "A"), (b, "B")):
        seen = {}
        for e in group:
            i = e.get("id")
            if i in seen:
                problems.append("duplicate id %s within class %s" % (i, label))
            seen[i] = True
    if len({e["id"] for e in a} | {e["id"] for e in b}) != EXPECTED_TOTAL:
        problems.append("union count != %d" % EXPECTED_TOTAL)
    bmap = {e["id"]: e for e in b}
    for e in a:
        if not (0 <= e.get("layer", -1) <= 9):
            problems.append("class A %s layer out of range" % e.get("id"))
        if "k" not in e:
            problems.append("class A %s missing k" % e.get("id"))
        if e["id"] in bmap and bmap[e["id"]]["code"] != e.get("code"):
            problems.append("id %s code mismatch between classes" % e["id"])
    for e in b:
        for f in ("code", "name", "task"):
            if not e.get(f):
                problems.append("class B %s missing %s" % (e.get("id"), f))
    rec = reconcile(root)
    if rec["unknown_registry_codes"]:
        problems.append("registry codes missing from org.json: %s" % rec["unknown_registry_codes"])
    if rec["covered"] != EXPECTED_TOTAL:
        problems.append("covered %d != %d" % (rec["covered"], EXPECTED_TOTAL))
    return problems


def load_org(root=ROOT):
    return json.load(open(os.path.join(root, "public/org.json"), encoding="utf-8"))["agents"]


def reconcile(root=ROOT):
    """Map executable coverage onto the 156 structural org records.
    Every registry code must exist as an org record name. Uncovered records are
    structural-only: no keyless probe or draft task is defined for them in the current design."""
    org = load_org(root)
    names = {a["name"] for a in org}
    a_codes = {e["code"] for e in load_a(root)}
    b_codes = {e["code"] for e in load_b(root)}
    covered = a_codes | b_codes
    provisional = {e["code"] for e in load_a(root) if e.get("assigned")}
    uncovered = [{"id": a["id"], "name": a["name"], "role": a["role"],
                  "reason": "structural_only: no probe or draft task defined in current design"}
                 for a in org if a["name"] not in covered]
    return {
        "org_records": len(org),
        "covered": len(covered),
        "class_a": len(a_codes),
        "class_b": len(b_codes),
        "dual": len(a_codes & b_codes),
        "kinds": {
            # substantive = role-specific work defined (class B draft tasks). structural_probe =
            # generic keyless integrity measurement only, NOT the role's intended work.
            "substantive_task": sorted(b_codes - a_codes),
            "both": sorted(a_codes & b_codes),
            "structural_probe_only": sorted(a_codes - b_codes),
            "provisional_assignment": sorted(provisional),
        },
        "uncovered": sorted(uncovered, key=lambda x: x["name"]),
        "unknown_registry_codes": sorted(covered - names),
    }


def emit_matrix(cls="all", root=ROOT):
    """Matrix rows for GitHub Actions strategy.matrix (parallel mode)."""
    cls = cls.lower()
    return ids(None if cls == "all" else cls.upper(), root)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--emit-matrix", action="store_true")
    ap.add_argument("--cls", default="all", choices=["A", "B", "all"])
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--reconcile", action="store_true")
    args = ap.parse_args()
    if args.reconcile:
        r = reconcile()
        print(json.dumps({k: (v if k != "uncovered" else len(v)) for k, v in r.items()}, ensure_ascii=False))
        for u in r["uncovered"]:
            print(" uncovered:", u["name"], "-", u["role"][:60])
        raise SystemExit(0)
    if args.validate:
        probs = validate()
        print("problems:", probs if probs else "none")
        raise SystemExit(1 if probs else 0)
    if args.emit_matrix:
        print(json.dumps({"element": emit_matrix(args.cls)}))
    else:
        els = all_elements()
        print("total:", len(els), "| A:", len(load_a()), "| B:", len(load_b()))
