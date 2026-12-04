"""Draft validator v2 (rules only, no model). check(text, task, radar, source="", other_tasks=()) -> dict of findings.
Differences from v1 (eval/score_rules.py): exact-token number match, license family match plus per-repo and 'all repos' license claims,
task-mismatch flag by keyword overlap. Wrong-question detection is heuristic; a model or human is still needed for it."""
import re, json
DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PRAISE = ["ممتاز", "مشهور", "يتصدر", "الأفضل", "أفضل", "الأشهر", "الأقوى", "الأسرع", "رائد", "لا منافس", "مضمون", "بلا منافس"]
LICENSE_NAMES = ["AGPL", "LGPL", "GPL", "MPL", "Apache", "MIT", "BSD", "ISC", "Unlicense"]
ALLWORDS = ["لكل", "جميع", "كل المستودعات", "كلها", "all repos", "all of them"]
def norm(t): return (t or "").translate(DIG)
def _lic_family(s):
    s = (s or "").upper()
    for n in ("AGPL", "LGPL", "GPL", "MPL", "APACHE", "MIT", "BSD", "ISC", "UNLICENSE"):
        if s.startswith(n): return n
    return None
def _numtokens(t): return {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*\d|\d", norm(t))}
def _words(t): return {w for w in re.findall(r"[\u0621-\u064A]{4,}", t or "") if not w.startswith("ال") or len(w) > 6}
def radar_facts(radar):
    repos, lic, stars = {}, {}, []
    for lst in radar.get("teams", {}).values():
        if not isinstance(lst, list): continue
        for e in lst:
            if not e.get("repo"): continue
            r = str(e["repo"]).lower(); repos[r] = e; lic[r] = _lic_family(e.get("license"))
            if isinstance(e.get("stars"), int): stars.append(e["stars"])
    derived = set()
    if stars:
        derived = {str(len(stars)), str(sum(stars)), str(max(stars)), str(min(stars)), str(round(sum(stars) / len(stars))), "%.1f" % (sum(stars) / len(stars)), str(len(radar.get("teams", {})))}
        ctx = []   # the slice the generator is shown: first 4 per team, first 16 overall
        for lst in radar.get("teams", {}).values():
            if isinstance(lst, list): ctx += [e["stars"] for e in lst[:4] if isinstance(e.get("stars"), int)]
        ctx = ctx[:16]
        if ctx: derived |= {"%.1f" % (sum(ctx) / len(ctx)), str(round(sum(ctx) / len(ctx))), str(sum(ctx)), str(max(ctx)), str(min(ctx)), str(len(ctx))}
        for k in (4, 5, 6, 8, 10, 16):   # means over the first k as the element-work context uses
            s = stars[:k]
            if s: derived |= {"%.1f" % (sum(s) / len(s)), str(round(sum(s) / len(s))), str(sum(s)), str(len(s))}
    return repos, lic, derived
def expected_count(task):
    m = re.search(r"(\d+)\s+(?:اتجاهات|كلمات|خطافات|احتياجات|عناصر|ردود|مؤشرات|نقاط|أعمدة|خطوات|مشاهد|معايير|عوامل|عناوين|مخاطر|باقات)", norm(task))
    return int(m.group(1)) if m else None
def check(text, task="", radar=None, source="", other_tasks=()):
    radar = radar or {}; repos, lic, derived = radar_facts(radar)
    t = text or ""; src = source or ""
    allowed = _numtokens(json.dumps(radar, ensure_ascii=False)) | _numtokens(src) | derived | _numtokens(task)
    body = re.sub(r"(?m)^\s*\d+\s*[.)\-]\s+", "", norm(t)); body = re.sub(r"[A-Za-z_]+\d+[\w]*|\d+[A-Za-z_]+\w*", " ", body)
    unsup_n = sorted(n for n in _numtokens(body) if (len(n) >= 3 or "." in n) and n not in allowed and n != "2026")
    found = {r.lower() for r in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", norm(t)) if len(r) > 5 and not r.startswith(".")}
    unsup_r = sorted(r for r in found if r not in repos and r not in norm(src).lower())
    lic_bad = []
    radar_fams = {f for f in lic.values() if f}
    for line in t.split("\n"):
        fams = {_lic_family(l) for l in LICENSE_NAMES if re.search(r"(?<![A-Za-z])" + l + r"(?![A-Za-z])", norm(line))}
        fams.discard(None)
        for f in fams:
            if f not in radar_fams and not re.search(r"(?<![A-Za-z])" + f + r"(?![A-Za-z])", norm(src)): lic_bad.append(f)
            lr = [r.lower() for r in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", norm(line))]
            for r in lr:
                if r in lic and lic[r] and lic[r] != f: lic_bad.append("%s!=%s(%s)" % (f, lic[r], r))
            if any(w in line for w in ALLWORDS) and len(radar_fams) > 1 and not lr: lic_bad.append("%s claimed for all but radar has %s" % (f, "/".join(sorted(radar_fams))))
    task_flag = None
    if task and text:
        tw = _words(task); own = len(tw & _words(t)) / max(1, len(tw))
        best = max((len(_words(o) & _words(t)) / max(1, len(_words(o))) for o in other_tasks if o != task), default=0)
        if best > own + 0.15 and best >= 0.3: task_flag = {"own": round(own, 2), "other": round(best, 2)}
    lines = [l for l in t.split("\n") if re.match(r"\s*(\d+\s*[.)]|[-•*])\s+\S", norm(l))]
    exp = expected_count(task)
    m = {"unsupported_numbers": unsup_n, "unsupported_repos": unsup_r, "license_problems": sorted(set(lic_bad)),
         "praise_words": [w for w in PRAISE if w in t], "task_mismatch": task_flag,
         "item_count_ok": None if (exp is None or not lines) else len(lines) == exp,
         "latin_glued": bool(re.search(r"[\u0621-\u064A][A-Za-z]{1,2}(?![A-Za-z])|(?<![A-Za-z])[A-Za-z]{1,2}[\u0621-\u064A]", t)),
         "tatweel": bool(re.search(r"[\u0621-\u064A]\u0640[\u0621-\u064A]", t)), "empty": not t.strip()}
    m["critical"] = bool(unsup_n or unsup_r or lic_bad or m["empty"] or task_flag or m["praise_words"])
    return m
