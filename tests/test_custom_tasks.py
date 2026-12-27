"""Synthetic personal-task fixtures; never use employment or real-person data."""
import json
import unittest
from copy import deepcopy
from itertools import product
from typing import get_args

from pydantic import ValidationError

from assessment import evaluate_assessment
from assessment_catalog import CAPABILITIES, SAMPLES
from catalog import SECTORS, SKILLS, TOPICS
from custom_tasks import (
    CUSTOM_METHOD, MAX_CUSTOM_TASKS, SITE_BLOCKER, SECTOR_BLOCKER, TIME_BLOCKER,
    CustomBoard, CustomMatchReport, CustomMatchRequest, CustomTask,
    Sector, SkillId, TopicId, match_custom_tasks,
)


def task(index: int, **overrides) -> dict:
    return dict(
        id=f"00000000-0000-4000-8000-{index:012x}",
        title="Przygotuj fikcyjny arkusz",
        description="Porównaj trzy zestawy wartości.",
        success="Zapisz różnice i jednostki.",
        skill_id="diagnosis",
        secondary_skill_ids=[],
        sector="all",
        minutes=15,
        onsite=False,
        topics=[],
        status="available",
    ) | overrides


def request(tasks: list[dict], samples=None, behavior=None, **profile) -> CustomMatchRequest:
    return CustomMatchRequest.model_validate({
        "board": {"version": 1, "tasks": tasks},
        "answers": {"samples": samples or {}, "behavior": behavior or {}},
        "profile": dict(
            skills=dict.fromkeys(SKILLS), topics=[], goal="explore", sector="all",
            minutes=45, onsite=False, style=[None] * 3,
        ) | profile,
    })


def correct_answers(skill: str) -> dict:
    return {key: value.answer for key, value in SAMPLES.items() if value.skill == skill}


