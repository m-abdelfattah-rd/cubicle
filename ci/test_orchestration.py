"""Offline tests for the element orchestration: registry, probes, per-element action, both modes."""
import datetime
import json
import os
import sys
import tempfile
import unittest

CI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(CI, ".."))
sys.path.insert(0, CI)
sys.path.insert(0, ROOT + "/exp")

import elements_registry as R  # noqa: E402
import probes_lib  # noqa: E402
import element_action  # noqa: E402
import orchestrate  # noqa: E402
import usage_alloc  # noqa: E402
import io  # noqa: E402
import urllib.request  # noqa: E402

NOW = datetime.datetime.now(datetime.timezone.utc)


def fake_get(url):
    return 200, 12, b"{}"


def fake_gh(path):
    if "runs?" in path:
        return {"workflow_runs": [{"conclusion": "success"}, {"conclusion": "success"}]}
    return {"pushed_at": NOW.isoformat(), "archived": False, "open_issues_count": 1, "stargazers_count": 5}


class Registry(unittest.TestCase):
    def test_counts_and_shared_namespace(self):
        self.assertEqual(len(R.load_a()), 133)
        self.assertEqual(len(R.load_b()), 30)
        a, b = set(R.ids("A")), set(R.ids("B"))
        self.assertEqual(len(a | b), 156)
        self.assertEqual(a & b, {"el7", "el10", "el24", "el25", "el26", "el43", "el47"})

    def test_validate_clean(self):
        self.assertEqual(R.validate(), [])

    def test_matrix_covers_every_element(self):
        m = R.emit_matrix("all")
        self.assertEqual(sorted(m), sorted(R.ids()))
        self.assertEqual(len(m), 156)
        self.assertEqual(len(R.emit_matrix("A")), 133)
        self.assertEqual(len(R.emit_matrix("B")), 30)


class Probes(unittest.TestCase):
    def test_probe_for_layer_element_offline(self):
        e = next(x for x in R.load_a() if x["layer"] == 7)  # repo/url/cyc probes, all fakeable
        name, ok, info = probes_lib.probe_for(e, NOW, get=fake_get, gh=fake_gh, root=ROOT)
        self.assertTrue(name)
        self.assertIsInstance(ok, bool)

    def test_probe_error_recorded_not_raised(self):
        e = next(x for x in R.load_a() if x["layer"] == 7)

        def boom(url):
            raise TimeoutError("nope")
        name, ok, info = probes_lib.probe_for(e, NOW, get=boom, gh=fake_gh, root=ROOT)
        if name.startswith("url:"):
            self.assertFalse(ok)
            self.assertEqual(info.get("error"), "TimeoutError")


class Action(unittest.TestCase):
    def test_class_a_element_written(self):
        eid = next(x for x in R.load_a() if x["layer"] == 7)["id"]
        with tempfile.TemporaryDirectory() as d:
            rec = element_action.run_element(eid, d, root=ROOT, get=fake_get, gh=fake_gh)
            self.assertEqual(rec["class"], "A")
            self.assertTrue(os.path.exists(os.path.join(d, eid + ".json")))

    def test_dual_class_element_runs_both_sides(self):
        with tempfile.TemporaryDirectory() as d:
            rec = element_action.run_element("el7", d, root=ROOT, get=fake_get, gh=fake_gh)
            self.assertEqual(rec["class"], "A+B")
            self.assertIn("probe", rec)
            self.assertEqual(rec["draft_status"]["status"], "skipped")

    def test_class_b_skipped_without_allow_model_zero_calls(self):
        with tempfile.TemporaryDirectory() as d:
            rec = element_action.run_element("el8", d, root=ROOT)
            self.assertEqual(rec["status"], "skipped")
            self.assertEqual(rec["skipped_reason"], "allow_model_not_set")
            self.assertIsNone(rec["draft"])

    def test_class_b_skipped_without_key_even_if_allowed(self):
        os.environ.pop("GEMINI_API_KEY", None)
        with tempfile.TemporaryDirectory() as d:
            rec = element_action.run_element("el8", d, allow_model=True, root=ROOT)
            self.assertEqual(rec["skipped_reason"], "no_key")

    def test_unknown_element(self):
        with tempfile.TemporaryDirectory() as d:
            rec = element_action.run_element("nope0", d, root=ROOT)
            self.assertEqual(rec["status"], "unknown_element")


