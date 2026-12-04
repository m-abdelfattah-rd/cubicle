"""Keyless public probes for class A elements. Extracted from element-cycle.yml so the
sequential workflow, the parallel workflow and local tests all run the same probe code.
No keys, no sends, no model calls. Fetchers are injectable for offline tests.
"""
import json
import os
import subprocess
import time
import urllib.request
import datetime

R = "m-abdelfattah-rd/"


def _default_get(url):
    t0 = time.time()
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "element-cycle"}), timeout=20)
    b = r.read()
    return r.status, round((time.time() - t0) * 1000), b


def _default_gh(path):
    """Keyless first: public GitHub REST works without auth for public repos (60 req/h).
    Falls back to the gh CLI (CI provides GH_TOKEN) only if the keyless call fails."""
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            "https://api.github.com/" + path,
            headers={"User-Agent": "element-cycle", "Accept": "application/vnd.github+json"}), timeout=30)
        return json.loads(r.read())
    except Exception:
        return json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=40).stdout)


def build_pool(now, get=None, gh=None, root="."):
    """Return POOL dict layer -> list of (name, fn) probes. fn() -> (ok, info)."""
    get = get or _default_get
    gh = gh or _default_gh

    def age_h(f, key="generated_at"):
        t = json.load(open(root + "/" + f))[key]
        return (now - datetime.datetime.fromisoformat(t.replace("Z", "+00:00"))).total_seconds() / 3600

    def fresh(f, max_h):
        def p():
            a = age_h(f)
            return a < max_h, {"age_h": round(a, 1), "max_h": max_h}
        return ("fresh:" + f, p)

    def js(f, key):
        def p():
            d = json.load(open(root + "/" + f))
            v = d[key] if key else d
            return len(v) > 0, {"items": len(v)}
        return ("json:" + f, p)

    def url(u):
        def p():
            s, ms, _ = get(u)
            return s == 200, {"status": s, "ms": ms}
        return ("url:" + u.split("//")[1][:40], p)

    def repo(n):
        def p():
            d = gh("repos/" + R + n)
            a = (now - datetime.datetime.fromisoformat(d["pushed_at"].replace("Z", "+00:00"))).total_seconds() / 86400
            return d.get("archived") is False, {"pushed_days_ago": round(a, 1), "open_issues": d["open_issues_count"], "stars": d["stargazers_count"]}
        return ("repo:" + n, p)

    def wf(n):
        def p():
            r = gh("repos/" + R + "cubicle/actions/workflows/" + n + "/runs?per_page=5&status=completed")["workflow_runs"]
            ok = sum(1 for x in r if x["conclusion"] == "success")
            return len(r) > 0 and ok >= max(1, len(r) - 1), {"runs": len(r), "success": ok}
        return ("workflow:" + n, p)

    def cyc(l):
        def p():
            c = json.load(open(root + "/public/cycles.json"))["layers"][str(l)]
            return c["ok"], {"layer_check": c["ok"]}
        return ("layer-cycle:L%d" % l, p)

    return {
        0: [fresh("public/health.json", 30), url("https://api.aladhan.com/v1/timingsByCity?city=Cairo&country=Egypt&method=5"), cyc(0)],
        1: [js("public/org.json", "agents"), js("public/agents.json", "agents"), repo("cubicle")],
        2: [fresh("public/radar.json", 30), repo("open-ATS"), wf("radar.yml"), js("public/radar.json", "teams")],
        3: [repo("resumatch"), repo("amagi-clipper"), repo("popcaps"), repo("youtube-automation-agent"), js("public/workflows.json", "layers")],
        4: [url("https://m-abdelfattah-rd.github.io/cubicle/"), url("https://m-abdelfattah-rd.github.io/cubicle/structure.html"), wf("pages.yml"), fresh("public/cycles.json", 3)],
        5: [js("public/org.json", "agents"), wf("quality-gate.yml"), wf("ci.yml"), cyc(5)],
        6: [js("public/resources.json", "sources"), js("public/usage.json", "gemini"), cyc(6)],
        7: [repo("open-ATS"), url("https://api.github.com/rate_limit"), cyc(7)],
        8: [fresh("public/digest.json", 30), js("public/resources.json", "routing"), cyc(8)],
        9: [wf("layer-cycle.yml"), wf("office-feed.yml"), wf("ops-digest.yml"), url("https://api.github.com/rate_limit"), fresh("public/cycles.json", 3)],
    }


