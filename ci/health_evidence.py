"""Post-process public/health.json so 'running' for layer E is backed by evidence: drafts with status ok generated within 36 h.
Other layers keep the feed claim and are labelled as such. No model, no network."""
import json, glob, datetime
now = datetime.datetime.now(datetime.timezone.utc)
h = json.load(open("public/health.json", encoding="utf-8"))
n = 0
for f in glob.glob("public/work/el*.json"):
    d = json.load(open(f, encoding="utf-8"))
    try: age = (now - datetime.datetime.fromisoformat(d["at"])).total_seconds() / 3600
    except Exception: continue
    if d.get("status") == "ok" and (d.get("draft") or "").strip() and age <= 36: n += 1
for l in h["layers"]:
    if l["name"].startswith("E"): l["running"] = n; l["basis"] = "drafts with status ok in the last 36 h"
    else: l["basis"] = "claimed by the agents feed, not verified"
json.dump(h, open("public/health.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("E running (evidence):", n)