class Reconcile(unittest.TestCase):
    def test_org_156_mapping_explicit(self):
        r = R.reconcile()
        self.assertEqual(r["org_records"], 156)
        self.assertEqual(r["covered"], 156)
        self.assertEqual(r["class_a"], 133)
        self.assertEqual(r["class_b"], 30)
        self.assertEqual(r["dual"], 7)
        self.assertEqual(len(r["uncovered"]), 0)
        self.assertEqual(r["unknown_registry_codes"], [])
        self.assertEqual(r["uncovered"], [])  # every org record now has an executable action


class BudgetCoordination(unittest.TestCase):
    def test_slice_never_exceeds_remaining(self):
        for remaining in (0, 1, 10, 30, 45, 60, 120, 449, 450):
            for n in (1, 7, 30):
                s = usage_alloc.allocate(remaining, n)
                self.assertLessEqual(s * n, remaining, (remaining, n, s))
                self.assertLessEqual(s, usage_alloc.PER_ELEMENT_CAP)

    def test_slice_zero_when_budget_exhausted(self):
        self.assertEqual(usage_alloc.allocate(0, 30), 0)


class ParallelBWithMockModel(unittest.TestCase):
    class FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def _b_root(self, reserved=0):
        import shutil
        d = tempfile.mkdtemp()
        os.makedirs(d + "/public")
        for f in ("radar.json", "elements-b.json", "elements-map.json", "org.json"):
            shutil.copy(ROOT + "/public/" + f, d + "/public/" + f)
        if reserved:
            import usage_lib
            usage_lib.reserve("element-parallel", reserved, path=d + "/public/usage.json")
        return d

    def _run_b(self, slice_n, texts=None, reserved=None):
        calls = {"n": 0}
        if reserved is None:
            reserved = slice_n

        def fake(req, timeout=None):
            u = req.full_url
            if u.endswith("/models"):
                return self.FakeResp(json.dumps({"models": [{"name": "models/gemini-9.9-flash-lite", "supportedGenerationMethods": ["generateContent"]}]}).encode())
            calls["n"] += 1
            txt = texts(calls["n"]) if texts else "مسودة عن harry0703/MoneyPrinterTurbo وله 146773 نجمة.\nعيب: الأرقام نجوم فقط."
            return self.FakeResp(json.dumps({"candidates": [{"content": {"parts": [{"text": txt}]}}], "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}).encode())

        old = urllib.request.urlopen
        urllib.request.urlopen = fake
        os.environ["GEMINI_API_KEY"] = "fake-key-for-mock"
        os.environ["BUDGET_SLICE"] = str(slice_n)
        import time as _t
        old_sleep = _t.sleep
        _t.sleep = lambda s: None
        try:
            d = self._b_root(reserved)
            rec = element_action.run_element("el8", d, allow_model=True, root=d)
            usage_file = os.path.join(d, "el8.usage.json")
            usage = json.load(open(usage_file)) if os.path.exists(usage_file) else None
            return rec, calls["n"], usage
        finally:
            urllib.request.urlopen = old
            _t.sleep = old_sleep
            os.environ.pop("GEMINI_API_KEY", None)
            os.environ.pop("BUDGET_SLICE", None)

    def test_slice_zero_means_zero_calls(self):
        rec, n, usage = self._run_b(0)
        self.assertEqual(n, 0)
        self.assertEqual(rec["status"], "skipped")
        self.assertEqual(rec["skipped_reason"], "no_slice")

    def test_no_reservation_fails_closed(self):
        rec, n, usage = self._run_b(2, reserved=0)  # key + allow_model, but nothing durably reserved
        self.assertEqual(n, 0)
        self.assertEqual(rec["status"], "skipped")
        self.assertEqual(rec["skipped_reason"], "no_reservation")
        self.assertIsNone(usage)

    def test_slice_allows_and_records_real_call(self):
        rec, n, usage = self._run_b(2)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(n, 1)
        self.assertEqual(rec["calls"], 1)
        self.assertEqual(usage["source"], "element-parallel")
        self.assertEqual(len(usage["records"]), 1)
        self.assertEqual(usage["records"][0]["status"], "ok")

    def test_regen_capped_by_slice(self):
        # first draft violates the source gate (invents a repo), forcing a regeneration attempt
        rec, n, usage = self._run_b(1, texts=lambda i: "مسودة عن octo/not-in-radar.\nعيب: تجريبي.")
        self.assertEqual(n, 1)  # slice 1: draft spent it; regen refused by SliceBudget
        self.assertTrue(rec.get("skipped_reason") == "quota_guard" or rec.get("gate_issues"))

    def test_coverage_kinds_separate_structural_from_substantive(self):
        r = R.reconcile()
        k = r["kinds"]
        self.assertEqual(len(k["substantive_task"]), 23)
        self.assertEqual(len(k["both"]), 7)
        self.assertEqual(len(k["structural_probe_only"]), 126)
        self.assertEqual(len(k["provisional_assignment"]), 49)
        self.assertFalse(set(k["provisional_assignment"]) & set(k["substantive_task"]))


class Reservation(unittest.TestCase):
    def _dir(self):
        d = tempfile.mkdtemp()
        os.makedirs(d + "/public")
        return d

    def test_reserve_refuses_beyond_cap(self):
        import usage_lib
        d = self._dir()
        p = d + "/public/usage.json"
        self.assertTrue(usage_lib.reserve("element-parallel", 100, path=p))
        self.assertFalse(usage_lib.reserve("element-parallel", 400, path=p))  # 100+400 > 450
        u = json.load(open(p))
        self.assertEqual(u["gemini"]["calls_today"], 100)  # refused reservation changed nothing

    def test_crash_before_settle_keeps_charge(self):
        import usage_lib
        d = self._dir()
        p = d + "/public/usage.json"
        usage_lib.reserve("element-parallel", 60, path=p)
        # simulated crash: no settle call. Budget must see the charge permanently.
        ok, reason = usage_lib.budget_guard(391, path=p)
        self.assertFalse(ok)
        ok, _ = usage_lib.budget_guard(390, path=p)
        self.assertTrue(ok)

    def test_settle_refunds_only_proven_unspent(self):
        import usage_lib
        d = self._dir()
        p = d + "/public/usage.json"
        usage_lib.reserve("element-parallel", 10, path=p)
        records = [{"usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2}, "status": "ok"},
                   {"usageMetadata": None, "status": "http_429"}]
        refund = usage_lib.settle("element-parallel", 10, records, withheld=2, path=p)
        self.assertEqual(refund, 6)  # 10 reserved - 2 proven - 2 withheld
        u = json.load(open(p))
        self.assertEqual(u["gemini"]["calls_today"], 4)
        s = u["by_source"]["element-parallel"]
        self.assertEqual(s["calls"], 2)
        self.assertEqual(s["errors"], 1)
        self.assertEqual(s["reserved"], 0)
        self.assertEqual(s["prompt_tokens"], 5)
    def test_cross_ref_fails_closed(self):
        # usage.json lives per-branch: a reservation is only meaningful on the budget-owning ref
        self.assertEqual(usage_alloc.slice_for_ref("feature-x", 400, 30), 0)
        self.assertEqual(usage_alloc.slice_for_ref("main", 400, 30), 2)

    def test_same_snapshot_race_loser_recomputes(self):
        # both planners read remaining=450 from the SAME snapshot; conditional reserve rejects the stale write
        import usage_lib
        d = self._dir()
        p = d + "/public/usage.json"
        base = usage_alloc.remaining_calls(p)  # both planners see 450 remaining => calls_today baseline 0
        self.assertEqual(base, 450)
        slice_a = usage_alloc.allocate(450, 30)
        slice_b = usage_alloc.allocate(450, 30)  # same stale snapshot
        # planner A's conditional commit lands
        self.assertTrue(usage_lib.reserve("element-parallel", slice_a * 30, path=p, expected_calls_today=0))
        # planner B's commit is REJECTED: its expected baseline no longer matches
        self.assertFalse(usage_lib.reserve("element-parallel", slice_b * 30, path=p, expected_calls_today=0))
        # B re-reads, recomputes from fresh state, retries conditionally
        fresh = json.load(open(p))["gemini"]["calls_today"]
        rem_b = usage_alloc.remaining_calls(p)
        self.assertEqual(rem_b, 450 - slice_a * 30)
        slice_b2 = usage_alloc.allocate(rem_b, 30)
        self.assertTrue(usage_lib.reserve("element-parallel", slice_b2 * 30, path=p, expected_calls_today=fresh))
        # never exceeds cap: total reserved stays within 450
        self.assertLessEqual(json.load(open(p))["gemini"]["calls_today"], 450)

    def test_second_planner_sees_first_reservation(self):
        import usage_lib
        d = self._dir()
        p = d + "/public/usage.json"
        # planner 1: remaining 450, slice 2 for 30 elements -> reserves 60
        s1 = usage_alloc.allocate(usage_alloc.remaining_calls(p), 30)
        self.assertTrue(usage_lib.reserve("element-parallel", s1 * 30, path=p))
        # planner 2 (after planner 1's commit): sees 390 remaining
        rem2 = usage_alloc.remaining_calls(p)
        self.assertEqual(rem2, 390)
        s2 = usage_alloc.allocate(rem2, 30)
        self.assertTrue(usage_lib.reserve("element-parallel", s2 * 30, path=p))
        u = json.load(open(p))
        self.assertEqual(u["gemini"]["calls_today"], 120)
        self.assertLessEqual(120, 450)

    def test_rerun_attempt_folds_fresh_calls_once_per_attempt(self):
        # run ids use the workflow format RUN_ID = "${{ github.run_id }}-${{ github.run_attempt }}":
        # GitHub reruns RETAIN run_id, so the attempt suffix is what distinguishes executions.
        # "run-1-1" and "run-1-2" below are the SAME GitHub run_id ("run-1") with attempts 1 and 2.
        import elements_merge, usage_lib
        d = tempfile.mkdtemp()
        os.makedirs(d + "/public/work")
        import shutil
        for f in ("elements-map.json", "elements-b.json", "org.json"):
            shutil.copy(ROOT + "/public/" + f, d + "/public/" + f)
        arts = MergeSafety()._artifacts()
        old = os.getcwd()
        os.chdir(d)
        try:
            p = d + "/public/usage.json"
            usage_lib.reserve("element-parallel", 2, path=p)  # attempt 1 reservation
            elements_merge.merge(arts, "run-1-1", allow_model=True, budget_slice=2,
                                 root=d, elements_b_ids=["el8"], reserved_total=2)
            # same attempt re-merged (e.g. merge job retried): idempotent, no refold
            elements_merge.merge(arts, "run-1-1", allow_model=True, budget_slice=2,
                                 root=d, elements_b_ids=["el8"], reserved_total=2)
            u = json.load(open(p))
            self.assertEqual(u["by_source"]["element-parallel"]["calls"], 1)
            # attempt 2: reserves ANEW (never reuses a settled reservation); its artifacts
            # fold even if byte-identical, because they are FRESH real calls that must count
            usage_lib.reserve("element-parallel", 2, path=p)
            elements_merge.merge(arts, "run-1-2", allow_model=True, budget_slice=2,
                                 root=d, elements_b_ids=["el8"], reserved_total=2)
            u = json.load(open(p))
            self.assertEqual(u["by_source"]["element-parallel"]["calls"], 2)
            # reservations: 2+2 reserved, 1+1 refunded, 1+1 folded calls + settle accounting
            self.assertEqual(u["gemini"]["calls_today"], 2)
        finally:
            os.chdir(old)


class MergeSafety(unittest.TestCase):
    def _root(self):
        import shutil
        d = tempfile.mkdtemp()
        os.makedirs(d + "/public/work")
        for f in ("elements-map.json", "elements-b.json", "org.json"):
            shutil.copy(ROOT + "/public/" + f, d + "/public/" + f)
        return d

    def _artifacts(self):
        import element_action as EA
        d = tempfile.mkdtemp()
        eid_a = next(x for x in R.load_a() if x["layer"] == 7)["id"]
        json.dump({"id": eid_a, "class": "A", "probe": "repo:cubicle", "ok": True, "info": {}, "at": "t"},
                  open(d + "/" + eid_a + ".json", "w"))
        json.dump({"id": "el8", "class": "B", "status": "ok", "draft": "مسودة\nعيب: تجريبي"},
                  open(d + "/el8.json", "w"))
        json.dump({"source": "element-parallel", "element": "el8", "calls": 1,
                   "records": [{"usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}, "status": "ok"}],
                   "prompt_tokens": 7, "output_tokens": 3},
                  open(d + "/el8.usage.json", "w"))
        return d

    def test_missing_artifact_never_refunded_under_reservation(self):
        import elements_merge, usage_lib
        root, arts = self._root(), self._artifacts()
        old = os.getcwd()
        os.chdir(root)
        try:
            usage_lib.reserve("element-parallel", 4, path=root + "/public/usage.json")  # slice 2 x 2 B elements
            rep = elements_merge.merge(arts, "run-1", allow_model=True, budget_slice=2,
                                       root=root, elements_b_ids=["el8", "el9"], reserved_total=4)
            u = json.load(open(root + "/public/usage.json"))
            # 4 reserved - 1 proven (el8) - 2 withheld (el9 artifact missing) = refund 1
            self.assertEqual(u["gemini"]["calls_today"], 3)
            self.assertEqual(rep["totals"]["model_calls_aggregated"], 1)
            self.assertEqual(rep["unaccounted_usage_elements"], ["el9"])
        finally:
            os.chdir(old)

    def test_second_merge_same_run_is_idempotent(self):
        import elements_merge
        root, arts = self._root(), self._artifacts()
        old = os.getcwd()
        os.chdir(root)
        try:
            usage_lib_reserve = __import__("usage_lib").reserve
            usage_lib_reserve("element-parallel", 4, path=root + "/public/usage.json")
            elements_merge.merge(arts, "run-1", allow_model=True, budget_slice=2,
                                 root=root, elements_b_ids=["el8", "el9"], reserved_total=4)
            rep2 = elements_merge.merge(arts, "run-1", allow_model=True, budget_slice=2,
                                        root=root, elements_b_ids=["el8", "el9"], reserved_total=4)
            u = json.load(open(root + "/public/usage.json"))
            self.assertEqual(u["gemini"]["calls_today"], 3)  # unchanged, no double settle
            self.assertEqual(rep2["usage_merged_for_run"], "run-1")
        finally:
            os.chdir(old)

    def test_draft_adopted_only_when_none_exists(self):
        import elements_merge
        root, arts = self._root(), self._artifacts()
        old = os.getcwd()
        os.chdir(root)
        try:
            rep = elements_merge.merge(arts, "run-9", allow_model=False, root=root, elements_b_ids=[])
            self.assertIn("el8", rep["drafts_adopted"])
            self.assertTrue(json.load(open(root + "/public/work/el8.json"))["draft"])
            # existing real draft is never overwritten
            json.dump({"id": "el8", "draft": "مسودة حقيقية\nعيب: قديمة"},
                      open(root + "/public/work/el8.json", "w"))
            rep2 = elements_merge.merge(arts, "run-10", allow_model=False, root=root, elements_b_ids=[])
            self.assertNotIn("el8", rep2["drafts_adopted"])
            self.assertTrue(json.load(open(root + "/public/work/el8.json"))["draft"].startswith("مسودة حقيقية"))
        finally:
            os.chdir(old)


class Modes(unittest.TestCase):
    def test_sequential_covers_all_156(self):
        rep = orchestrate.orchestrate("sequential", "all", root=ROOT, get=fake_get, gh=fake_gh)
        t = rep["totals"]
        self.assertEqual(t["elements"], 156)
        self.assertEqual(t["covered"], 156)
        self.assertEqual(t["missing"], 0)
        self.assertEqual(t["b_skipped"], 30)

    def test_parallel_local_same_coverage_order_independent(self):
        rep = orchestrate.orchestrate("parallel-local", "all", root=ROOT, seed=3, get=fake_get, gh=fake_gh)
        t = rep["totals"]
        self.assertEqual(t["covered"], 156)
        self.assertEqual(t["missing"], 0)




class GroundedProbes(unittest.TestCase):
    """Probes bound to a role's own documented measure, not the prefix heuristic."""

    def _root(self, usage=None, with_units=True):
        import shutil
        d = tempfile.mkdtemp()
        os.makedirs(d + "/public")
        os.makedirs(d + "/.github/workflows")
        u = usage or {"gemini": {"day": "2026-11-30", "calls_today": 5, "reserved_today": 2},
                      "by_source": {"element-work": {"calls": 4, "errors": 1}, "ops-digest": {"calls": 1, "errors": 0}},
                      "day_timezone": "America/Los_Angeles"}
        json.dump(u, open(d + "/public/usage.json", "w"))
        m = json.load(open(ROOT + "/public/elements-map.json", encoding="utf-8"))
        if not with_units:
            m["elements"] = [e for e in m["elements"] if e.get("code") != "و3-ك"]
        json.dump(m, open(d + "/public/elements-map.json", "w"), ensure_ascii=False)
        open(d + "/.github/workflows/a.yml", "w").write("on:\n  schedule: []\n")
        open(d + "/.github/workflows/b.yml", "w").write("on: workflow_dispatch\n")
        return d

    def test_quota_measure_reads_per_source_and_errors(self):
        name, ok, info = probes_lib.probe_for({"id": "op24", "layer": 5, "k": 0}, NOW, root=self._root())
        self.assertEqual(name, "grounded:quota-measure")
        self.assertTrue(ok)
        self.assertEqual(info["calls_today"], 5)
        self.assertEqual(info["errors_total"], 1)
        self.assertEqual(info["sources"]["element-work"]["calls"], 4)

    def test_workflow_catalog_counts_cron_vs_dispatch(self):
        name, ok, info = probes_lib.probe_for({"id": "op25", "layer": 5, "k": 0}, NOW, root=self._root())
        self.assertEqual(name, "grounded:workflow-catalog")
        self.assertTrue(ok)
        self.assertEqual(info["workflows"], 2)
        self.assertEqual(info["with_cron"], ["a.yml"])
        self.assertEqual(info["dispatch_only"], 1)

    def test_container_w3_complete_and_missing(self):
        name, ok, info = probes_lib.probe_for({"id": "op3", "layer": 5, "k": 0}, NOW, root=self._root())
        self.assertEqual(name, "grounded:container-w3")
        self.assertTrue(ok)
        _, ok2, info2 = probes_lib.probe_for({"id": "op3", "layer": 5, "k": 0}, NOW, root=self._root(with_units=False))
        self.assertFalse(ok2)
        self.assertEqual(info2["missing"], ["و3-ك"])

    def test_other_elements_still_use_layer_pool(self):
        name, ok, info = probes_lib.probe_for({"id": "op1", "layer": 5, "k": 0}, NOW, root=self._root(),
                                              get=lambda u: (200, 1, b""), gh=lambda p: {})
        self.assertFalse(name.startswith("grounded:"))



if __name__ == "__main__":
    unittest.main()