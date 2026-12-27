"""Próby pracy muszą wpływać na decyzję o proponowanym obowiązku."""
import unittest

from fastapi.testclient import TestClient

from assessment import AssessmentAnswers, evaluate_assessment
from assessment_catalog import SAMPLES
from engine import Profile
from main import app
from test_workflow import demo_journal, demo_profile


class AssessmentTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_questions_do_not_leak_answers(self):
        response = self.client.get("/api/assessment")
        self.assertEqual(response.status_code, 200)
        for sample in response.json()["samples"].values():
            self.assertNotIn("answer", sample)
            self.assertNotIn("explanation", sample)

    def test_same_profile_different_evidence_changes_first_duty(self):
        raw = demo_profile(sector="industry", onsite=False)
        profile = Profile.model_validate(raw)
        diagnose = AssessmentAnswers(samples={"cycle": 0, "batch": 1})
        precision = AssessmentAnswers(samples={"limits": 2, "units": 0})
        self.assertEqual(evaluate_assessment(profile, diagnose)["duties"][0]["id"], "line")
        self.assertEqual(evaluate_assessment(profile, precision)["duties"][0]["id"], "quality")

    def test_behavior_by_itself_does_not_confirm_a_strength(self):
        result = self.client.post("/api/assessment", json={
            "profile": demo_profile(),
            "answers": {"behavior": {"diagnosis": 3}, "samples": {"cycle": 0, "batch": None}},
        }).json()
        row = next(skill for skill in result["skills"] if skill["id"] == "diagnosis")
        self.assertEqual(row["support"], "partial")
        self.assertEqual(row["attempted"], 1)
        self.assertEqual(row["behavior"], 3)
        self.assertFalse(any(duty["primary_supported"] for duty in result["duties"]))

    def test_profile_constraints_apply_to_duties(self):
        report = self.client.post("/api/assessment", json={
            "profile": demo_profile(sector="support", onsite=False, minutes=15),
            "answers": {"samples": {"owner": 1, "instruction": 0}},
        }).json()
        self.assertEqual([duty["id"] for duty in report["duties"]], ["stock"])

    def test_assessment_and_assignment_round_trip(self):
        journal = demo_journal()
        journal["assessment"] = {
            "behavior": {"diagnosis": 2},
            "samples": {"cycle": SAMPLES["cycle"].answer, "batch": None},
        }
        journal["entries"]["line"]["duty"] = True
        response = self.client.post("/api/plan/restore", json=journal)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), journal)

    def test_invalid_sample_choice_cannot_enter_the_engine(self):
        for samples in ({"cycle": 3}, {"unknown": 0}, {"cycle": True}):
            with self.subTest(samples=samples):
                response = self.client.post("/api/assessment", json={
                    "profile": demo_profile(), "answers": {"samples": samples},
                })
                self.assertEqual(response.status_code, 422)
