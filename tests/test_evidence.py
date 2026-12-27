"""Publiczny kontrakt informacji o próbach. Wyłącznie syntetyczne odpowiedzi."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from assessment import AssessmentAnswers, evaluate_assessment
from assessment_catalog import CAPABILITIES, SAMPLES
from engine import Profile
from main import app
from test_workflow import demo_profile


class EvidenceResponseTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def report(self, samples=None, behavior=None, **profile):
        response = self.client.post("/api/assessment", json={
            "profile": demo_profile(**profile),
            "answers": {"behavior": behavior or {}, "samples": samples or {}},
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_self_description_and_no_answers_do_not_create_task_recommendations(self):
        for samples in ({}, dict.fromkeys(SAMPLES)):
            with self.subTest(samples=samples):
                report = self.report(samples, behavior=dict.fromkeys(CAPABILITIES, 3))
                self.assertEqual(report["attempted"], 0)
                self.assertEqual(report["coverage"], 0)
                self.assertEqual(report["duties"], [])
                self.assertEqual(report["review"], [])
                self.assertIn("Samoopis", report["evidence_note"])
                for skill in report["skills"]:
                    self.assertEqual(skill["support"], "missing")
                    self.assertEqual(skill["behavior"], 3)
                    self.assertEqual(skill["correct"], 0)

    def test_coverage_counts_answered_not_correct_and_none_is_not_an_answer(self):
        first, second = list(SAMPLES)[:2]
        wrong = (SAMPLES[first].answer + 1) % len(SAMPLES[first].choices)
        report = self.report({first: wrong, second: None})
        self.assertEqual(report["attempted"], 1)
        self.assertEqual(report["coverage"], 1 / len(SAMPLES))
        skill = next(r for r in report["skills"] if r["id"] == SAMPLES[first].skill)
        total = sum(s.skill == skill["id"] for s in SAMPLES.values())
        self.assertEqual((skill["correct"], skill["attempted"], skill["total"]), (0, 1, total))
        self.assertEqual(skill["coverage"], 1 / total)
        self.assertEqual(skill["support"], "review")
        self.assertEqual([r["id"] for r in report["review"]], [first])
        self.assertEqual(report, self.report({first: wrong}))

    def test_all_correct_and_all_incorrect_have_equal_coverage_but_different_evidence(self):
        keys = {key: sample.answer for key, sample in SAMPLES.items()}
        hit = self.report(keys)
        miss = self.report({key: (answer + 1) % 3 for key, answer in keys.items()})
        for report in (hit, miss):
            self.assertEqual(report["attempted"], len(SAMPLES))
            self.assertEqual(report["coverage"], 1)
            self.assertEqual(sum(skill["total"] for skill in report["skills"]), report["total_samples"])
        self.assertTrue(all(skill["support"] == "supported" for skill in hit["skills"]))
        self.assertTrue(all(skill["support"] == "review" for skill in miss["skills"]))
        self.assertTrue(all(duty["basis"] == "sample" for duty in hit["duties"]))
        self.assertTrue(all(duty["basis"] == "practice" for duty in miss["duties"]))

    def test_no_hardcoded_two_sample_confirmation_when_bank_grows(self):
        # A local future question only. Adding it must not turn a 2/2 result into
        # evidence from 3/3 scenarios; use the actual count even for uneven banks.
        key, sample = next(iter(SAMPLES.items()))
        keys = [k for k, s in SAMPLES.items() if s.skill == sample.skill]
        original = {k: SAMPLES[k].answer for k in keys}
        profile = Profile.model_validate(demo_profile())
        with patch.dict(SAMPLES, {"future-demo": sample}):
            for extra, support, correct, attempted in [
                ({}, "partial", len(keys), len(keys)),
                ({"future-demo": (sample.answer + 1) % 3}, "partial", len(keys), len(keys) + 1),
                ({"future-demo": sample.answer}, "supported", len(keys) + 1, len(keys) + 1),
            ]:
                with self.subTest(extra=extra):
                    report = evaluate_assessment(profile, AssessmentAnswers(samples=original | extra))
                    row = next(skill for skill in report["skills"] if skill["id"] == SAMPLES[key].skill)
                    self.assertEqual((row["support"], row["correct"], row["attempted"], row["total"]),
                                     (support, correct, attempted, len(keys) + 1))

    def test_one_question_bank_does_not_confirm_a_whole_area(self):
        key, sample = next(iter(SAMPLES.items()))
        with patch.dict(SAMPLES, {key: sample}, clear=True):
            report = self.report({key: sample.answer})
            row = next(skill for skill in report["skills"] if skill["id"] == sample.skill)
            self.assertEqual((row["support"], row["attempted"], row["correct"], row["total"]),
                             ("partial", 1, 1, 1))
            for missing in (r for r in report["skills"] if r["id"] != sample.skill):
                self.assertEqual((missing["total"], missing["coverage"], missing["support"]),
                                 (0, 0, "missing"))

    def test_reasons_reference_actual_results_for_the_main_area(self):
        report = self.report({"cycle": 0, "limits": 0}, sector="industry")
        by_id = {row["id"]: row for row in report["duties"]}
        self.assertEqual(by_id["line"]["basis"], "sample")
        self.assertEqual(by_id["quality"]["basis"], "practice")
        self.assertEqual(by_id["bench"]["basis"], "explore")
        skills = {row["id"]: row for row in report["skills"]}
        for duty in by_id.values():
            requirements = duty["requirements"]
            self.assertEqual([r["id"] for r in requirements if r["primary"]], [requirements[0]["id"]])
            self.assertIn(requirements[0]["label"], duty["reasons"][0])
            self.assertEqual(duty["primary_supported"], requirements[0]["support"] == "supported")
            for row in requirements:
                observed = skills[row["id"]]
                self.assertEqual(
                    tuple(row[k] for k in ("attempted", "total", "correct", "support")),
                    tuple(observed[k] for k in ("attempted", "total", "correct", "support")),
                )
                bucket = duty["confirmed"] if row["support"] == "supported" else duty["pending"]
                self.assertIn(row["label"], bucket)
        self.assertIn("1/1", by_id["line"]["reasons"][0])
        self.assertIn("0/1", by_id["quality"]["reasons"][0])

    def test_self_reports_cannot_change_observations_or_task_order(self):
        base = self.report({"cycle": 0, "limits": 2})
        declared = self.report({"cycle": 0, "limits": 2}, behavior=dict.fromkeys(CAPABILITIES, 3))
        self.assertEqual(base["duties"], declared["duties"])
        self.assertEqual(base["review"], declared["review"])
        for old, new in zip(base["skills"], declared["skills"], strict=True):
            self.assertIsNone(old.pop("behavior"))
            self.assertEqual(new.pop("behavior"), 3)
            self.assertEqual(old, new)

    def test_no_eligible_tasks_is_distinct_from_no_observations(self):
        answered = self.report({"cycle": 0}, minutes=1, onsite=False)
        blank = self.report({}, minutes=1, onsite=False)
        self.assertEqual(answered["duties"], [])
        self.assertEqual(blank["duties"], [])
        self.assertEqual(answered["attempted"], 1)
        self.assertNotEqual(answered["evidence_note"], blank["evidence_note"])

    def test_question_and_report_versions_agree_without_publishing_solutions(self):
        questionnaire = self.client.get("/api/assessment").json()
        report = self.report()
        for field in ("method_version", "bank_version"):
            self.assertEqual(questionnaire[field], report[field])
            self.assertRegex(report[field], r"\A[A-Za-z0-9._-]{1,40}\Z")
        self.assertEqual(len(questionnaire["samples"]), report["total_samples"])
        for sample in questionnaire["samples"].values():
            self.assertNotIn("answer", sample)
            self.assertNotIn("explanation", sample)


if __name__ == "__main__":
    unittest.main()
