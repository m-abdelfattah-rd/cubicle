"""Shared draft-quality gates (rules only, no model, WARN-ONLY: they never block or edit a draft). check_draft(text, task, code, radar=None) -> {gate: [issues]}.
Used by element-work (flag + one regeneration), by exp/eval_gates.py (measurement) and by tests. Replaces the logic duplicated in exp/gates.py (kept as the 'legacy' baseline)."""
import json, re, os, collections
AR = r"\u0621-\u064A"
DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PUBLIC = {"E5", "E8", "E15", "E16", "E17", "E22", "E23", "E38"}   # public-facing roles: Egyptian dialect expected
EGY = ["مش", "دي", "ده", "دا", "بتاع", "بتاعت", "عشان", "كده", "إزاي", "ازاي", "فيه", "بيبدأ", "بتعمل", "اللي", "لسه", "خلي", "وفر", "وفّر", "دلوقتي", "النهارده", "النهاردة", "عايز", "عايزة",
       "حاجة", "كمان", "برضه", "أوي", "بقى", "يعني", "إيه", "ايه", "ليه", "فين", "شوف", "جرّب", "هتعمل", "هيساعد", "هتلاقي", "بيساعدك", "بتدوّر", "ينفعك", "قوي", "طب", "دول", "كدا"]
EGY_STRICT = [w for w in EGY if w not in ("جرّب", "فيه", "قوي", "يعني", "شوف")]   # words that also appear in neutral Arabic do not count towards "too colloquial"
MSA = ["ينبغي", "يُستحسن", "يستحسن", "يرجى", "يُنصح", "ينصح", "نوصي", "يلزم", "وفقًا", "وفقا", "يمكن للمستخدم", "الاطلاع"]
BAD_WORDS = ["فبركة"]
CLAIM_WORDS = ["ممتاز", "مشهور", "يتصدر", "الأفضل", "الأشهر", "الأقوى", "الأسرع", "رائد", "الأنسب", "أفضل", "لا منافس", "مضمون"]
HUMAN_WORDS = ["تسويق", "أمن", "لون", "ألوان", "ذوق", "معرفة عامة", "قرار", "محامي", "قانوني"]
COUNT_NOUNS = r"(?:اتجاهات|اتجاه|كلمات|خطافات|احتياجات|عناصر|ردود|مؤشرات|نقاط|أعمدة|خطوات|مشاهد|معايير|عوامل|عناوين|مخاطر|باقات|عنوانين|أسباب|أفكار|مراحل)"
LIC_FAMILIES = ["AGPL", "LGPL", "GPL", "MPL", "Apache", "MIT", "BSD", "ISC", "Unlicense"]
ALLWORDS = ["لكل", "جميع", "كل المستودعات", "كلها"]
_radar = None
def default_radar():
    global _radar
    if _radar is None:
        with open("public/radar.json", encoding="utf-8") as f: _radar = json.load(f)
    return _radar
def _fam(s):
    s = (s or "").upper()
    for n in ("AGPL", "LGPL", "GPL", "MPL", "APACHE", "MIT", "BSD", "ISC", "UNLICENSE"):
        if s.startswith(n): return n
def facts(radar):
    repos, fams, stars = {}, set(), []
    for lst in radar.get("teams", {}).values():
        if not isinstance(lst, list): continue
        for e in lst:
            if e.get("repo"):
                repos[str(e["repo"]).lower()] = e; f = _fam(e.get("license"))
                if f: fams.add(f)
                if isinstance(e.get("stars"), int): stars.append(e["stars"])
    nums = {x.replace(",", "") for x in re.findall(r"\d[\d,]*\.?\d*\d|\d", json.dumps(radar, ensure_ascii=False))}
    if stars:
        nums |= {str(len(stars)), str(sum(stars)), str(max(stars)), str(min(stars)), str(round(sum(stars) / len(stars))), "%.1f" % (sum(stars) / len(stars)), str(len(radar.get("teams", {})))}
    return repos, fams, nums
def words(t): return re.findall(r"[\w\u0600-\u06FF'-]+", t)
def _wb(w):   # whole-word match for Arabic with optional clitic prefixes (و ف ب ل ك ال بال لل وال)
    return re.compile(r"(?<![%s])(?:[وفبلك]{0,2}(?:ال)?)%s(?![%s])" % (AR, re.escape(w), AR))
def strip_noise(t, task=""):
    tt = t.translate(DIG)
    tt = re.sub(r"(?m)^\s*\d+\s*[.)\-]\s+", "", tt)                       # list numbering
    tt = re.sub(r"[A-Za-z_]+\d+[A-Za-z_\d]*|\d+[A-Za-z_]+[\w]*", " ", tt)   # identifiers such as el10, f52_channels
    for n in set(re.findall(r"\d[\d,.]*\d|\d", (task or "").translate(DIG))):   # numbers the task itself states: skipped only when they are not claims (<= 2 digits, no % after them)
        if len(n) <= 2: tt = re.sub(r"(?<![\d.,])" + re.escape(n) + r"(?![\d%.,]|\s*%|\s*(?:نجمة|نجوم|بالمئة))", " ", tt)
    return tt
