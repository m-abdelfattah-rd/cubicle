"""Build the shared 26-hour work evidence. No status claim is evidence of acceptance."""
import datetime, glob, hashlib, json, os
WINDOW_H = 26
DEFS = {"ran": "دورة استدعت النموذج خلال 26 ساعة", "produced": "دورة أنتجت نص مسودة", "accepted": "مخرج اجتاز البوابات ومراجعته المطلوبة موثقة. البوابات إنذار فقط وليست موافقة نشر"}
def build(root=".", now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    gp = os.path.join(root, "public/work-reviewed/gates.json")
    try:
        with open(gp, encoding="utf-8") as f: gates = json.load(f)
    except (OSError, ValueError): gates = {}
    results = {r["id"]: r for r in gates.get("sets", {}).get("work_originals", {}).get("results", [])}
    evidence = {}
    for p in sorted(glob.glob(os.path.join(root, "public/work/el*.json"))):
        with open(p, encoding="utf-8") as f: d = json.load(f)
        try: age = (now - datetime.datetime.fromisoformat(d["at"].replace("Z", "+00:00"))).total_seconds() / 3600
        except (KeyError, ValueError, TypeError): continue
        if not 0 <= age <= WINDOW_H: continue
        st = d.get("status", "")
        ran = st == "ok" or st.startswith(("http_", "error_"))
        produced = ran and st == "ok" and bool((d.get("draft") or "").strip())
        r = results.get(d["id"], {})
        digest = hashlib.sha256((d.get("draft") or "").encode()).hexdigest()
        matching = r.get("input_sha256") == digest
        reviewed = not r.get("needs_human_review", True) or r.get("human_approved") is True
        accepted = bool(produced and matching and r.get("passed") and reviewed and gates.get("status") != "DORMANT")
        evidence[d["id"]] = {"ran": ran, "produced": produced, "accepted": accepted}
    return {"generated_at": now.isoformat(), "window_hours": WINDOW_H, **{k: sum(e[k] for e in evidence.values()) for k in DEFS}, "definitions": DEFS, "evidence": evidence, "gate_mode": "warn-only"}
def save(root=".", now=None):
    c = build(root, now)
    with open(os.path.join(root, "public/counters.json"), "w", encoding="utf-8") as f: json.dump(c, f, ensure_ascii=False, indent=1)
    return c
if __name__ == "__main__":
    c = save(); print(json.dumps({k: c[k] for k in DEFS}))
