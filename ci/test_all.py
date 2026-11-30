import unittest, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cilib as L, draftcheck as D
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exp")); import gates_lib as G

RADAR = {"teams": {"t1": [{"repo": "acme/alpha", "stars": 1000, "license": "MIT", "description": "alpha tool"},
                          {"repo": "acme/beta", "stars": 3000, "license": "Apache-2.0", "description": "beta tool"}],
                    "t2": [{"repo": "foo/gamma", "stars": 500, "license": "GPL-3.0", "description": "gamma"},
                           {"repo": "foo/delta", "stars": 250, "license": "AGPL-3.0", "description": "delta"}]}}
TASK = "اقترح 3 ردود تعليقات محترمة قصيرة على أسئلة متوقعة عن أداة من القائمة"
GOOD = "1. رد عن acme/alpha وله 1000 نجمة.\n2. رد عن acme/beta وله 3000 نجمة.\n3. رد عن foo/gamma وله 500 نجمة.\nعيب: الأرقام نجوم فقط."

def planted():
    return {
     "invented_number": GOOD.replace("1000 نجمة", "1000 نجمة وزاد 340%"),
     "repo_missing": GOOD.replace("acme/alpha", "octo/hello-world"),
     "praise": GOOD + "\nوهي أفضل أداة ولا منافس لها.",
     "wrong_license_all": GOOD + "\nالترخيص: GPL-3.0 لكل المستودعات المذكورة.",
     "wrong_license_repo": GOOD + "\nacme/alpha ترخيصه Apache.",
     "license_not_in_radar": GOOD + "\nالترخيص: BSD.",
     "typo_glue": GOOD.replace("رد عن", "ردok عن", 1),
     "typo_tatweel": GOOD.replace("محترمة", "محـترمة") + " محـترمة",
     "empty": "  ",
    }

class Validator(unittest.TestCase):
    def test_good_passes(self):
        m = D.check(GOOD, TASK, RADAR); self.assertFalse(m["critical"], m)
    def test_planted_recall(self):
        hits = 0; ps = planted()
        for k, t in ps.items():
            m = D.check(t, TASK, RADAR); flagged = m["critical"] or m["latin_glued"] or m["tatweel"]
            hits += flagged; self.assertTrue(flagged, k)
        self.assertGreaterEqual(hits / len(ps), 0.9)
    def test_no_substring_leniency(self):
        # 340 must not pass just because "3405" or "13400" appears in the radar
        r = json.loads(json.dumps(RADAR)); r["teams"]["t1"][0]["stars"] = 13405
        m = D.check("عدد 340 نجمة", "", r); self.assertEqual(m["unsupported_numbers"], ["340"])
    def test_license_substring(self):
        r = {"teams": {"t": [{"repo": "a/b1", "stars": 1, "license": "MIT"}]}}
        m = D.check("الترخيص GPL", "", r); self.assertTrue(m["license_problems"])
    def test_mean_is_allowed(self):
        m = D.check("المتوسط 1187.5", "", RADAR); self.assertEqual(m["unsupported_numbers"], [])
    def test_arabic_digits(self):
        m = D.check("عدد ٣٤٠٠ نجمة", "", RADAR); self.assertEqual(m["unsupported_numbers"], ["3400"])
    def test_task_mismatch(self):
        other = "قارن بين منصتين مناسبتين لنشر محتوى واذكر شرطاً عملياً لكل منصة"
        t = "منصتين مناسبتين لنشر محتوى: يوتيوب وفيسبوك. شرطاً عملياً لكل منصة هو جودة الفيديو."
        m = D.check(t, TASK, RADAR, other_tasks=[TASK, other]); self.assertTrue(m["task_mismatch"])

class Parsing(unittest.TestCase):
    def test_plain(self): self.assertEqual(L.parse_json_array('[{"id":"a"}]'), [{"id": "a"}])
    def test_fenced(self): self.assertEqual(L.parse_json_array('```json\n[{"id":"a"},{"id":"b"}]\n```'), [{"id": "a"}, {"id": "b"}])
    def test_text_around(self): self.assertEqual(len(L.parse_json_array('Here it is: [{"id":"a"}] done.')), 1)
    def test_truncated(self):
        r = L.parse_json_array('[{"id":"a","reason":"x"},{"id":"b","reason":"cut off'); self.assertEqual([x["id"] for x in r], ["a"])
    def test_inner_brackets(self): self.assertEqual(L.parse_json_array('[{"id":"a","reason":"[x]"}]')[0]["reason"], "[x]")
    def test_empty_raises(self):
        for bad in ("", None, "no json here"):
            with self.assertRaises(ValueError): L.parse_json_array(bad)

class Budget(unittest.TestCase):
    def test_cap(self):
        with tempfile.TemporaryDirectory() as d:
            b = L.CallBudget(os.path.join(d, "c.json"), cap=3, today="2026-01-01")
            b.spend(); b.spend(2)
            with self.assertRaises(RuntimeError): b.spend()
            self.assertEqual(L.CallBudget(os.path.join(d, "c.json"), cap=3, today="2026-01-01").left(), 0)   # persisted
            self.assertEqual(L.CallBudget(os.path.join(d, "c.json"), cap=3, today="2026-01-02").left(), 3)   # new day resets

class Dedupe(unittest.TestCase):
    def test_context_differs(self):
        big = {"teams": {"t%d" % i: [{"repo": "o/r%d_%d" % (i, j), "stars": 1, "description": "d"} for j in range(8)] for i in range(4)}}
        seen = [tuple(G.element_context(big, k)[1]) for k in range(6)]
        self.assertEqual(len(set(seen)), 6)
    def test_share(self):
        s, r, _ = L.repo_share(["acme/alpha x", "acme/alpha y", "foo/gamma z", "none"], RADAR); self.assertEqual((s, r), (0.5, "acme/alpha"))
    def test_share_empty(self): self.assertEqual(L.repo_share([], RADAR)[0], 0.0)

if __name__ == "__main__": unittest.main()
