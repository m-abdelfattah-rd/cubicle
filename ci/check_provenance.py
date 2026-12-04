"""Validate generated review provenance, with the exact archived manual report as the sole legacy exception."""
import glob, hashlib, json, os, re, subprocess, sys

def validate(root="."):
    p = os.path.join(root, "public/work-reviewed/index.json")
    with open(p, encoding="utf-8") as f: d = json.load(f)
    archive = os.path.join(root, "public/work-reviewed/archive/manual-2026-11-30.json")
    if not all(i.get("provenance") for i in d.get("items", [])):
        if os.path.isfile(archive) and open(p, "rb").read() == open(archive, "rb").read():
            return ["legacy manual archive, unverified"], []
        return [], ["index.json contains entries without provenance and does not match the archived manual report"]
    bad = []
    if not d.get("legend") or d.get("mode") != "warn-only": bad.append("legend/warn-only mode missing")
    for it in d.get("items", []):
        prov = it["provenance"]; label = it.get("id", "?")
        if prov.get("generator") != "element-review.yml" or not str(prov.get("run_id", "")).isdigit(): bad.append(label + ": missing generator/run id")
        sha = prov.get("commit_sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha): bad.append(label + ": invalid input commit"); continue
        try:
            raw = subprocess.check_output(["git", "show", sha + ":public/work/" + label + ".json"], cwd=root, stderr=subprocess.PIPE)
            source = json.loads(raw)
            digest = hashlib.sha256(source.get("draft", "").encode()).hexdigest()
            if digest != prov.get("input_sha256") or source.get("draft") != it.get("original"): bad.append(label + ": source hash/text mismatch")
        except (subprocess.CalledProcessError, ValueError): bad.append(label + ": input commit/file unavailable")
        for key in ("model", "at"):
            if not prov.get(key): bad.append(label + ": missing " + key)
    return [], bad
if __name__ == "__main__":
    warn, bad = validate()
    for s in warn: print("::warning::" + s)
    for s in bad: print("::error::" + s)
    print("review provenance errors:", len(bad)); sys.exit(bool(bad))
