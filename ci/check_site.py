"""Site and data checks. Pure python, no network unless --external. usage: python3 ci/check_site.py [--external]
Exit 1 on any failure. Known-problem checks print ::warning:: and do not fail (they stay visible until fixed)."""
import json, os, re, sys, glob, datetime, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cilib
P = "public"
fails, warns, rows = [], [], []
def ok(name, detail=""): rows.append(("ok", name, detail))
def fail(name, detail=""): fails.append(name); rows.append(("FAIL", name, detail))
def warn(name, detail=""): warns.append(name); rows.append(("warn", name, detail)); print("::warning::%s %s" % (name, detail))
def rd(p, mode="r"):
    with open(p, mode, encoding=None if "b" in mode else "utf-8", errors=None if "b" in mode else "ignore") as f: return f.read()
BUDGET = {"index.html": 40000, "command.html": 40000, "structure.html": 120000, "scene.html": 600000}
for f, lim in BUDGET.items():
    p = os.path.join(P, f)
    if not os.path.exists(p): fail("file missing", f); continue
    s = os.path.getsize(p); (ok if s <= lim else fail)("size " + f, "%d / %d" % (s, lim))
J = {}
for f in sorted(glob.glob(P + "/**/*.json", recursive=True)):
    try: J[f] = json.loads(rd(f))
    except Exception as e: fail("json invalid", f)
ok("json files parse", str(len(J)))
if os.path.exists(P + "/index.html") and os.path.exists(P + "/command.html"):
    (ok if rd(P + "/index.html") == rd(P + "/command.html") else fail)("index.html == command.html")
# version: one source (public/version.json); pages must fetch it and hold no hard-coded copy
ver = (J.get(P + "/version.json") or {}).get("constitution")
if not ver or not re.fullmatch(r"v6\.\d+(\.\d+)?", ver): fail("public/version.json missing or malformed")
else:
    for f in ("index.html", "command.html", "structure.html"):
        t = rd(os.path.join(P, f)); hard = re.findall(r"v6\.\d+", t)
        good = "data-ver" in t and "version.json" in t and not hard
        (ok if good else fail)("version from version.json " + f, "hard-coded: %s" % sorted(set(hard)) if hard else "")
    ok("version.json", ver)
# RTL basics
for f in ("index.html", "command.html", "structure.html"):
    t = rd(os.path.join(P, f)); good = re.search(r"<html[^>]*lang=.ar.", t) and re.search(r"<html[^>]*dir=.rtl.", t) and re.search(r"name=.viewport", t) and re.search(r"<title>[^<]+</title>", t)
    (ok if good else fail)("lang=ar dir=rtl viewport title " + f)
# links: relative href/src must exist
for f in ("index.html", "command.html", "structure.html"):
    t = rd(os.path.join(P, f)); miss = []
    for u in re.findall(r'(?:href|src)="([^"#?]+)', t):
        if re.match(r"(https?:|mailto:|data:|javascript:|//|/)", u) or u in ("./", "") or re.search(r"['+{}$]", u): continue
        if not os.path.exists(os.path.join(P, u)): miss.append(u)
    (ok if not miss else fail)("local links " + f, ",".join(miss[:5]))
# radar schema
rdr = J.get(P + "/radar.json")
if rdr:
    bad = [e for l in rdr.get("teams", {}).values() for e in (l if isinstance(l, list) else []) if not (e.get("repo") and isinstance(e.get("stars"), int))]
    (ok if not bad and rdr.get("teams") else fail)("radar.json schema", "bad rows %d" % len(bad))
# drafts
work = [(f, d) for f, d in J.items() if f.startswith(P + "/work/") and not f.endswith("index.json")]
if work:
    good = [d for f, d in work if d.get("status") == "ok" and (d.get("draft") or "").strip()]
    (ok if good else fail)("drafts with text", "%d of %d" % (len(good), len(work)))
    if rdr and good:
        s, r, top = cilib.repo_share([d["draft"] for d in good], rdr)
        (ok if s <= 0.35 else warn)("draft repetition", "top repo %s in %.0f%% of drafts (limit 35%%) %s" % (r, s * 100, top))
# health counter must be backed by evidence
h = J.get(P + "/health.json")
if h and work:
    ev = sum(1 for f, d in work if d.get("status") == "ok")
    for l in h.get("layers", []):
        if l["name"].startswith("E"):
            (ok if l["running"] <= ev else fail)("health E running <= drafts with status ok", "%s vs %d" % (l["running"], ev))
if "--external" in sys.argv and h:
    for l in h.get("links", []):
        try: st = urllib.request.urlopen(urllib.request.Request(l["url"], headers={"User-Agent": "ci"}), timeout=20).status
        except Exception as e: st = getattr(e, "code", "error")
        (ok if st == 200 else warn)("external " + l["name"], str(st))
md = "## site and data checks\n\n| result | check | detail |\n|---|---|---|\n" + "\n".join("| %s | %s | %s |" % r for r in rows) + "\n\nfailures: %d, warnings: %d\n" % (len(fails), len(warns))
print(md)
if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(md)
sys.exit(1 if fails else 0)