def _grounded_probes(root):
    """Probes grounded in the role's OWN documented definition (elements-map role text),
    not the prefix heuristic. Only roles whose in-repo text defines a checkable measure."""
    def quota_measure():
        # role و20: daily measure = per-source requests vs budget + error (429) counts
        u = json.load(open(root + "/public/usage.json", encoding="utf-8"))
        g = u.get("gemini", {})
        bs = u.get("by_source", {})
        ok = "calls_today" in g and isinstance(bs, dict)
        return ok, {"calls_today": g.get("calls_today"), "reserved_today": g.get("reserved_today", 0),
                    "sources": {s: {"calls": v.get("calls", 0), "errors": v.get("errors", 0)} for s, v in bs.items()},
                    "errors_total": sum(v.get("errors", 0) for v in bs.values()),
                    "day_timezone": u.get("day_timezone"), "cap": u.get("cap", CAP_NOTE),
                    "measure": "role w20: per-source requests vs budget + error counts"}

    def workflow_catalog():
        # role و21: workflow catalog + scheduled-vs-manual state (run counts need the CI gh token)
        import glob
        wfs = sorted(glob.glob(root + "/.github/workflows/*.yml"))
        cron, dispatch_only = [], 0
        for f in wfs:
            t = open(f, encoding="utf-8").read()
            if "schedule:" in t:
                cron.append(os.path.basename(f))
            else:
                dispatch_only += 1
        return len(wfs) > 0, {"workflows": len(wfs), "with_cron": cron, "dispatch_only": dispatch_only,
                              "measure": "role w21: catalog + scheduled vs manual; success/fail counts need CI"}

    def container_w3():
        # role و3: container of exactly 3 named sub-units; measure = completeness
        m = json.load(open(root + "/public/elements-map.json", encoding="utf-8"))
        entries = m["elements"] if isinstance(m, dict) and "elements" in m else m
        codes = {e.get("code") for e in entries}
        need = ["و3-إ", "و3-ك", "و3-ف"]
        missing = [c for c in need if c not in codes]
        return not missing, {"sub_units": need, "missing": missing, "measure": "role w3: container completeness"}

    return {"op24": ("grounded:quota-measure", quota_measure),
            "op25": ("grounded:workflow-catalog", workflow_catalog),
            "op3": ("grounded:container-w3", container_w3)}


CAP_NOTE = 450


def probe_for(element, now, get=None, gh=None, root="."):
    """Run the probe for one class A element dict {id, layer, k}. Returns (name, ok, info).
    Elements with a role-text-grounded definition use their own probe, not the layer pool."""
    grounded = _grounded_probes(root).get(element["id"])
    if grounded:
        name, fn = grounded
    else:
        pool = build_pool(now, get=get, gh=gh, root=root)[element["layer"]]
        name, fn = pool[element["k"] % len(pool)]
    try:
        ok, info = fn()
    except Exception as ex:
        ok, info = False, {"error": type(ex).__name__}
    return name, bool(ok), info


def run_all(now=None, get=None, gh=None, root="."):
    """Sequential pass over all class A elements; same selection as element-cycle.yml."""
    import elements_registry

    now = now or datetime.datetime.now(datetime.timezone.utc)
    out = {}
    for e in elements_registry.load_a(root):
        name, ok, info = probe_for(e, now, get=get, gh=gh, root=root)
        out[e["id"]] = {"probe": name, "ok": ok, "info": info, "at": now.isoformat()}
    return out
