"""Central Gemini usage record. record_usage(source, usageMetadata, status) after EVERY call (success or error), budget_guard(needed) BEFORE a batch.
Writes public/usage.json. The day is computed in America/Los_Angeles (the free-tier quota resets at midnight Pacific). No network, no model calls here."""
import json, os, datetime
from zoneinfo import ZoneInfo
PATH = "public/usage.json"; CAP = 450   # stay under the 500/day free limit with a margin
LA = ZoneInfo("America/Los_Angeles")
WIRED = ["element-work", "ops-digest"]   # sources that call record_usage; anything else is NOT measured
def today(now=None): return (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(LA).strftime("%Y-%m-%d")
def _load(path):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except Exception: return {}
def _fresh(u, day):
    g = u.setdefault("gemini", {})
    if g.get("day") != day:
        g.update({"day": day, "calls_today": 0, "prompt_tokens_today": 0, "output_tokens_today": 0}); u["by_source"] = {}
    for k in ("calls_today", "prompt_tokens_today", "output_tokens_today"): g.setdefault(k, 0)
    u.setdefault("by_source", {})
    return g
def record_usage(source, usage_metadata=None, status="ok", model=None, path=PATH, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc); u = _load(path); g = _fresh(u, today(now)); um = usage_metadata or {}
    pt, ot = int(um.get("promptTokenCount", 0) or 0), int(um.get("candidatesTokenCount", 0) or 0)
    s = u["by_source"].setdefault(source, {"calls": 0, "errors": 0, "prompt_tokens": 0, "output_tokens": 0})
    s["calls"] += 1; s["errors"] += 0 if status == "ok" else 1; s["prompt_tokens"] += pt; s["output_tokens"] += ot
    g["calls_today"] += 1; g["calls_total"] = g.get("calls_total", 0) + 1; g["prompt_tokens_today"] += pt; g["output_tokens_today"] += ot
    g["last_status"] = status; g["last_run"] = now.isoformat()
    if model: g["model"] = model
    u["day_timezone"] = "America/Los_Angeles"; u["wired_sources"] = WIRED
    u["note"] = "by_source counts only wired sources; other workflows are not measured (غير مقاس)"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: json.dump(u, f, ensure_ascii=False, indent=1)
    return u
def budget_guard(needed=1, cap=CAP, path=PATH, now=None):
    """(allowed, reason). Refuses when calls_today + needed > cap. Reason 'quota_guard' goes in the draft's skipped_reason."""
    u = _load(path); g = _fresh(u, today(now)); used = g.get("calls_today", 0)
    return (True, None) if used + needed <= cap else (False, "quota_guard")

def reserve(source, n, cap=CAP, path=PATH, now=None, expected_calls_today=None):
    """Charge n calls upfront (parallel-run reservation). Refuses if it would pass the cap.
    Crash-safe: if the run dies before settling, the reservation stays charged, so the daily
    cap can never be exceeded; unused calls are refunded only by settle().
    expected_calls_today: conditional commit - refuse when the on-disk value no longer matches
    what the planner computed from (stale snapshot; a rival reservation landed meanwhile)."""
    if n <= 0: return True
    now = now or datetime.datetime.now(datetime.timezone.utc); u = _load(path); g = _fresh(u, today(now))
    if expected_calls_today is not None and g.get("calls_today", 0) != expected_calls_today:
        return False  # stale snapshot: caller must re-read, recompute, retry
    if g.get("calls_today", 0) + n > cap: return False
    s = u["by_source"].setdefault(source, {"calls": 0, "errors": 0, "prompt_tokens": 0, "output_tokens": 0})
    s["reserved"] = s.get("reserved", 0) + n
    g["calls_today"] += n; g["reserved_today"] = g.get("reserved_today", 0) + n
    g["last_run"] = now.isoformat()
    with open(path, "w", encoding="utf-8") as f: json.dump(u, f, ensure_ascii=False, indent=1)
    return True

def settle(source, reserved, actual_records, withheld=0, fold=True, path=PATH, now=None):
    """Close a reservation: refund the unspent part and fold real per-call statuses/tokens
    into by_source. actual_records: [{usageMetadata, status}] proven by artifacts.
    withheld: calls with NO artifact (e.g. failed upload) — never refunded (conservative)."""
    now = now or datetime.datetime.now(datetime.timezone.utc); u = _load(path); g = _fresh(u, today(now))
    s = u["by_source"].setdefault(source, {"calls": 0, "errors": 0, "prompt_tokens": 0, "output_tokens": 0})
    actual = len(actual_records)
    refund = max(0, reserved - actual - withheld)
    g["calls_today"] = max(0, g.get("calls_today", 0) - refund)
    g["reserved_today"] = max(0, g.get("reserved_today", 0) - reserved)
    s["reserved"] = max(0, s.get("reserved", 0) - reserved)
    if fold:
        s["calls"] += actual
        for r in actual_records:
            um = r.get("usageMetadata") or {}
            s["prompt_tokens"] += int(um.get("promptTokenCount", 0) or 0)
            s["output_tokens"] += int(um.get("candidatesTokenCount", 0) or 0)
            if r.get("status") != "ok": s["errors"] += 1
            g["prompt_tokens_today"] += int(um.get("promptTokenCount", 0) or 0)
            g["output_tokens_today"] += int(um.get("candidatesTokenCount", 0) or 0)
    g["last_run"] = now.isoformat()
    with open(path, "w", encoding="utf-8") as f: json.dump(u, f, ensure_ascii=False, indent=1)
    return refund

def reservation_outstanding(source, path=PATH):
    """Charged-but-unsettled calls for a source. Parallel jobs must refuse to call without one."""
    u = _load(path)
    return u.get("by_source", {}).get(source, {}).get("reserved", 0)