class CustomBoardTest(unittest.TestCase):
    def test_domain_types_match_public_catalog(self):
        for enum, source in ((SkillId, CAPABILITIES), (Sector, SECTORS), (TopicId, TOPICS)):
            self.assertEqual(set(get_args(enum)), set(source))

    def test_strict_valid_board_round_trip_without_normalization(self):
        minimal = task(1, title="a", description="b", success="c", minutes=1)
        maximal = task(2, title="ą" * 80, description="📚" * 300, success="ó" * 200,
                       secondary_skill_ids=["precision", "planning"], sector="industry", minutes=480,
                       topics=list(TOPICS), onsite=True, status="done")
        whitespace = task(3, title=" Prawidłowy tekst ", description=" opis ", success="cel")
        raw = {"version": 1, "tasks": [minimal, maximal, whitespace]}
        self.assertEqual(CustomBoard.model_validate(raw).model_dump(), raw)
        self.assertEqual(CustomBoard.model_validate_json(json.dumps(raw)).model_dump(), raw)

    def test_every_field_required_for_schema(self):
        for field in task(1):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                data = task(1)
                del data[field]
                CustomTask.model_validate(data)

    def test_text_validation_at_boundaries_for_all_three_fields(self):
        controls = ["\n", "\t", "\r", "\x00", "\x7f", "\u0085", "\u200f", "\u202e",
                    "\u200d", "\u2028", "\u2029", "\u0378", "\ue000"]
        for field, cap in (("title", 80), ("description", 300), ("success", 200)):
            valid = CustomTask.model_validate(task(1, **{field: "ż" * cap}))
            self.assertEqual(len(getattr(valid, field)), cap)
            invalid = ["", " " * cap, "\u00a0", "a" * (cap + 1), *("a" + ch + "b" for ch in controls), 15, False, None]
            for value in invalid:
                with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                    CustomTask.model_validate(task(1, **{field: value}))

    def test_uuid_exact_version_variant_and_canonical_case(self):
        valid = "abcdefab-0123-4a2b-9c3d-0123456789ab"
        self.assertEqual(CustomTask.model_validate(task(1, id=valid)).id, valid)
        for id in (valid.upper(), valid.replace("-4a2b-", "-1a2b-"), valid.replace("-9c3d-", "-7c3d-"),
                   valid.replace("-", ""), valid + "\n", "{" + valid + "}", "hello", None, True, 1):
            with self.subTest(id=id), self.assertRaises(ValidationError):
                CustomTask.model_validate(task(1, id=id))

    def test_enum_lists_types_and_unknown_fields_rejected(self):
        bad = [
            ("skill_id", "not-known"), ("secondary_skill_ids", ["diagnosis"]), ("secondary_skill_ids", ["precision", "precision"]),
            ("secondary_skill_ids", ["systems", "handover", "precision"]), ("secondary_skill_ids", ["other"]),
            ("secondary_skill_ids", "precision"), ("secondary_skill_ids", None), ("secondary_skill_ids", ("precision",)),
            ("sector", "defense"), ("minutes", 0), ("minutes", 481), ("minutes", 15.0), ("minutes", "15"),
            ("minutes", True), ("onsite", "false"), ("onsite", 0), ("status", "completed"),
            ("status", None), ("topics", ["unknown"]), ("topics", ["energy", "energy"]), ("topics", "energy"),
            ("topics", tuple(TOPICS)), ("topics", [*TOPICS, "energy"]), ("person_name", "synthetic"),
        ]
        for field, value in bad:
            with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                CustomTask.model_validate(task(1, **{field: value}))

    def test_board_version_task_limit_and_duplicate_ids(self):
        forty = [task(i) for i in range(MAX_CUSTOM_TASKS)]
        self.assertEqual(len(CustomBoard(version=1, tasks=[CustomTask.model_validate(t) for t in forty]).tasks), 40)
        self.assertEqual(CustomBoard(version=1, tasks=[]).tasks, [])
        for bad in (
            {"version": 1, "tasks": [*forty, task(MAX_CUSTOM_TASKS)]},
            {"version": 1, "tasks": [task(1), task(1, title="Inne zadanie")]},
            {"version": 1, "tasks": [], "owner": "synthetic"},
            {"version": 1, "tasks": ()},
            {"version": 1.0, "tasks": []}, {"version": True, "tasks": []},
            {"version": "1", "tasks": []}, {"version": 2, "tasks": []},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                CustomBoard.model_validate(bad)

    def test_request_has_only_profile_answers_board(self):
        valid = request([]).model_dump()
        for field in valid:
            bad = deepcopy(valid)
            del bad[field]
            with self.subTest(missing=field), self.assertRaises(ValidationError):
                CustomMatchRequest.model_validate(bad)
        with self.assertRaises(ValidationError):
            CustomMatchRequest.model_validate(valid | {"name": "synthetic"})


class CustomMatchTest(unittest.TestCase):
    def test_single_or_multiple_requirements_depend_on_actual_evidence(self):
        first, second, third = task(1), task(2, secondary_skill_ids=["precision"]), task(3, skill_id="systems")
        cases = [
            ({}, ["explore", "explore", "explore"]),
            ({"cycle": 0}, ["develop", "develop", "explore"]),
            (correct_answers("diagnosis"), ["strength", "develop", "explore"]),
            (correct_answers("diagnosis") | {"limits": 2}, ["strength", "develop", "explore"]),
            (correct_answers("diagnosis") | correct_answers("precision"), ["strength", "strength", "explore"]),
            (correct_answers("precision"), ["explore", "develop", "explore"]),
            ({"cycle": 1}, ["develop", "develop", "explore"]),
        ]
        for samples, categories in cases:
            with self.subTest(samples=samples):
                r = match_custom_tasks(request([first, second, third], samples=samples))
                by_id = {row["id"]: row for row in r["matches"]}
                self.assertEqual([by_id[t["id"]]["category"] for t in (first, second, third)], categories)
                self.assertEqual([row["id"] for row in by_id[second["id"]]["skills"]], ["diagnosis", "precision"])
                for row in by_id.values():
                    for skill in row["skills"]:
                        cases = {k: v for k, v in SAMPLES.items() if v.skill == skill["id"]}
                        self.assertEqual(skill["total"], len(cases))
                        self.assertEqual(skill["attempted"], sum(k in cases for k in samples))
                        self.assertEqual(skill["correct"], sum(sample.answer == samples.get(k) for k, sample in cases.items()))
                        self.assertIn(skill["label"], row["reason"])

    def test_eligibility_all_blockers_sectors_and_status_unchanged(self):
        rows = [task(i, sector=sector, minutes=minutes, onsite=onsite, status=status)
                for i, (sector, minutes, onsite, status) in enumerate(
                    product(SECTORS, (15, 60), (False, True), ("done",)), start=1)]
        for sector, minutes, onsite in product(SECTORS, (15, 45, 480), (False, True)):
            with self.subTest(profile=(sector, minutes, onsite)):
                report = match_custom_tasks(request(rows, samples=correct_answers("diagnosis"),
                                                    sector=sector, minutes=minutes, onsite=onsite))
                tasks = {item["id"]: item for item in rows}
                self.assertEqual({row["id"] for row in report["matches"]}, set(tasks))
                for row in report["matches"]:
                    t = tasks[row["id"]]
                    blockers = []
                    if sector != "all" and t["sector"] not in ("all", sector):
                        blockers.append(SECTOR_BLOCKER)
                    if t["minutes"] > minutes:
                        blockers.append(TIME_BLOCKER)
                    if t["onsite"] and not onsite:
                        blockers.append(SITE_BLOCKER)
                    self.assertEqual(row["blockers"], blockers)
                    self.assertEqual(row["eligible"], not blockers)
                    self.assertEqual(row["category"], "strength")
                    self.assertEqual(row["status"], "done")
                self.assertEqual([x["eligible"] for x in report["matches"]],
                                 sorted([x["eligible"] for x in report["matches"]], reverse=True))

    def test_eligible_first_then_categories_never_status_or_id(self):
        rows = [
            task(4, skill_id="planning", status="done"),
            task(2, skill_id="diagnosis", status="planned", minutes=480),
            task(3, skill_id="precision", status="done"),
            task(1, skill_id="diagnosis", status="available"),
            task(5, skill_id="diagnosis", status="done"),
            task(6, skill_id="handover"),
        ]
        report = match_custom_tasks(request(rows, samples=correct_answers("diagnosis") | {"limits": 0}))
        self.assertEqual([item["id"] for item in report["matches"]], [rows[i]["id"] for i in (3, 4, 2, 0, 5, 1)])
        self.assertEqual([item["status"] for item in report["matches"]], ["available", "done", "done", "done", "available", "planned"])

    def test_self_description_is_tiebreak_for_exploration_only(self):
        rows = [task(1, skill_id="diagnosis"), task(2, skill_id="precision")]
        base = match_custom_tasks(request(rows))
        declared = match_custom_tasks(request(rows, behavior={"precision": 3}))
        self.assertEqual(base["matches"][0]["id"], rows[0]["id"])
        self.assertEqual(declared["matches"][0]["id"], rows[1]["id"])
        self.assertTrue(all(x["category"] == "explore" for x in declared["matches"]))
        self.assertTrue(all(x["skills"][0]["attempted"] == 0 for x in declared["matches"]))
        self.assertIn("Samoopis (nie wynik próby)", " ".join(declared["matches"][0]["preferences"]))
        full = correct_answers("diagnosis") | correct_answers("precision")
        self.assertEqual(match_custom_tasks(request(rows, samples=full)),
                         match_custom_tasks(request(rows, samples=full, behavior=dict.fromkeys(CAPABILITIES, 3),
                                                    skills=dict.fromkeys(SKILLS, 3))))

    def test_interests_order_equivalent_learning_options_not_support(self):
        rows = [task(1, skill_id="diagnosis", topics=["data"]), task(2, skill_id="diagnosis", topics=["robots"])]
        data = match_custom_tasks(request(rows, topics=["data"]))
        robots = match_custom_tasks(request(rows, topics=["robots"]))
        self.assertEqual(data["matches"][0]["id"], rows[0]["id"])
        self.assertEqual(robots["matches"][0]["id"], rows[1]["id"])
        self.assertEqual(data["matches"][0]["skills"], robots["matches"][0]["skills"])
        self.assertTrue(all(x["category"] == "explore" for x in data["matches"] + robots["matches"]))

    def test_match_does_not_modify_or_echo_custom_texts_profile_and_assessment(self):
        marker = "<script>synthetic marker 01</script>"
        req = request([task(1, title=marker, description=marker, success=marker, status="planned"),
                       task(2, status="done"), task(3)], samples={"cycle": 0}, behavior={"diagnosis": 3})
        before = deepcopy(req.model_dump())
        old = evaluate_assessment(req.profile, req.answers)
        report = match_custom_tasks(req)
        self.assertEqual(req.model_dump(), before)
        self.assertEqual(evaluate_assessment(req.profile, req.answers), old)
        self.assertEqual(match_custom_tasks(req), report)
        self.assertEqual(CustomMatchReport.model_validate(report).model_dump(), report)
        self.assertNotIn(marker, json.dumps(report, ensure_ascii=False))
        self.assertEqual(set(report), {"version", "matches", "note"})
        for row in report["matches"]:
            self.assertEqual(set(row), {"id", "eligible", "blockers", "category", "reason", "preferences", "skills", "status"})
        self.assertEqual(report["version"], CUSTOM_METHOD)

    def test_empty_board_not_filled_and_maximum_board_retains_every_task(self):
        empty = match_custom_tasks(request([]))
        self.assertEqual(empty["matches"], [])
        rows = [task(i, skill_id="precision", status="done") for i in range(MAX_CUSTOM_TASKS)]
        report = match_custom_tasks(request(rows, samples=correct_answers("precision")))
        self.assertEqual([item["id"] for item in report["matches"]], [t["id"] for t in rows])
        self.assertTrue(all(item["status"] == "done" for item in report["matches"]))


if __name__ == "__main__":
    unittest.main()
