"""Mock tests for the eval harness: no network, no real model. Skipped when the repo has no eval/ folder (the main repo)."""
import unittest, os, sys, json, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); EVAL = os.path.join(HERE, "..", "eval")
@unittest.skipUnless(os.path.isdir(EVAL), "no eval/ folder here")
class EvalMock(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, EVAL); sys.path.insert(0, HERE)
        import importlib, common, cilib; self.common, self.cilib = common, cilib
        self.tmp = tempfile.mkdtemp()
        common.BUDGET = cilib.CallBudget(os.path.join(self.tmp, "c.json"), cap=3)
        common.time.sleep = lambda s: None
        self.calls = 0
        def fake_http(url, body=None, key=None):
            self.calls += 1; return {"candidates": [{"content": {"parts": [{"text": "ok text"}]}}], "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2}}
        common.http = fake_http
    def test_generate_counts_and_cap(self):
        for _ in range(3): self.assertEqual(self.common.generate("m", "p", "k")["status"], "ok")
        r = self.common.generate("m", "p", "k")
        self.assertEqual(r["status"], "call_cap"); self.assertEqual(self.calls, 3)   # the 4th call never reached the network
    def test_retry_on_429_is_counted(self):
        import urllib.error
        def f(url, body=None, key=None):
            self.calls += 1; raise urllib.error.HTTPError(url, 429, "x", {}, None)
        self.common.http = f
        r = self.common.generate("m", "p", "k"); self.assertEqual(self.calls, 3); self.assertEqual(r["status"], "http_429")
if __name__ == "__main__": unittest.main()
