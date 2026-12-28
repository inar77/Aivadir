"""Public exploration contract. Only fictional practice answers and neutral profiles."""
from copy import deepcopy
from itertools import product
import json
import unittest

from fastapi.testclient import TestClient

from assessment import BANK_VERSION
from assessment_catalog import CAPABILITIES, DUTIES, SAMPLES
from career_exploration import CareerExplorationReport
from catalog import BY_ID, SECTORS, SKILLS, TOPICS
from main import app
from test_workflow import demo_journal


EXPECTED = {
    "process-analysis": (("diagnosis", "systems"), ("line",)),
    "quality-control": (("precision", "planning"), ("quality", "bench")),
    "production-preparation": (("planning", "precision"), ("bench", "quality")),
    "energy-monitoring": (("systems", "diagnosis", "planning"), ("solar", "ev")),
    "logistics-operations": (("planning", "precision"), ("stock",)),
    "technical-documentation": (("handover", "precision", "planning"), ("guide", "brief")),
    "shift-coordination": (("handover", "planning", "precision"), ("brief", "stock")),
}


def profile(**changes):
    return dict(skills=dict.fromkeys(SKILLS), topics=[], goal="explore", sector="all",
                style=[None, None, None], minutes=45, onsite=False) | changes


def body(samples=None, behavior=None, **changes):
    return {"profile": profile(**changes), "answers": {"samples": samples or {}, "behavior": behavior or {}}}


def correct_answers(*skills):
    return {key: row.answer for key, row in SAMPLES.items() if not skills or row.skill in skills}


class CareerExplorationTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.path = "/api/career-exploration"

    def report(self, request=None):
        response = self.client.post(self.path, json=request or body())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("set-cookie", response.headers)
        return CareerExplorationReport.model_validate(response.json()).model_dump()

    def test_equal_fixed_directions_roles_and_tasks_for_every_learner(self):
        variants = [
            body(), body(correct_answers()), body({"cycle": 0, "limits": 0, "flow": None}),
            body(behavior=dict.fromkeys(CAPABILITIES, 3), skills=dict.fromkeys(SKILLS, 3)),
            body(minutes=1, sector="support", onsite=False),
            body(topics=list(TOPICS), style=[0, 3, 4], goal="teach"),
        ]
        fixed = None
        for request in variants:
            report = self.report(request)
            self.assertEqual([x["id"] for x in report["paths"]], list(EXPECTED))
            self.assertEqual((report["version"], report["bank_version"]), ("career.v1", BANK_VERSION))
            self.assertIn("nie rekomendacja zatrudnienia", report["note"])
            invariant = [
                (path["title"], path["roles"], path["summary"], path["activities"],
                 [(s["id"], s["label"], s["primary"]) for s in path["skills"]],
                 [(e["id"], e["title"], e["action"], e["success"]) for e in path["exercises"]])
                for path in report["paths"]
            ]
            if fixed is None:
                fixed = invariant
            else:
                self.assertEqual(invariant, fixed)
        self.assertEqual(len({role for item in fixed for role in item[1]}), 14)

    def test_actual_evidence_per_related_domain_empty_partial_full_and_wrong(self):
        cases = [
            {}, dict.fromkeys(SAMPLES), {"cycle": 0, "batch": None, "limits": 0},
            correct_answers("diagnosis"), correct_answers(),
            {key: (sample.answer + 1) % 3 for key, sample in SAMPLES.items()},
        ]
        for samples in cases:
            report = self.report(body(samples, dict.fromkeys(CAPABILITIES, 3)))
            for path in report["paths"]:
                self.assertEqual([row["id"] for row in path["skills"]], list(EXPECTED[path["id"]][0]))
                self.assertEqual([row["primary"] for row in path["skills"]],
                                 [True] + [False] * (len(path["skills"]) - 1))
                for row in path["skills"]:
                    available = {k: item.answer for k, item in SAMPLES.items() if item.skill == row["id"]}
                    selected = {k: v for k, v in samples.items() if k in available and v is not None}
                    correct = sum(available[k] == v for k, v in selected.items())
                    support = "supported" if correct == len(available) and len(available) >= 2 else (
                        "partial" if correct else "review" if selected else "missing")
                    self.assertEqual((row["correct"], row["attempted"], row["total"], row["support"]),
                                     (correct, len(selected), len(available), support))
                if not any(row["attempted"] for row in path["skills"]):
                    self.assertIn("Nie oznacza braku umiejętności", path["evidence_note"])

    def test_declarations_and_interests_separate_from_evidence(self):
        base = self.report()
        declared = self.report(body(
            behavior={"diagnosis": 3, "precision": 0}, skills=dict.fromkeys(SKILLS, 3),
            topics=["robots", "energy"], goal="practice", style=[0, None, 4],
        ))
        for a, b in zip(base["paths"], declared["paths"], strict=True):
            self.assertEqual(a["id"], b["id"])
            self.assertEqual(a["skills"], b["skills"])
            self.assertEqual(a["evidence_note"], b["evidence_note"])
            self.assertEqual(a["exercises"], b["exercises"])
            self.assertEqual(a["next_step"], b["next_step"])
            self.assertEqual(a["interests"], [])
            self.assertEqual(a["preferences"], [])
            self.assertTrue(all(skill["support"] == "missing" for skill in b["skills"]))
        by_id = {path["id"]: path for path in declared["paths"]}
        self.assertIn("Automatyka", by_id["process-analysis"]["interests"])
        self.assertEqual(by_id["energy-monitoring"]["interests"], ["Energia"])
        self.assertEqual(by_id["logistics-operations"]["interests"], [])
        self.assertTrue(any("Samoopis (nie wynik próby)" in x for x in by_id["process-analysis"]["preferences"]))
        self.assertFalse(any("Rozpoznawanie przyczyn" in x for x in by_id["logistics-operations"]["preferences"]))
        self.assertTrue(any("deklarowany cel" in x for x in by_id["technical-documentation"]["preferences"]))

    def test_linked_exercises_use_real_catalog_and_cover_all_eight(self):
        ids = set()
        for path in self.report()["paths"]:
            expected_skills, expected_tasks = EXPECTED[path["id"]]
            self.assertEqual([e["id"] for e in path["exercises"]], list(expected_tasks))
            self.assertTrue(path["activities"] and path["roles"])
            self.assertEqual({key for id in expected_tasks for key in DUTIES[id][2]}, set(expected_skills))
            for exercise in path["exercises"]:
                id = exercise["id"]
                ids.add(id)
                task = BY_ID[id]
                self.assertEqual((exercise["title"], exercise["action"], exercise["success"]),
                                 (DUTIES[id][0], task.next_step, task.success))
                self.assertEqual((exercise["minutes"], exercise["onsite"]), (task.minutes, task.onsite))
        self.assertEqual(ids, set(BY_ID))

    def test_constraints_explain_every_blocked_exercise_never_block_a_direction(self):
        for sector, minutes, onsite in product(SECTORS, (1, 15, 30, 45, 480), (False, True)):
            with self.subTest(sector=sector, minutes=minutes, onsite=onsite):
                report = self.report(body(sector=sector, minutes=minutes, onsite=onsite))
                self.assertEqual([p["id"] for p in report["paths"]], list(EXPECTED))
                for path in report["paths"]:
                    for exercise in path["exercises"]:
                        task = BY_ID[exercise["id"]]
                        blockers = []
                        if sector not in ("all", task.area):
                            blockers.append("Inny obszar pracy")
                        if minutes < task.minutes:
                            blockers.append("Za mało dostępnego czasu")
                        if task.onsite and not onsite:
                            blockers.append("Wymaga pracy na miejscu")
                        self.assertEqual((exercise["eligible"], exercise["blockers"]), (not blockers, blockers))
                    eligible = [e for e in path["exercises"] if e["eligible"]]
                    if eligible:
                        self.assertIn(eligible[0]["title"], path["next_step"])
                    else:
                        self.assertIn("żadne z ćwiczeń", path["next_step"])

    def test_no_automatic_matching_score_or_career_eligibility(self):
        report = self.report(body(correct_answers(), dict.fromkeys(CAPABILITIES, 3)))
        self.assertEqual(set(report), {"version", "bank_version", "note", "paths"})
        path_keys = {"id", "title", "roles", "summary", "activities", "skills", "evidence_note",
                     "interests", "preferences", "exercises", "next_step"}
        for path in report["paths"]:
            self.assertEqual(set(path), path_keys)
            for skill in path["skills"]:
                self.assertEqual(set(skill), {"id", "label", "primary", "attempted", "correct", "total", "support"})
            for exercise in path["exercises"]:
                self.assertEqual(set(exercise), {"id", "title", "eligible", "blockers", "minutes", "onsite", "action", "success"})
            self.assertIn("nie potwierdzenie kompetencji zawodowych", path["evidence_note"])

    def test_invalid_input_rejected_without_reflecting_arbitrary_values(self):
        marker = "DANE-SYNTETYCZNE-SECRET"
        for changes in [
            {"profile": profile(topics=[marker])},
            {"profile": profile(skills=dict.fromkeys(SKILLS) | {marker: 1})},
            {"profile": profile(minutes=True)},
            {"answers": {"samples": {marker: 0}}},
            {"answers": {"samples": {"cycle": True}}},
            {"answers": {"samples": {"cycle": 3}}},
            {"answers": {"behavior": {"diagnosis": marker}}},
            {marker: marker},
        ]:
            with self.subTest(changes=changes):
                response = self.client.post(self.path, json=body() | changes)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn(marker, response.text)
                self.assertEqual(response.headers["cache-control"], "no-store")

    def test_read_only_stateless_no_effect_on_existing_contracts(self):
        request = body(correct_answers("diagnosis"), behavior={"systems": 1})
        original = deepcopy(request)
        calls = [
            ("/api/assessment", request), ("/api/development", request),
            ("/api/plan/restore", demo_journal()), ("/api/plan/summary?today=2026-04-03", demo_journal()),
        ]
        before = [self.client.post(path, json=data).json() for path, data in calls]
        first = self.report(request)
        self.assertEqual(self.report(request), first)
        self.assertNotEqual(self.report()["paths"], first["paths"])
        self.assertEqual(request, original)
        self.assertEqual(before, [self.client.post(path, json=data).json() for path, data in calls])

    def test_openapi_and_size_limit(self):
        spec = self.client.get("/openapi.json").json()["paths"][self.path]["post"]
        self.assertEqual(spec["requestBody"]["content"]["application/json"]["schema"]["$ref"],
                         "#/components/schemas/AssessmentRequest")
        self.assertEqual(spec["responses"]["200"]["content"]["application/json"]["schema"]["$ref"],
                         "#/components/schemas/CareerExplorationReport")
        self.assertTrue({"413", "422"}.issubset(spec["responses"]))
        data = json.dumps(body()).encode().ljust(512*1024+1, b" ")
        response = self.client.post(self.path, content=data, headers={"content-type":"application/json"})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.headers["cache-control"], "no-store")


if __name__ == "__main__":
    unittest.main()
