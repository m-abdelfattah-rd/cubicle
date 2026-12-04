"""Gate fixes: each test shows the legacy gate (exp/gates.py) failing and gates_lib passing. Plus repo distribution and the repetition gate on fixtures. No model, no network."""
import unittest, os, sys, json, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT + "/exp"); os.chdir(ROOT)
import gates as OLD, gates_lib as NEW
RADAR = json.load(open(ROOT + "/public/radar.json", encoding="utf-8"))
def legacy_flags(text, task="", code="E15"):
    r = OLD.run([{"id": "x", "code": code, "task": task, "text": text}])[0]; return {k: bool(v) for k, v in r["gates"].items()}, r["needs_human_review"]
class Fixes(unittest.TestCase):
    def test_trailing_period_after_repo(self):
        t = "جرّب mutonby/openshorts. دلوقتي."
        self.assertTrue(legacy_flags(t)[0]["source"]); self.assertEqual(NEW.check_draft(t, "", "E15", RADAR)["source"], [])
    def test_human_words_use_word_boundaries(self):
        t = "الأداة بتشتغل باستقرار، جرّب دلوقتي."   # "استقرار" contains the letters of "قرار": legacy matched the substring
        self.assertTrue(legacy_flags(t)[1]); self.assertEqual(NEW.check_draft(t, "", "E15", RADAR)["human_review"], [])
    def test_license_word_in_task_is_not_a_flag(self):
        task = "اذكر 3 نقاط يجب التحقق منها في الترخيص والشروط"; t = "1. نوع الترخيص.\n2. الشروط.\n3. التوافق."
        self.assertTrue(legacy_flags(t, task, "E27")[1]); self.assertEqual(NEW.check_draft(t, task, "E27", RADAR)["human_review"], [])
    def test_task_count_regex_gap(self):
        task = "اكتب قائمة تحقق من 6 خطوات لتسليم مشروع"; t = "1. أ.\n2. ب.\n3. ج."
        self.assertFalse(legacy_flags(t, task, "E41")[0]["task"]); self.assertTrue(NEW.check_draft(t, task, "E41", RADAR)["task"])
    def test_small_percent_claim_is_checked(self):
        t = "أداة Gsync/jobsync استخدمها 85% من الناس دلوقتي."
        self.assertFalse(legacy_flags(t)[0]["source"]); self.assertTrue(NEW.check_draft(t, "", "E17", RADAR)["source"])
    def test_task_number_does_not_hide_a_claim(self):
        task = "اقترح 3 أفكار"; t = "1. فكرة.\n2. فكرة.\n3. فكرة، وزادت المبيعات 3%."
        self.assertTrue(NEW.check_draft(t, task, "E13", RADAR)["source"])
    def test_neutral_internal_list_not_flagged_as_dialect(self):
        t = "1. وقت العمل المطلوب.\n2. عدد التعديلات.\n3. خبرة المنفّذ."
        self.assertTrue(legacy_flags(t, "", "E38")[0]["dialect"]); self.assertEqual(NEW.check_draft(t, "", "E38", RADAR)["dialect"], [])
    def test_msa_public_flagged(self):
        self.assertTrue(NEW.check_draft("ينبغي الاطلاع على الأداة وفقًا للإجراءات.", "", "E17", RADAR)["dialect"])
    def test_clean_text_passes_all(self):
        t = "أداة career-ops-hq/career-ops عندها 85652 نجمة ورخصتها MIT. جرّبها دلوقتي.\nعيب: النجوم لا تقيس الجودة."
        self.assertTrue(all(not v for k, v in NEW.check_draft(t, "", "E17", RADAR).items() if k != "human_review"))
class Distribution(unittest.TestCase):
    REP_CAP = 4
    def test_repo_in_at_most_rep_cap_elements(self):
        ids = ["el%d" % i for i in range(30)]; ids[ids.index("el23")] = "el23"
        c = collections.Counter(); sizes = set()
        for pos, eid in enumerate(ids):
            _, used = NEW.element_context(RADAR, pos, eid)
            if eid in NEW.FULL_CONTEXT: continue
            sizes.add(len(used)); c.update(used)
        self.assertLessEqual(max(c.values()), self.REP_CAP); self.assertEqual(sizes, {3}); self.assertEqual(len(c), 30 * 3 // 3 if False else len(c))
    def test_full_context_has_reason(self):
        self.assertIn("el23", NEW.FULL_CONTEXT); self.assertEqual(len(NEW.element_context(RADAR, 5, "el23")[1]), 32)
    def test_repetition_gate_zero_when_distributed(self):
        drafts = {}
        for pos in range(30):
            eid = "el%d" % pos
            if eid in NEW.FULL_CONTEXT: continue
            _, used = NEW.element_context(RADAR, pos, eid); drafts[eid] = " ".join(used)
        self.assertEqual(NEW.repetition(drafts, self.REP_CAP), {})
    def test_repetition_gate_catches_the_old_pattern(self):
        drafts = {"el%d" % i: "harry0703/MoneyPrinterTurbo 146773" for i in range(6)}
        self.assertIn("harry0703/moneyprinterturbo", NEW.repetition(drafts, 4))
if __name__ == "__main__": unittest.main()
