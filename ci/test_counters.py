import unittest, os, sys, json, tempfile, datetime, subprocess, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE); import feed_counters as F
NOW = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=datetime.timezone.utc)
def mk(statuses, gates=None, old=()):
    d = tempfile.mkdtemp(); os.makedirs(d + "/public/work"); os.makedirs(d + "/public/work-reviewed")
    for i, (st, draft) in enumerate(statuses):
        at = (NOW - datetime.timedelta(hours=2)).isoformat()
        json.dump({"id": "el%d" % i, "status": st, "draft": draft, "at": at}, open(d + "/public/work/el%d.json" % i, "w"))
    for j in old: json.dump({"id": "old%d" % j, "status": "ok", "draft": "x", "at": (NOW - datetime.timedelta(hours=40)).isoformat()}, open(d + "/public/work/el9%d.json" % j, "w"))
    if gates is not None: json.dump(gates, open(d + "/public/work-reviewed/gates.json", "w"))
    return d
class Counters(unittest.TestCase):
    def test_5_ran_3_produced_1_accepted(self):
        d = mk([("ok", "a"), ("ok", "b"), ("ok", "c"), ("http_429", None), ("error_X", None), ("skipped", None)],
               gates={"status": "ACTIVE", "sets": {"work_originals": {"results": [{"id": "el0", "passed": True, "input_sha256": hashlib.sha256(b"a").hexdigest(), "needs_human_review": False}, {"id": "el1", "passed": False}, {"id": "el2", "passed": False}]}}}, old=[1, 2])
        c = F.build(d, NOW); self.assertEqual((c["ran"], c["produced"], c["accepted"]), (5, 3, 1))
        out = subprocess.run(["node", "-e", "console.log(require('%s/public/counters.js').fmtCounters(%s))" % (ROOT, json.dumps(c))], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "5 دورة · 3 مخرَج · 1 مقبول")
    def test_dormant_gates_are_not_counted(self):
        d = mk([("ok", "a")], gates={"status": "DORMANT", "sets": {"work_originals": {"results": [{"id": "el0", "passed": True, "input_sha256": hashlib.sha256(b"a").hexdigest(), "needs_human_review": False}]}}})
        self.assertEqual(F.build(d, NOW)["accepted"], 0)
        out = subprocess.run(["node", "-e", "console.log(require('%s/public/counters.js').fmtCounters(%s))" % (ROOT, json.dumps(F.build(d, NOW)))], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "1 دورة · 1 مخرَج · 0 مقبول")
    def test_old_records_outside_26h_ignored(self):
        self.assertEqual(F.build(mk([], old=[1, 2, 3]), NOW)["ran"], 0)
if __name__ == "__main__": unittest.main()
