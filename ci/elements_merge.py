"""Merge per-element parallel artifacts. Extracted from elements-parallel.yml so the safety
rules are unit-tested. Rules:
- Conservative accounting: a B element whose usage artifact is missing (e.g. failed upload)
  is accounted at its FULL slice as status unaccounted_slice. Actual calls can never be
  undercounted; they may be overcounted, which only makes the next budget tighter.
- Idempotent per run: usage artifacts are aggregated only if orchestration.json does not
  already record this run id as merged. Re-running the merge job double-counts nothing.
- Drafts are adopted into public/work/ only where no real draft exists yet.
"""
import datetime
import glob
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/ci")
sys.path.insert(0, ROOT + "/exp")


def merge(artifacts_dir, run_id, cls="all", allow_model=False, budget_slice=0, root=ROOT, now=None,
          elements_b_ids=None, reserved_total=0):
    import elements_registry
    import usage_lib

    now = now or datetime.datetime.now(datetime.timezone.utc)
    results = {}
    usage_files = {}
    for f in sorted(glob.glob(os.path.join(artifacts_dir, "*.json"))):
        base = os.path.basename(f)
        if base.endswith(".usage.json"):
            usage_files[base[:-len(".usage.json")]] = f
        else:
            rec = json.load(open(f, encoding="utf-8"))
            results[rec["id"]] = rec

    rep_path = os.path.join(root, "public/orchestration.json")
    rep = json.load(open(rep_path, encoding="utf-8")) if os.path.exists(rep_path) else {}
    already_merged = rep.get("usage_merged_for_run") == run_id
    aggregated = 0
    unaccounted = []
    if not already_merged:
        import hashlib
        h = hashlib.sha256()
        records = []
        for eid, f in sorted(usage_files.items()):
            u = json.load(open(f, encoding="utf-8"))
            records.extend(u["records"])
            aggregated += u["calls"]
            h.update(f.encode()); h.update(json.dumps(u, sort_keys=True).encode())
        ahash = h.hexdigest()[:16]
        fold = rep.get("artifacts_folded_key") != run_id + ":" + ahash  # same attempt re-merged = idempotent; a NEW attempt's artifacts always fold (fresh real calls must count)
        if allow_model:
            for eid in (elements_b_ids or []):
                if eid not in usage_files:
                    unaccounted.append(eid)
        if reserved_total:
            # settle THIS attempt's reservation: refund unspent, withhold artifact-less slices;
            # artifact statuses fold into by_source only once per identical artifact set
            usage_lib.settle("element-parallel", reserved_total, records,
                             withheld=len(unaccounted) * budget_slice, fold=fold)
        else:
            for r in records:
                usage_lib.record_usage("element-parallel", r["usageMetadata"], r["status"])
            if allow_model:
                for eid in unaccounted:
                    for _ in range(budget_slice):
                        usage_lib.record_usage("element-parallel", None, "unaccounted_slice")

    adopted = []
    for i, r in results.items():
        dr = r.get("draft") or r.get("draft_status", {}).get("draft")
        if not dr:
            continue
        wf_path = os.path.join(root, "public/work/%s.json" % i)
        existing = json.load(open(wf_path, encoding="utf-8")) if os.path.exists(wf_path) else {}
        if not existing.get("draft"):
            rec = dict(r)
            if "draft_status" in rec:
                rec.update(rec.pop("draft_status"))
            json.dump(rec, open(wf_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            adopted.append(i)

    expected = set(elements_registry.ids(root=root))
    missing = sorted(expected - set(results))
    a = {i: r for i, r in results.items() if "A" in r.get("class", "")}
    json.dump({"generated_at": now.isoformat(), "note": "keyless measurement of public data; parallel mode",
               "elements": {i: {k: r[k] for k in ("probe", "ok", "info", "at") if k in r} for i, r in a.items()}},
              open(os.path.join(root, "public/elements.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    new_rep = {"generated_at": now.isoformat(), "mode": "parallel", "class": cls, "run_id": run_id,
               "usage_merged_for_run": run_id,
               "artifacts_folded_key": (run_id + ":" + ahash) if not already_merged else rep.get("artifacts_folded_key"),
               "note": "coverage proof; missing usage artifacts accounted at full slice (conservative)",
               "totals": {"elements": len(expected), "covered": len(results), "missing": len(missing),
                          "a_ok": sum(1 for r in a.values() if r.get("ok")), "a_total": len(a),
                          "b_total": sum(1 for r in results.values() if "B" in r.get("class", "")),
                          "model_calls_aggregated": aggregated,
                          "unaccounted_slices": len(unaccounted)},
               "unaccounted_usage_elements": unaccounted,
               "drafts_adopted": adopted,
               "missing_ids": missing, "results": results}
    json.dump(new_rep, open(rep_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return new_rep
