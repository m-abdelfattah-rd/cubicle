"""Measures gates per gate (precision, recall) on a labeled set. No model calls. usage: python3 exp/eval_gates.py <legacy|new> <dev|holdout>  -> prints JSON
Also: python3 exp/eval_gates.py report   -> writes public/work-reviewed/gates-eval.json and corrector-eval.json (holdout is evaluated here, once per run of this command)."""
import json, sys, os, hashlib, datetime, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
GATES = ["source", "task", "spelling", "dialect", "human_review"]
def runner(which):
    if which == "legacy":
        import gates as G
        def run(items):
            out = []
            for r in G.run(items):
                g = {k: bool(r["gates"][k]) for k in ("source", "task", "spelling", "dialect")}; g["human_review"] = bool(r["needs_human_review"]); out.append(g)
            return out
        return run
    import gates_lib as L
    def run(items):
        return [{k: bool(v) for k, v in L.check_draft(i["text"], i["task"], i["code"]).items() if k in GATES} for i in items]
    return run
def load(which):
    p = "exp/gates_labeled.json" if which == "dev" else "exp/holdout/holdout.json"
    return json.load(open(p, encoding="utf-8"))["items"]
def evaluate(items, run):
    pred = run(items); per = {}
    for g in GATES:
        tp = sum(1 for it, p in zip(items, pred) if g in it["expect"] and p[g]); fp = sum(1 for it, p in zip(items, pred) if g not in it["expect"] and p[g])
        fn = sum(1 for it, p in zip(items, pred) if g in it["expect"] and not p[g])
        per[g] = {"tp": tp, "fp": fp, "fn": fn, "precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / (tp + fn), 3) if tp + fn else None}
    defects = [(it, p) for it, p in zip(items, pred) if it["expect"]]; clean = [(it, p) for it, p in zip(items, pred) if not it["expect"]]
    caught = [it["id"] for it, p in defects if any(p[g] for g in it["expect"])]
    missed = [{"id": it["id"], "kind": it["kind"], "expect": it["expect"]} for it, p in defects if not any(p[g] for g in it["expect"])]
    clean_flagged = [it["id"] for it, p in clean if any(p[g] for g in GATES)]
    flagged = [(it, p) for it, p in zip(items, pred) if any(p[g] for g in GATES)]
    prec = sum(1 for it, p in flagged if it["expect"]) / len(flagged) if flagged else None
    return {"n": len(items), "defects": len(defects), "clean": len(clean), "recall_defects": round(len(caught) / max(1, len(defects)), 3), "caught": len(caught),
            "missed": missed, "clean_pass_rate": round(1 - len(clean_flagged) / max(1, len(clean)), 3), "clean_flagged": clean_flagged,
            "precision_flags": None if prec is None else round(prec, 3), "per_gate": per}
if __name__ == "__main__":
    if sys.argv[1] == "report":
        sha = hashlib.sha256(open("exp/holdout/holdout.json", "rb").read()).hexdigest(); pinned = open("exp/holdout/holdout.sha256").read().strip()
        if sha != pinned: raise SystemExit("holdout file changed since it was pinned: refusing to report")
        res = {w: {s: evaluate(load(s), runner(w)) for s in ("dev", "holdout")} for w in ("legacy", "new")}
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        json.dump({"generated_at": now, "mode": "WARN-ONLY: gates never block or edit a draft", "labeled_sets": "synthetic developer-written; see exp/make_gates_sets.py", "before_legacy_gates": {s: res["legacy"][s] for s in res["legacy"]}, "after_gates_lib": {s: res["new"][s] for s in res["new"]}},
                  open("public/work-reviewed/gates-eval.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        n = res["new"]; l = res["legacy"]
        json.dump({"generated_at": now, "holdout_sha256": sha, "official_number": "recall on holdout (new gates)", "recall_dev": n["dev"]["recall_defects"], "recall_holdout": n["holdout"]["recall_defects"],
                   "precision_on_clean": n["holdout"]["clean_pass_rate"], "precision_flags_holdout": n["holdout"]["precision_flags"], "legacy": {"recall_dev": l["dev"]["recall_defects"], "recall_holdout": l["holdout"]["recall_defects"], "precision_on_clean": l["holdout"]["clean_pass_rate"]},
                   "holdout_missed_types": n["holdout"]["missed"], "target": {"recall_holdout": 0.9, "precision_on_clean_min": 0.7}, "meets_target": n["holdout"]["recall_defects"] >= 0.9 and n["holdout"]["clean_pass_rate"] >= 0.7,
                   "note": "labeled texts are synthetic and written by the developer; a human-labeled holdout is still needed"}, open("public/work-reviewed/corrector-eval.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(json.dumps({"dev_new": n["dev"]["recall_defects"], "holdout_new": n["holdout"]["recall_defects"], "holdout_clean_pass": n["holdout"]["clean_pass_rate"], "holdout_legacy": l["holdout"]["recall_defects"]}))
    else:
        r = evaluate(load(sys.argv[2]), runner(sys.argv[1])); print(json.dumps({k: v for k, v in r.items() if k not in ("per_gate",)}, ensure_ascii=False, indent=1)); print(json.dumps(r["per_gate"]))
