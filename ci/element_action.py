"""Run the action for exactly one element (parallel mode worker).

Class A: its keyless public probe (probes_lib).
Class B: guarded draft generation. Model calls happen only when ALLOW_MODEL=1 is passed
explicitly AND GEMINI_API_KEY exists; otherwise a skipped record is written and zero calls
are made. Per-parallel-job hard ceiling: 2 calls (1 draft + 1 regeneration), because the
file-based daily budget in usage_lib cannot be shared across parallel jobs; the merge step
re-aggregates usage records.
Writes <out-dir>/<eid>.json. Never sends or publishes anything.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/ci")
sys.path.insert(0, ROOT + "/exp")

import elements_registry  # noqa: E402
import probes_lib  # noqa: E402
import element_draft  # noqa: E402
import gates_lib  # noqa: E402

PARALLEL_JOB_CALL_CEILING = 2


def _b_status(eid, b, allow_model, out_dir=None, root=ROOT):
    """Class B in a parallel job. Without allow_model+key: skipped, zero calls.
    With both: guarded generation under a per-element SliceBudget (env BUDGET_SLICE,
    default 2, hard ceiling PARALLEL_JOB_CALL_CEILING); usage goes to a per-job artifact
    (<eid>.usage.json) for the merge job to re-aggregate into public/usage.json."""
    key = os.environ.get("GEMINI_API_KEY", "")
    rec = {"status": "skipped", "draft": None}
    if not allow_model:
        rec["skipped_reason"] = "allow_model_not_set"
        return rec
    if not key:
        rec["skipped_reason"] = "no_key"
        return rec
    e = b[eid]
    slice_n = min(int(os.environ.get("BUDGET_SLICE", "2")), PARALLEL_JOB_CALL_CEILING)
    if slice_n <= 0:
        rec["skipped_reason"] = "no_slice"
        return rec
    # fail closed: no model request unless the plan's reservation is durably committed
    import usage_lib
    outstanding = usage_lib.reservation_outstanding("element-parallel", os.path.join(root, "public/usage.json"))
    if outstanding < slice_n:
        rec["skipped_reason"] = "no_reservation"
        return rec
    budget = element_draft.SliceBudget(slice_n)
    radar = json.load(open(os.path.join(root, "public/radar.json"), encoding="utf-8"))
    usage_records = []
    sink = lambda um, st: usage_records.append({"usageMetadata": um, "status": st})

    def call(url, body=None):
        req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        return json.load(urllib.request.urlopen(req, timeout=40))

    try:
        model, status = element_draft.pick_model(call)
    except Exception as ex:
        model, status = None, "list_" + type(ex).__name__
    rec["model_status"] = status
    if not model:
        rec["skipped_reason"] = status
        return rec
    pos = sorted(b).index(eid)
    grec, calls, ptok, otok = element_draft.generate_one(
        eid, e["code"], e["name"], e["task"], pos, radar, model, call, budget, sink, gates_lib, {})
    rec.update(grec)
    rec["budget_slice"] = slice_n
    rec["calls"] = calls
    if out_dir:
        with open(os.path.join(out_dir, eid + ".usage.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "element-parallel", "element": eid, "records": usage_records,
                       "calls": calls, "prompt_tokens": ptok, "output_tokens": otok}, f, ensure_ascii=False, indent=1)
    return rec


def run_element(eid, out_dir, allow_model=False, root=ROOT, get=None, gh=None, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    a_ids = set(elements_registry.ids("A", root))
    b = {e["id"]: e for e in elements_registry.load_b(root)}
    os.makedirs(out_dir, exist_ok=True)
    if eid in a_ids:
        e = next(x for x in elements_registry.load_a(root) if x["id"] == eid)
        name, ok, info = probes_lib.probe_for(e, now, get=get, gh=gh, root=root)
        rec = {"id": eid, "class": "A", "probe": name, "ok": ok, "info": info, "at": now.isoformat(), "mode": "parallel"}
        if eid in b:
            rec["class"] = "A+B"
            rec["draft_status"] = _b_status(eid, b, allow_model, out_dir=out_dir, root=root)
    elif eid in b:
        rec = {"id": eid, "class": "B", "code": b[eid]["code"], "name": b[eid]["name"], "task": b[eid]["task"],
               "at": now.isoformat(), "mode": "parallel"}
        rec.update(_b_status(eid, b, allow_model, out_dir=out_dir, root=root))
    else:
        rec = {"id": eid, "status": "unknown_element"}
    with open(os.path.join(out_dir, eid + ".json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("element_id")
    ap.add_argument("--out-dir", default="out/elements")
    ap.add_argument("--allow-model", action="store_true",
                    help="permit the guarded model path; without it class B writes a skipped record and makes zero calls")
    args = ap.parse_args()
    rec = run_element(args.element_id, args.out_dir, allow_model=args.allow_model)
    print(json.dumps({k: rec.get(k) for k in ("id", "class", "status", "ok", "skipped_reason")}, ensure_ascii=False))
