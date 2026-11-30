"""Guarded draft generation core for class B elements, shared by:
- element-work.yml (sequential): budget = the shared daily usage_lib guard; usage recorded
  into public/usage.json after every call.
- ci/element_action.py (parallel matrix jobs): budget = a per-element slice allocated by the
  plan job so the SUM of slices never exceeds the remaining daily budget; usage recorded into
  a per-job artifact and re-aggregated by the merge job.
The core never exceeds its given budget object. No sends, no publishes.
"""
import datetime
import json
import re
import time
import urllib.error

PROMPT_TMPL = "أنت %s في مكتب رئاسي. اكتب بالعربية البسيطة فقط اعتماداً على البيانات أدناه، ولا تخترع أرقاماً أو حقائق غير موجودة فيها. المهمة: %s\nأنهِ بسطر واحد يبدأ بـ(عيب:) يذكر حدّاً صريحاً في إجابتك.\n\nالبيانات (رادار GitHub):\n%s"


class SliceBudget:
    """Fixed per-element allowance for parallel jobs. Sum of slices <= remaining daily budget."""

    def __init__(self, n):
        self.left = n

    def allow(self, needed=1):
        if self.left >= needed:
            self.left -= needed
            return True, "ok"
        return False, "slice_exhausted"


class UsageBudget:
    """Sequential mode: the shared file-based daily guard (usage_lib)."""

    def __init__(self, usage_lib, reserve=0):
        self.usage_lib = usage_lib
        self.reserve = reserve
        if reserve:
            ok, reason = usage_lib.budget_guard(reserve)
            self.batch_ok, self.batch_reason = ok, reason
        else:
            self.batch_ok, self.batch_reason = True, "ok"

    def allow(self, needed=1):
        if not self.batch_ok:
            return False, self.batch_reason
        return self.usage_lib.budget_guard(needed)


def build_ctx(radar):
    items = []
    for k, v in radar.get("teams", {}).items():
        if isinstance(v, list):
            for e in v[:4]:
                items.append("%s | %s | %s نجمة | %s" % (k, e.get("repo"), e.get("stars"), (e.get("description") or e.get("desc") or "")[:90]))
    return "\n".join(items[:16])


def pick_model(call):
    """call(url) -> parsed JSON. Returns (model_name_or_None, status)."""
    ms = call("https://generativelanguage.googleapis.com/v1beta/models")["models"]
    c = []
    for m in ms:
        mm = re.match(r"models/gemini-(\d+(?:\.\d+)?)-flash-lite$", m["name"])
        if mm and "generateContent" in m.get("supportedGenerationMethods", []):
            c.append((float(mm.group(1)), m["name"]))
    c.sort(reverse=True)
    return (c[0][1] if c else None), ("ok" if c else "no_flash_lite")


def generate_one(eid, code, name, task, pos, radar, model, call, budget, usage_sink, gates_lib,
                 prior, now=None, sleep=time.sleep):
    """One element's guarded draft. usage_sink(usageMetadata_or_None, status_str) after EVERY
    call. prior maps eid -> accepted draft text (for cross-element repetition checks)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    ctx, _used = gates_lib.element_context(radar, pos, eid)
    rec = {"id": eid, "code": code, "name": name, "task": task, "model": model, "at": now.isoformat(), "status": "skipped", "draft": None}
    if not model:
        return rec, 0, 0, 0
    prompt = PROMPT_TMPL % (name, task, ctx)
    calls = ptok = otok = 0
    for wait in (0, 20, 40):
        sleep(wait)
        try:
            okb, why = budget.allow(1)
            if not okb:
                raise RuntimeError(why)
            r = call("https://generativelanguage.googleapis.com/v1beta/%s:generateContent" % model,
                     {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 600}})
            um = r.get("usageMetadata", {})
            usage_sink(um, "ok")
            rec["draft"] = r["candidates"][0]["content"]["parts"][0]["text"]
            ptok += um.get("promptTokenCount", 0)
            otok += um.get("candidatesTokenCount", 0)
            calls += 1
            rec["status"] = "ok"
            break
        except urllib.error.HTTPError as e:
            usage_sink(None, "http_%d" % e.code)
            rec["status"] = "http_%d" % e.code
            if e.code != 429:
                break
        except RuntimeError:
            rec["status"] = "skipped"
            rec["skipped_reason"] = "quota_guard"
            break
        except Exception as e:
            if isinstance(e, (OSError, TimeoutError)):
                usage_sink(None, "error_" + type(e).__name__)
            rec["status"] = "error_" + type(e).__name__
            break
    sleep(6)
    if rec["status"] == "ok" and rec["draft"]:
        iss = gates_lib.check_draft(rec["draft"], task, code, radar)
        rep_bad = any(eid in ids for ids in gates_lib.repetition({**prior, eid: rec["draft"]}).values())
        rec["gate_issues"] = {k: v for k, v in iss.items() if v}
        rec["gate_mode"] = "warn-only"
        if iss["source"] or rep_bad:   # regenerate ONCE, guarded and recorded like any other call
            try:
                okb, why = budget.allow(1)
                if not okb:
                    raise RuntimeError(why)
                r2 = call("https://generativelanguage.googleapis.com/v1beta/%s:generateContent" % model,
                          {"contents": [{"parts": [{"text": prompt + "\nالمستودعات المستهلكة بالفعل: " + ", ".join(sorted({r for t in prior.values() for r in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", t)})) + "\n\nملاحظة: النسخة السابقة خالفت قاعدة المصدر أو كررت مستودعاً. استخدم فقط المستودعات والأرقام الموجودة في البيانات أعلاه."}]}],
                           "generationConfig": {"maxOutputTokens": 600}})
                um2 = r2.get("usageMetadata", {})
                usage_sink(um2, "ok")
                ptok += um2.get("promptTokenCount", 0)
                otok += um2.get("candidatesTokenCount", 0)
                calls += 1
                d2 = r2["candidates"][0]["content"]["parts"][0]["text"]
                i2 = gates_lib.check_draft(d2, task, code, radar)
                rec["regenerated"] = True
                rec["first_draft_issues"] = rec["gate_issues"]
                rec["draft"] = d2
                rec["gate_issues"] = {k: v for k, v in i2.items() if v}
            except RuntimeError:
                rec["skipped_reason"] = "quota_guard"
            except urllib.error.HTTPError as e:
                usage_sink(None, "http_%d" % e.code)
                rec["regen_error"] = "http_%d" % e.code
            except Exception as e:
                if isinstance(e, (OSError, TimeoutError)):
                    usage_sink(None, "error_" + type(e).__name__)
                rec["regen_error"] = type(e).__name__
            sleep(6)
    return rec, calls, ptok, otok
