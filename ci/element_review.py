"""Rule-only review report. Does not rewrite or approve publication. Every record binds to its exact input."""
import datetime, glob, hashlib, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "exp"))
import gates_lib as G
LEGEND = {"S": "source warning", "T": "task warning", "L": "language/dialect warning", "H": "human review needed", "A": "no automated warnings, not human approval", "B": "automated warnings, no rewrite performed"}
def generate(root=".", run_id=None, commit_sha=None):
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with open(os.path.join(root, "public/radar.json"), encoding="utf-8") as f: radar = json.load(f)
    with open(os.path.join(root, "public/version.json")) as f: version = json.load(f)
    drafts = []
    for p in sorted(glob.glob(os.path.join(root, "public/work/el*.json"))):
        with open(p, encoding="utf-8") as f: d = json.load(f)
        if d.get("status") == "ok" and d.get("draft"): drafts.append(d)
    repeated = G.repetition({d["id"]: d["draft"] for d in drafts})
    items, results = [], []
    for d in drafts:
        text = d["draft"]; issues = G.check_draft(text, d.get("task", ""), d.get("code", ""), radar)
        issues["repetition"] = [e for e, ids in repeated.items() if d["id"] in ids]
        passed = not any(v for k, v in issues.items() if k != "human_review")
        digest = hashlib.sha256(text.encode()).hexdigest()
        provenance = {"generator": "element-review.yml", "run_id": run_id, "commit_sha": commit_sha, "model": "rules-only (no model call)", "input_sha256": digest, "at": now}
        flags = []
        if issues["source"]: flags.append("S")
        if issues["task"]: flags.append("T")
        if issues["spelling"] or issues["dialect"]: flags.append("L")
        if issues["human_review"]: flags.append("H")
        items.append({"id": d["id"], "code": d.get("code"), "name": d.get("name"), "status": "A" if passed else "B", "flags": ",".join(flags), "original": text, "improved": text, "rewrite_performed": False, "issues": issues, "provenance": provenance})
        results.append({"id": d["id"], "code": d.get("code"), "passed": passed, "needs_human_review": bool(issues["human_review"]), "human_approved": False, "input_sha256": digest, "gates": issues, "provenance": provenance})
    out = {"generated_at": now, "mode": "warn-only", "note": "إنذار فقط: فحص آلي بقواعد، لا إعادة صياغة ولا موافقة بشرية ولا نشر", "legend": LEGEND, "constitution": version["constitution"], "items": items, "count": len(items)}
    gates = {"generated_at": now, "mode": "warn-only", "status": "ACTIVE", "constitution": version["constitution"], "sets": {"work_originals": {"results": results}}}
    return out, gates
if __name__ == "__main__":
    run_id = os.environ.get("GITHUB_RUN_ID"); sha = os.environ.get("REVIEW_INPUT_SHA") or os.environ.get("GITHUB_SHA")
    if not run_id or not sha: raise SystemExit("GITHUB_RUN_ID and GITHUB_SHA required; use fixtures for local tests")
    out, gates = generate(run_id=run_id, commit_sha=sha)
    for name, obj in (("index", out), ("gates", gates)):
        with open("public/work-reviewed/" + name + ".json", "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1)
    from feed_counters import save
    save(); print("reviewed", len(out["items"]), "warn-only")
