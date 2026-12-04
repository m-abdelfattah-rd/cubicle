import unittest, os, sys, json, tempfile, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exp"))
import usage_lib as U
UTC = datetime.timezone.utc
class Usage(unittest.TestCase):
    def setUp(self): self.p = os.path.join(tempfile.mkdtemp(), "usage.json")
    def test_sum_by_source_equals_calls(self):
        t = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
        for src, n in (("element-work", 5), ("ops-digest", 2)):
            for _ in range(n): U.record_usage(src, {"promptTokenCount": 10, "candidatesTokenCount": 3}, "ok", path=self.p, now=t)
        U.record_usage("element-work", None, "http_429", path=self.p, now=t)
        u = json.load(open(self.p))
        self.assertEqual(sum(s["calls"] for s in u["by_source"].values()), u["gemini"]["calls_today"]); self.assertEqual(u["gemini"]["calls_today"], 8)
        self.assertEqual(u["by_source"]["element-work"]["errors"], 1); self.assertEqual(u["gemini"]["prompt_tokens_today"], 70)
    def test_guard_refuses_past_450(self):
        t = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
        with open(self.p, "w") as f: json.dump({"gemini": {"day": U.today(t), "calls_today": 449}}, f)
        self.assertEqual(U.budget_guard(1, path=self.p, now=t), (True, None))
        self.assertEqual(U.budget_guard(2, path=self.p, now=t), (False, "quota_guard"))
    def test_day_is_pacific(self):
        # 2026-12-01 07:30 UTC is still 2026-11-30 23:30 in Los Angeles; 08:30 UTC is the next Pacific day
        self.assertEqual(U.today(datetime.datetime(2026, 12, 1, 7, 30, tzinfo=UTC)), "2026-11-30")
        self.assertEqual(U.today(datetime.datetime(2026, 12, 1, 8, 30, tzinfo=UTC)), "2026-12-01")
    def test_new_day_resets(self):
        t1 = datetime.datetime(2026, 12, 1, 7, 30, tzinfo=UTC); t2 = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
        U.record_usage("element-work", {}, "ok", path=self.p, now=t1); U.record_usage("element-work", {}, "ok", path=self.p, now=t2)
        u = json.load(open(self.p)); self.assertEqual(u["gemini"]["calls_today"], 1); self.assertEqual(u["gemini"]["calls_total"], 2)
if __name__ == "__main__": unittest.main()
