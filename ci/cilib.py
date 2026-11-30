"""Shared helpers: JSON parsing of model output, daily call budget, per-element data slices, duplicate-share check. Pure python, no model calls."""
import json, re, os, datetime, collections

def parse_json_array(text):
    """Extract a JSON array from model output. Handles code fences, text around the array, and a truncated tail (drops the last cut-off object)."""
    if not text: raise ValueError("empty")
    t = re.sub(r"```(?:json)?", "", text)
    i = t.find("[")
    if i < 0: raise ValueError("no array")
    t = t[i:]
    j = t.rfind("]")
    if j >= 0:
        try: return json.loads(t[:j + 1])
        except ValueError: pass
    # truncated: cut at the last complete object and close the array
    k = t.rfind("}")
    while k > 0:
        try: return json.loads(t[:k + 1] + "]")
        except ValueError: k = t.rfind("}", 0, k)
    raise ValueError("unparseable")

def _read(p):
    try:
        with open(p) as f: return json.load(f)
    except Exception: return {}

class CallBudget:
    """Counts model calls per UTC day in a small JSON file and refuses to go over the cap. Call spend() BEFORE each model call."""
    def __init__(self, path, cap=400, today=None):
        self.path, self.cap = path, cap
        self.today = today or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        d = _read(path)
        self.used = d.get(self.today, 0)
    def left(self): return self.cap - self.used
    def spend(self, n=1):
        if self.used + n > self.cap:
            raise RuntimeError("call budget exceeded: %d used + %d > cap %d" % (self.used, n, self.cap))
        self.used += n
        d = _read(self.path)
        d[self.today] = self.used
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path, "w") as f: json.dump(d, f)

def element_context(radar, index, size=6, per_team=1):
    """Different elements get different slices of the radar (round robin), so drafts stop repeating the same repo.
    index = position of the element (0..n-1). Returns the text block and the list of repos used."""
    rows = []
    for team, lst in radar.get("teams", {}).items():
        if isinstance(lst, list):
            for e in lst: rows.append((team, e))
    if not rows: return "", []
    n = len(rows); start = (index * size) % n
    pick = [rows[(start + k) % n] for k in range(min(size, n))]
    lines = ["%s | %s | %s نجمة | %s" % (t, e.get("repo"), e.get("stars"), (e.get("description") or e.get("desc") or "")[:90]) for t, e in pick]
    return "\n".join(lines), [e.get("repo") for _, e in pick]

def repo_share(drafts, radar):
    """Share of drafts that mention each radar repo. Returns (max_share, repo, counts)."""
    repos = [e["repo"] for l in radar.get("teams", {}).values() if isinstance(l, list) for e in l if e.get("repo")]
    ds = [d for d in drafts if d]
    if not ds: return 0.0, None, {}
    c = collections.Counter()
    for d in ds:
        for r in repos:
            if r.lower() in d.lower(): c[r] += 1
    if not c: return 0.0, None, {}
    r, n = c.most_common(1)[0]
    return n / len(ds), r, dict(c.most_common(5))
