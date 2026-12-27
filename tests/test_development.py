"""Contract and invariants of voluntary learning suggestions; synthetic data only."""
import unittest
from copy import deepcopy
from itertools import product

from assessment import AssessmentAnswers, evaluate_assessment
from assessment_catalog import CAPABILITIES, DUTIES, SAMPLES
from catalog import BY_ID, SECTORS, SKILLS
from development import DevelopmentReport, IneligibleFocus, evaluate_development
from engine import Profile


def profile(**overrides) -> Profile:
    return Profile(**(dict(
        skills=dict.fromkeys(SKILLS),
        topics=[],
        goal="explore",
        sector="all",
        style=[None, None, None],
        minutes=45,
        onsite=True,
    ) | overrides))


def complete_skill(key: str) -> dict[str, int]:
    return {name: sample.answer for name, sample in SAMPLES.items() if sample.skill == key}


class DevelopmentTest(unittest.TestCase):
    def result(self, samples=None, self_reports=None, **options) -> dict:
        return evaluate_development(profile(**options),
                                    AssessmentAnswers(samples=samples or {}, behavior=self_reports or {}))

    def test_blank_or_skipped_samples_only_allow_exploration(self):
        for answers in ({}, dict.fromkeys(SAMPLES)):
            with self.subTest(answers=answers):
                report = self.result(answers, self_reports=dict.fromkeys(CAPABILITIES, 3),
                                     skills=dict.fromkeys(SKILLS, 3))
                self.assertEqual(report["attempted"], 0)
                self.assertEqual(report["coverage"], 0)
                self.assertIn("nie ocena predyspozycji", report["note"])
                self.assertEqual(len(report["suggestions"]), len(BY_ID))
                for row in report["suggestions"]:
                    self.assertEqual(row["category"], "explore")
                    self.assertEqual(row["attempted"], 0)
                    self.assertEqual(row["correct"], 0)
                    self.assertIn("0 z", row["evidence_note"])

    def test_partial_and_full_evidence_use_distinct_categories(self):
        all_diag = complete_skill("diagnosis")
        first = next(iter(all_diag))
        one = {first: all_diag[first]}
        cases = [
            ({}, "explore"),
            (one, "develop"),
            ({first: (all_diag[first] + 1) % 3}, "develop"),
            (all_diag, "strength"),
            (all_diag | {first: (all_diag[first] + 1) % 3}, "develop"),
        ]
        for samples, category in cases:
            with self.subTest(samples=samples):
                report = self.result(samples)
                row = next(item for item in report["suggestions"] if item["id"] == "line")
                self.assertEqual(row["category"], category)
                self.assertEqual(row["attempted"], len(samples))
                self.assertEqual(row["correct"], sum(SAMPLES[k].answer == v for k, v in samples.items()))
                self.assertEqual(row["total"], len(all_diag))
                self.assertEqual(row["direction"], "Analiza procesów")

    def test_strength_in_each_domain_suggests_actual_related_tasks(self):
        for capability in CAPABILITIES:
            with self.subTest(capability=capability):
                report = self.result(complete_skill(capability), topics=["energy", "data", "quality"])
                strong = [item["id"] for item in report["suggestions"] if item["category"] == "strength"]
                expected = {key for key, (_, _, keys) in DUTIES.items() if keys[0] == capability}
                self.assertEqual(set(strong), expected)
                self.assertIn(report["focus_id"], expected)
                self.assertEqual(report["suggestions"][0]["skill_id"], capability)

    def test_self_description_cannot_change_observed_suggestions_or_evidence(self):
        base = self.result({"cycle": 0, "limits": 2})
        described = self.result({"cycle": 0, "limits": 2}, self_reports=dict.fromkeys(CAPABILITIES, 3),
                                skills=dict.fromkeys(SKILLS, 3))
        self.assertEqual([x for x in base["suggestions"] if x["category"] != "explore"],
                         [x for x in described["suggestions"] if x["category"] != "explore"])
        fields = ("correct", "attempted", "total", "category", "reason", "evidence_note")
        self.assertEqual(
            {x["id"]: tuple(x[k] for k in fields) for x in base["suggestions"]},
            {x["id"]: tuple(x[k] for k in fields) for x in described["suggestions"]},
        )
        full = {key: sample.answer for key, sample in SAMPLES.items()}
        self.assertEqual(self.result(full), self.result(full, self_reports=dict.fromkeys(CAPABILITIES, 3),
                                                      skills=dict.fromkeys(SKILLS, 3)))

    def test_explicit_self_reports_can_break_exploratory_ties_without_a_match_claim(self):
        reports = [
            self.result(self_reports={"diagnosis": 3}),
            self.result(self_reports={"precision": 3}),
            self.result(skills=dict.fromkeys(SKILLS) | {"planning": 3}),
        ]
        self.assertEqual(reports[0]["focus_id"], "line")
        self.assertEqual(reports[1]["focus_id"], "quality")
        self.assertIn(reports[2]["focus_id"], {"stock", "bench", "ev"})
        for report in reports:
            self.assertTrue(all(x["category"] == "explore" for x in report["suggestions"]))
            self.assertTrue(all(x["correct"] == 0 and x["attempted"] == 0 for x in report["suggestions"]))
            focus = next(x for x in report["suggestions"] if x["id"] == report["focus_id"])
            self.assertIn("Samoopis (nie wynik próby)", " ".join(focus["preferences"]))
        unknown = self.result()
        self.assertTrue(all("Samoopis" not in " ".join(x["preferences"]) for x in unknown["suggestions"]))

    def test_preferences_guide_exploration_but_are_not_evidence(self):
        energy = self.result(topics=["energy"])
        quality = self.result(topics=["quality"])
        self.assertNotEqual(energy["focus_id"], quality["focus_id"])
        self.assertIn(energy["focus_id"], {"solar", "ev"})
        self.assertIn(quality["focus_id"], {"quality", "bench", "guide"})
        a = {x["id"]: x for x in energy["suggestions"]}
        b = {x["id"]: x for x in quality["suggestions"]}
        for key in a:
            self.assertEqual(a[key]["reason"], b[key]["reason"])
            self.assertEqual(a[key]["category"], "explore")
        self.assertIn("Energia", " ".join(a["solar"]["preferences"]))
        self.assertNotIn("Energia", a["solar"]["evidence_note"])

    def test_all_constraints_respected_no_fake_task_or_path(self):
        for sector, minutes, onsite in product(SECTORS, (1, 15, 30, 45, 480), (False, True)):
            with self.subTest(sector=sector, minutes=minutes, onsite=onsite):
                report = self.result(complete_skill("diagnosis"), sector=sector, minutes=minutes, onsite=onsite)
                expected = {
                    id for id, task in BY_ID.items()
                    if sector in ("all", task.area) and task.minutes <= minutes and (onsite or not task.onsite)
                }
                self.assertEqual({row["id"] for row in report["suggestions"]}, expected)
                if expected:
                    self.assertIn(report["focus_id"], expected)
                    self.assertEqual(len(report["path"]), 3)
                else:
                    self.assertIsNone(report["focus_id"])
                    self.assertEqual(report["path"], [])
                    self.assertIn("Żadne", report["note"])

    def test_three_path_steps_have_concrete_deliverables_and_valid_links(self):
        focused = set()
        for skill, sector, minutes, topics in product(CAPABILITIES, SECTORS, (15, 30, 45), ([], ["quality"], ["energy"], ["teaching"], ["robots"])):
            report = self.result(complete_skill(skill), sector=sector, minutes=minutes, topics=topics)
            if report["focus_id"] is None:
                continue
            focus = report["focus_id"]
            focused.add(focus)
            self.assertEqual([s["number"] for s in report["path"]], [1, 2, 3])
            self.assertTrue(all(s["task_id"] == focus for s in report["path"]))
            self.assertTrue(all(len(s["action"]) > 30 and len(s["success"]) > 30 for s in report["path"]))
            self.assertEqual(len({s["action"] for s in report["path"]}), 3)
            self.assertEqual(len({s["success"] for s in report["path"]}), 3)
            self.assertEqual(report["path"][1]["action"], BY_ID[focus].next_step)
            self.assertEqual(report["path"][1]["success"], BY_ID[focus].success)
        self.assertEqual(focused, set(BY_ID))

    def test_explicit_focus_changes_only_path_not_candidates(self):
        p = profile()
        a = AssessmentAnswers(samples=complete_skill("diagnosis"))
        auto = evaluate_development(p, a)
        for id in BY_ID:
            with self.subTest(id=id):
                selected = evaluate_development(p, a, focus_id=id)
                self.assertEqual(selected["focus_id"], id)
                self.assertEqual(selected["suggestions"], auto["suggestions"])
                self.assertEqual(selected["path"][1]["action"], BY_ID[id].next_step)
                self.assertTrue(all(step["task_id"] == id for step in selected["path"]))
                self.assertEqual(len(selected["path"]), 3)

    def test_explicit_focus_honors_constraints_and_does_not_echo_input(self):
        p = profile(sector="industry", minutes=15, onsite=False)
        a = AssessmentAnswers()
        for id in ("solar", "line", "bench", "synthetic-secret", "", 0, False, []):
            with self.subTest(id=id):
                with self.assertRaises(IneligibleFocus) as error:
                    evaluate_development(p, a, focus_id=id)
                self.assertEqual(str(error.exception), "Wybrana ścieżka nie jest dostępna przy obecnych filtrach.")
        self.assertEqual(evaluate_development(p, a, focus_id="quality")["focus_id"], "quality")

    def test_response_model_and_existing_assessment_unchanged(self):
        p = profile()
        a = AssessmentAnswers(samples=complete_skill("precision"), behavior={"systems": 3})
        before = evaluate_assessment(p, a)
        p_before, a_before = deepcopy(p.model_dump()), deepcopy(a.model_dump())
        report = evaluate_development(p, a)
        self.assertEqual(DevelopmentReport.model_validate(report).model_dump(), report)
        self.assertEqual(report["attempted"], before["attempted"])
        self.assertEqual(report["coverage"], before["coverage"])
        self.assertEqual(report["bank_version"], before["bank_version"])
        self.assertEqual(report["method_version"], "development.v1")
        self.assertEqual(p.model_dump(), p_before)
        self.assertEqual(a.model_dump(), a_before)
        self.assertEqual(evaluate_assessment(p, a), before)
        self.assertEqual(evaluate_development(p, a), report)
        permitted = set(DevelopmentReport.model_fields)
        self.assertEqual(set(report), permitted)
        for row in report["suggestions"]:
            self.assertNotIn("probability", row)
            self.assertNotIn("score", row)
            self.assertNotIn("behavior", row)
            self.assertNotIn("answer", row)


if __name__ == "__main__":
    unittest.main()