def gate_source(t, task, radar):
    repos, fams, rnums = facts(radar); issues = []; tt = strip_noise(t, task)
    for m in {x.rstrip(".,-") for x in re.findall(r"[\w.-]+/[\w.-]+", tt)}:   # a sentence-final "." is not part of the repo name
        if m.startswith(".") or ("." in m and not re.search(r"[A-Za-z]", m.split("/")[0])): continue
        if m.lower() not in repos and re.search(r"[A-Za-z]", m) and len(m) > 5: issues.append("repo not in radar: " + m)
    for n in set(re.findall(r"\d[\d,.]*\d|\d", tt)):
        v = n.replace(",", "").rstrip(".")
        claim = bool(re.search(re.escape(n) + r"\s*(?:%|بالمئة|نجمة|نجوم|stars)", tt))   # short numbers count when they are claims
        if (len(v) >= 3 or "." in v or claim) and v not in rnums and v != "2026": issues.append("number not in radar: " + v)
    for line in t.split("\n"):
        ls = {f for f in LIC_FAMILIES if re.search(r"(?<![A-Za-z])" + f + r"(?![A-Za-z])", line)}
        ls = {_fam(f) for f in ls}; ls.discard(None)
        for f in ls:
            if f not in fams: issues.append("license not in radar: " + f)
            elif any(w in line for w in ALLWORDS) and len(fams) > 1: issues.append("license %s claimed for all repos but radar has %s" % (f, "/".join(sorted(fams))))
    return sorted(set(issues))
def gate_task(t, task):
    issues = []; tt = strip_noise(t, "")
    if re.search(r"(بلا|بدون|دون ذكر) (أي )?(أرقام|ارقام)", task or "") and re.search(r"\d", tt): issues.append("numbers present but task forbids numbers")
    m = re.search(r"(\d+) كلمة كحد أقصى", task or "")
    if m and len(words(t)) > int(m.group(1)) + 5: issues.append("too long: %d words > %s" % (len(words(t)), m.group(1)))
    m = re.search(r"(\d+)\s+" + COUNT_NOUNS, (task or "").translate(DIG))
    if m and not re.search(r"(سطران|سطرين) لكل", task or ""):
        n = int(m.group(1)); items = [l for l in t.split("\n") if re.match(r"\s*(\d+\s*[.)]|[-•*])\s*\S", l.translate(DIG))]
        if items and len(items) != n: issues.append("asked %d items, found %d" % (n, len(items)))
    if not (t or "").strip(): issues.append("empty")
    return issues
def gate_spell(t):
    issues = []
    if re.search(r"[%s][A-Za-z]{1,2}(?![A-Za-z])|(?<![A-Za-z])[A-Za-z]{1,2}[%s]" % (AR, AR), t): issues.append("stray latin letters glued to arabic")
    if re.search(r"(?<![%s])[%s]{3,}(?:[\u064B-\u0652])*[A-Za-z]{3,}" % (AR, AR), t): issues.append("arabic word glued to latin word")
    if re.search(r"[%s]\u0640[%s]" % (AR, AR), t): issues.append("tatweel inside arabic word")
    if re.search(r"\S  +\S", t): issues.append("double spaces")
    for w in BAD_WORDS:
        if w in t: issues.append("wrong word: " + w)
    for w in re.findall(r"[\u0600-\u06FF]+", re.sub(r"[\u064B-\u0652]", "", t)):
        if len(w) > 14: issues.append("possibly glued word: " + w)
    return issues
def _count(t, lst): return sum(1 for w in lst if re.search(r"(?<![%s])%s(?![%s])" % (AR, re.escape(w), AR), t))
def gate_dialect(t, code):
    n = _count(t, EGY); strict = _count(t, EGY_STRICT)
    if code in PUBLIC and n < 1 and _count(t, MSA): return ["public text in formal MSA phrasing, no Egyptian markers"]
    if code not in PUBLIC and strict > 4: return ["internal analysis too colloquial (%d markers)" % strict]
    return []
def human(t, task):
    tk = task or ""
    hits = [w for w in HUMAN_WORDS if _wb(w).search(t) and not _wb(w).search(tk)]
    return hits + ["claim word: " + w for w in CLAIM_WORDS if _wb(w).search(t)]
def check_draft(text, task="", code="", radar=None):
    radar = radar or default_radar()
    return {"source": gate_source(text, task, radar), "task": gate_task(text, task), "spelling": gate_spell(text), "dialect": gate_dialect(text, code), "human_review": human(text, task)}
def repetition(drafts, cap=4):
    """drafts: {id: text}. Returns {entity: [ids]} for repos or big numbers that appear in more than `cap` drafts."""
    owners = collections.defaultdict(set)
    for i, t in drafts.items():
        tt = (t or "").translate(DIG)
        for e in {m.lower() for m in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", tt) if len(m) > 5} | set(re.findall(r"\b\d{4,}\b", tt)): owners[e].add(i)
    return {e: sorted(v) for e, v in owners.items() if len(v) > cap}
FULL_CONTEXT = {"el23": "needs the whole list: count, average, highest and lowest across all repos"}
def element_context(radar, pos, eid=None, size=3):
    """3 repos per element by deterministic rotation over the radar rows, so each repo lands in about size*N/rows elements (<= REP_CAP).
    Elements that need the whole picture (FULL_CONTEXT) get all rows, with the reason stated in code."""
    rows = [(t, e) for t, l in radar.get("teams", {}).items() if isinstance(l, list) for e in l]
    if not rows: return "", []
    pick = rows if (eid in FULL_CONTEXT) else [rows[(pos * size + k) % len(rows)] for k in range(min(size, len(rows)))]
    return "\n".join("%s | %s | %s نجمة | %s" % (t, e.get("repo"), e.get("stars"), (e.get("description") or e.get("desc") or "")[:90]) for t, e in pick), [e.get("repo") for _, e in pick]
