"""Runs the real element-work script with a fake Gemini (no network, no key). Proves: usage by_source equals real calls, the 450 guard stops generation, drafts differ per element."""
import unittest, os, sys, json, io, re, tempfile, textwrap, shutil, datetime, urllib.request, urllib.error, time, glob
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/exp")
def script():
    s = open(os.path.join(ROOT, ".github/workflows/element-work.yml"), encoding="utf-8").read()
    return textwrap.dedent(s.split("python3 - <<'PY'\n")[1].split("\n          PY")[0])
class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
class EW(unittest.TestCase):
    def run_script(self, usage=None, fail429=False, texts=None):
        d = tempfile.mkdtemp(); os.makedirs(d + "/public"); shutil.copy(ROOT + "/public/radar.json", d + "/public/radar.json")
        shutil.copy(ROOT + "/public/elements-b.json", d + "/public/elements-b.json")
        shutil.copytree(ROOT + "/ci", d + "/ci"); shutil.copytree(ROOT + "/exp", d + "/exp")
        if usage is not None:
            with open(d + "/public/usage.json", "w") as f: json.dump(usage, f)
        calls = {"n": 0, "prompts": []}
        def fake(req, timeout=None):
            u = req.full_url
            if u.endswith("/models"): return FakeResp(json.dumps({"models": [{"name": "models/gemini-9.9-flash-lite", "supportedGenerationMethods": ["generateContent"]}]}).encode())
            calls["n"] += 1; calls["prompts"].append(json.loads(req.data)["contents"][0]["parts"][0]["text"])
            if fail429: raise urllib.error.HTTPError(u, 429, "quota", {}, None)
            txt = texts(calls["n"], json.loads(req.data)["contents"][0]["parts"][0]["text"]) if texts else "مسودة\nعيب: حد"
            return FakeResp(json.dumps({"candidates": [{"content": {"parts": [{"text": txt}]}}], "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}).encode())
        old = (urllib.request.urlopen, time.sleep, os.getcwd(), sys.path[:]); urllib.request.urlopen = fake; time.sleep = lambda s: None
        os.chdir(d); os.environ["GEMINI_API_KEY"] = "fake-key-for-mock"
        try: exec(compile(script(), "element-work", "exec"), {"__name__": "__main__"})
        finally: urllib.request.urlopen, time.sleep = old[0], old[1]; os.chdir(old[2]); sys.path[:] = old[3]
        return d, calls
    def test_usage_matches_calls_and_contexts_differ(self):
        d, calls = self.run_script()
        u = json.load(open(d + "/public/usage.json"))
        self.assertEqual(calls["n"], 30); self.assertEqual(u["by_source"]["element-work"]["calls"], 30); self.assertEqual(u["gemini"]["calls_today"], 30)
        ctxs = {re.sub(r"^.*?البيانات \(رادار GitHub\):\n", "", p, flags=re.S) for p in calls["prompts"]}
        self.assertGreater(len(ctxs), 10)   # per-element slices, not one shared context
    def test_guard_stops_at_450(self):
        import usage_lib
        t = datetime.datetime.now(datetime.timezone.utc)
        d, calls = self.run_script(usage={"gemini": {"day": usage_lib.today(t), "calls_today": 449}})
        self.assertEqual(calls["n"], 0)   # entire bounded batch is refused before the first call
        second = json.load(open(d + "/public/work/el8.json"))
        self.assertEqual(second["skipped_reason"], "quota_guard")
    def test_429_is_recorded(self):
        d, calls = self.run_script(fail429=True)
        u = json.load(open(d + "/public/usage.json")); self.assertEqual(u["by_source"]["element-work"]["errors"], u["by_source"]["element-work"]["calls"]); self.assertGreaterEqual(calls["n"], 1)
    def test_regenerates_once_on_source_failure(self):
        def texts(n, prompt):   # first reply of the run cites a repo that is not in the radar; every later reply is clean
            return "جرّب octo/not-in-radar دلوقتي.\nعيب: حد" if n == 1 else "مسودة نضيفة دلوقتي.\nعيب: حد"
        d, calls = self.run_script(texts=texts)
        u = json.load(open(d + "/public/usage.json")); el8 = json.load(open(d + "/public/work/el8.json"))
        self.assertTrue(el8["regenerated"]); self.assertEqual(el8["gate_issues"], {}); self.assertTrue(el8["first_draft_issues"]["source"])
        self.assertEqual(calls["n"], 31); self.assertEqual(u["by_source"]["element-work"]["calls"], 31)   # 30 drafts + exactly one regeneration, all recorded
if __name__ == "__main__": sys.path.insert(0, ROOT + "/exp"); unittest.main()
