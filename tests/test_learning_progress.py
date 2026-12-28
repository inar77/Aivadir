"""Public contract and invariants of the opt-in aggregate learning comparison."""
from copy import deepcopy
from itertools import product
import json
import unittest

from fastapi.testclient import TestClient

from assessment import BANK_VERSION, METHOD_VERSION
from assessment_catalog import CAPABILITIES, DUTIES, SAMPLES
from catalog import BY_ID, SKILLS
from learning_progress import LearningProgressRequest, learning_progress
from main import app
from practice_lab import EXERCISES

URL = "/api/learning-progress"
DIMS = tuple(CAPABILITIES)


def snap(data, *, bank=BANK_VERSION, method=METHOD_VERSION):
    return {"bank_version": bank, "method_version": method, "skills": [
        {"id": key, "attempted": attempted, "correct": correct, "total": total}
        for key, (attempted, correct, total) in data.items()
    ]}


def row(report, key="precision"):
    return next(r for r in report["rows"] if r["id"] == key)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def report(self, previous, current, **optional):
        r = self.client.post(URL, json={"previous": previous, "current": current, **optional})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertNotIn("set-cookie", r.headers)
        return r.json()

    def test_empty_retains_unknowns_not_failed_answers(self):
        output = self.report(None, None)
        self.assertEqual(set(output), {"version", "bank_version", "method_version", "rows", "note"})
        self.assertEqual((output["version"], output["bank_version"], output["method_version"]),
                         ("progress.v1", BANK_VERSION, METHOD_VERSION))
        self.assertEqual([r["id"] for r in output["rows"]], list(DIMS))
        for r in output["rows"]:
            self.assertEqual(r["comparison"], "no_current")
            for key in ["previous", "current", "delta_correct", "delta_attempted"]:
                self.assertIsNone(r[key])
            self.assertEqual((r["next_step"]["kind"], r["next_step"]["id"]), ("sample", r["id"]))

    def test_no_answer_known_zero_and_wrong_are_distinct(self):
        for attempted, correct, expected_kind in [(0, 0, "sample"), (1, 0, "practice"), (1, 1, "sample")]:
            r = row(self.report(None, snap({"precision": (attempted, correct, 4)})))
            self.assertEqual(r["comparison"], "no_baseline")
            self.assertEqual(r["current"], {"attempted": attempted, "correct": correct, "total": 4})
            self.assertIsNone(r["delta_correct"])
            self.assertIsNone(r["delta_attempted"])
            self.assertEqual(r["next_step"]["kind"], expected_kind)
        self.assertEqual(row(self.report(snap({"precision": (2, 1, 4)}), None))["comparison"], "no_current")

    def test_complete_comparison_is_signed_and_deterministic(self):
        for a, b in [(0, 4), (3, 0), (4, 4), (1, 2)]:
            before, after = snap({"precision": (4, a, 4)}), snap({"precision": (4, b, 4)})
            received = row(self.report(before, after))
            self.assertEqual((received["comparison"], received["delta_correct"], received["delta_attempted"]),
                             ("comparable", b - a, 0))
            self.assertEqual(received, row(self.report(before, after)))

    def test_partial_coverage_never_claims_comparable_accuracy_or_new_questions(self):
        for previous, current in [((2, 0), (2, 2)), ((2, 2), (3, 1)), ((4, 3), (0, 0)),
                                  ((0, 0), (4, 2)), ((4, 4), (1, 1)), ((0, 0), (0, 0))]:
            r = row(self.report(snap({"precision": (*previous, 4)}), snap({"precision": (*current, 4)})))
            self.assertEqual((r["comparison"], r["delta_attempted"], r["delta_correct"]),
                             ("partial", current[0] - previous[0], None))

    def test_each_skill_has_its_own_scope_unknowns_and_factual_counts(self):
        old = snap({"precision": (4, 3, 4), "diagnosis": (3, 2, 4), "systems": (3, 1, 4),
                    "handover": (3, 2, 3)})
        new = snap({"precision": (4, 4, 4), "diagnosis": (2, 1, 4), "systems": (3, 3, 3),
                    "planning": (1, 1, 4), "handover": (4, 2, 4)})
        data = self.report(old, new)
        self.assertEqual(row(data)["delta_correct"], 1)
        self.assertEqual(row(data, "diagnosis")["delta_attempted"], -1)
        for id in ["planning", "handover", "systems"]:
            report_row = row(data, id)
            self.assertEqual(report_row["comparison"], "scope_mismatch")
            self.assertIsNone(report_row["delta_correct"])
            self.assertIsNone(report_row["delta_attempted"])
        self.assertIsNone(row(data, "planning")["previous"])
        self.assertEqual(row(data, "systems")["current"]["total"], 3)
        self.assertEqual(row(data, "systems")["next_step"]["kind"], "sample")

    def test_retired_bank_method_or_different_versions_never_yield_differences(self):
        current = snap({"precision": (4, 4, 4)})
        snapshots = [snap({"precision": (4, 2, 4)}, bank="legacy-bank"),
                     snap({"precision": (4, 2, 4)}, method="legacy-method")]
        for retired in snapshots:
            for a, b in [(retired, current), (current, retired)]:
                r = row(self.report(a, b))
                self.assertEqual(r["comparison"], "version_mismatch")
                self.assertIsNone(r["delta_correct"])
                self.assertIsNone(r["delta_attempted"])
            same = row(self.report(retired, retired))
            self.assertEqual(same["comparison"], "unsupported_version")
            self.assertIsNone(same["delta_correct"])
            self.assertEqual(same["next_step"]["kind"], "sample")
            self.assertEqual(row(self.report(None, retired))["comparison"], "unsupported_version")
        # A legacy document may have no surviving skill IDs after minimization.
        self.assertEqual(row(self.report(snap({}, bank="legacy-bank"), current))["comparison"],
                         "version_mismatch")

    def test_only_complete_current_complete_accuracy_opens_eligible_planned_task(self):
        c = dict(sector="industry", minutes=30, onsite=False)
        valid = snap({"precision": (4, 4, 4)})
        choice = row(self.report(None, valid, conditions=c, plan={"quality": "planned"}))["next_step"]
        self.assertEqual((choice["kind"], choice["id"], choice["success"]),
                         ("plan", "quality", BY_ID["quality"].success))
        self.assertEqual(choice["action"], BY_ID["quality"].next_step)
        for conditions, plan in [
            (None, {"quality": "planned"}), (dict(c, minutes=1), {"quality": "planned"}),
            (dict(c, sector="energy"), {"quality": "planned"}), (c, {"quality": "done"}),
            (c, {"line": "planned"}), (dict(c, minutes=480), {"bench": "planned"}),
        ]:
            with self.subTest(conditions=conditions, plan=plan):
                self.assertNotEqual(row(self.report(None, valid, conditions=conditions, plan=plan))
                                    ["next_step"]["kind"], "plan")
        for counts, expected in [((4, 0, 4), "practice"), ((1, 1, 4), "sample"), ((0, 0, 4), "sample")]:
            snap_now = snap({"precision": counts})
            self.assertEqual(row(self.report(None, snap_now, conditions=c, plan={"quality": "planned"}))
                             ["next_step"]["kind"], expected)

    def test_plan_order_is_invariant_respects_domain_and_cannot_mark_planned_or_done(self):
        current = snap({s: (4, 4, 4) for s in DIMS})
        p = {id: "planned" for id in BY_ID}
        for c in [dict(sector="all", minutes=480, onsite=True),
                  dict(sector="all", minutes=15, onsite=False), dict(sector="energy", minutes=60, onsite=False)]:
            a = self.report(None, current, plan=p, conditions=c)["rows"]
            self.assertEqual(a, self.report(None, current, plan=dict(reversed(p.items())), conditions=c)["rows"])
            for r in a:
                nxt = r["next_step"]
                if nxt["kind"] == "plan":
                    task = BY_ID[nxt["id"]]
                    self.assertIn(r["id"], DUTIES[task.id][2])
                    self.assertTrue(c["sector"] in ("all", task.area))
                    self.assertTrue(task.minutes <= c["minutes"] and (not task.onsite or c["onsite"]))
                    self.assertEqual(p[nxt["id"]], "planned")
                else:
                    self.assertEqual(nxt["kind"], "practice")
        raw = {"previous": None, "current": current, "plan": p, "conditions": c}
        request = LearningProgressRequest.model_validate(raw)
        saved = deepcopy(request.model_dump())
        learning_progress(request)
        self.assertEqual(request.model_dump(), saved)
        self.assertEqual(set(p.values()), {"planned"})

    def test_each_practice_action_opens_an_actual_matching_exercise_no_key(self):
        data = self.report(None, snap({s: (1, 0, 4) for s in DIMS}))
        for r in data["rows"]:
            nxt = r["next_step"]
            self.assertEqual(nxt["kind"], "practice")
            self.assertEqual(EXERCISES[nxt["id"]].skill, r["id"])
            actual = self.client.get('/api/practice/'+nxt["id"])
            self.assertEqual(actual.status_code, 200)
            self.assertEqual(actual.json()["skill"], r["id"])
            self.assertNotIn("correct_choice", actual.json())
            self.assertNotIn("correct=", nxt["success"])

    def test_all_valid_pairs_give_only_logically_supported_deltas(self):
        # Exhaust the triangular lattice of (attempted, correct), not a few
        # hand-picked examples. 225 pairs for the current 4-question domain.
        k = sum(item.skill == "precision" for item in SAMPLES.values())
        cases = [(a, c) for a in range(k + 1) for c in range(a + 1)]
        for (old_a, old_c), (new_a, new_c) in product(cases, repeat=2):
            req = LearningProgressRequest.model_validate({
                "previous": snap({"precision": (old_a, old_c, k)}),
                "current": snap({"precision": (new_a, new_c, k)}),
            })
            r = row(learning_progress(req).model_dump())
            self.assertEqual(r["delta_attempted"], new_a - old_a)
            self.assertEqual(r["delta_correct"], new_c - old_c if old_a == new_a == k else None)
            self.assertEqual(r["comparison"], "comparable" if old_a == new_a == k else "partial")

    def test_is_stateless_no_echo_no_identity_and_no_collateral_assessment_mutation(self):
        # Use the same public routes as the real interface: answer an actual
        # question, extract only aggregate counters, then request the report.
        profile = dict(skills=dict.fromkeys(SKILLS),topics=[],goal="explore",sector="all",
                       style=[None]*3,minutes=30,onsite=False)
        initial = self.client.get("/api/assessment").json()
        id = next(k for k, s in initial["samples"].items() if s["skill"] == "precision")
        source = self.client.post("/api/assessment", json={"profile": profile, "answers":{"samples": {id: 0}}}).json()
        minimal = dict(bank_version=source["bank_version"], method_version=source["method_version"],
                       skills=[{k: s[k] for k in ("id", "attempted", "correct", "total")} for s in source["skills"]])
        r = self.report(None, minimal)
        self.assertEqual(row(r)["current"]["attempted"], 1)
        self.assertEqual(row(r)["current"]["correct"], int(SAMPLES[id].answer == 0))
        self.assertEqual(row(r,"systems")["current"]["attempted"], 0)
        self.assertEqual(r["rows"], self.report(None, minimal)["rows"])
        self.assertEqual(self.client.post("/api/assessment", json={"profile":profile,
                          "answers":{"samples":{id:0}}}).json(), source)
        with TestClient(app) as another:
            self.assertTrue(all(x["current"] is None for x in another.post(URL,
                            json={"previous":None, "current":None}).json()["rows"]))
        for r in r["rows"]:
            self.assertEqual(set(r), {"id","label","previous","current","comparison","delta_correct",
                                      "delta_attempted","next_step"})

    def test_rejects_private_or_unbounded_payloads_and_wrong_counters(self):
        valid = snap({"precision": (2, 1, 4)})
        count = valid["skills"][0]
        bad = [{"current": {}}, {"previous": {}, "current": valid}, {"previous":None, "current":None, "profile":{}},
               {"previous":None,"current":None,"attempts":[]}]
        for sentinel, value in [("attempt_id","00000000-0000-4000-8000-000000000001"),
                                ("saved_at", "2026-01-03T08:00:00.000Z"), ("answers", {"foo":0})]:
            bad.append({"previous":None, "current":dict(valid, **{sentinel:value})})
        for row_change in [{"id":"unknown.skill"},{"correct":False},{"attempted":"2"},{"attempted":0},
                           {"correct":3},{"total":1},{"total":True},{"total":1001},{"label":"private-note"},
                           {"attempted":2.0},{"correct":-1},{"total":0}]:
            bad.append({"previous":None, "current":dict(valid, skills=[dict(count, **row_change)])})
        for snap_change in [{"skills":[count,count]}, {"skills":[count]*6}, {"skills":"x"},
                            {"bank_version":" "*10}, {"method_version":"bank."*10}]:
            bad.append({"previous":None, "current":dict(valid, **snap_change)})
        for extra in [{"plan":{"not-a-task":"planned"}},{"plan":{"quality":True}},
                      {"conditions":{"sector":"industry","minutes":True,"onsite":False}},
                      {"conditions":{"sector":"space","minutes":15,"onsite":False}}]:
            bad.append(dict(previous=None, current=valid, **extra))
        for i, body in enumerate(bad):
            with self.subTest(case=i):
                response = self.client.post(URL, json=body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(response.json(), {"detail":[{"loc":["body"],"type":"validation_error",
                                                             "msg":"Nieprawidłowe dane wejściowe."}]})
        extra = self.client.post(URL, json={"previous":None,"current":None,"private-note":"x"*530000})
        self.assertEqual(extra.status_code, 413)
        self.assertNotIn("private-note", extra.text)

    def test_output_is_fixed_not_arbitrary_archived_text(self):
        unknown = snap({k:(1,0,4) for k in DIMS}, bank="private_example_rev")
        result = self.report(unknown,unknown)
        self.assertNotIn("private_example_rev",json.dumps(result))
        self.assertEqual([r["label"] for r in result["rows"]], [x.label for x in CAPABILITIES.values()])


if __name__ == "__main__":
    unittest.main()
