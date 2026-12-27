"""Testy normalnego przepływu i błędów w danych wejściowych."""
from copy import deepcopy
from datetime import date
import unittest

from fastapi.testclient import TestClient

from catalog import SKILLS
from main import app
from planner import Journal, summarize


def demo_profile(**updates):
    return {
        "skills": dict.fromkeys(SKILLS, 1),
        "topics": ["robots", "data"],
        "style": [3, 1, None],
        "minutes": 45,
        "onsite": True,
        "goal": "solve",
        "sector": "all",
        **updates,
    }


def demo_journal():
    return {
        "version": 1,
        "profile": demo_profile(),
        "entries": {
            "quality": {"done": False, "due": None},
            "stock": {"done": False, "due": "2026-04-04"},
            "line": {"done": False, "due": "2026-04-02"},
            "solar": {"done": True, "due": "2026-04-01"},
        },
        "samples": {"line": False},
    }


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_suggestions_change_with_constraints(self):
        response = self.client.post("/api/suggest", json=demo_profile(
            sector="support", onsite=False, minutes=30,
        ))
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual([task["id"] for task in result["items"]], ["stock"])
        self.assertEqual(result["excluded"], {"site": 1, "time": 1})

    def test_unknown_skills_are_reported_separately(self):
        response = self.client.post("/api/suggest", json=demo_profile(
            skills=dict.fromkeys(SKILLS), sector="industry", onsite=False, minutes=15,
        ))
        task = response.json()["items"][0]
        self.assertEqual(task["id"], "quality")
        self.assertEqual(task["practice"], [])
        self.assertEqual(task["unknown"], ["Dokładność", "Analiza danych"])
        self.assertNotIn("answer", task)

    def test_api_checks_the_sample(self):
        self.assertFalse(self.client.post("/api/tasks/line/check", json={"choice": 0}).json()["correct"])
        self.assertTrue(self.client.post("/api/tasks/line/check", json={"choice": 1}).json()["correct"])

    def test_restore_preserves_date_and_negative_answer(self):
        journal = demo_journal()
        response = self.client.post("/api/plan/restore", json=journal)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), journal)
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_restore_rejects_bad_entries(self):
        for key, entry in [
            ("missing", {"done": False, "due": None}),
            ("quality", {"done": False, "due": "2026-02-31"}),
            ("quality", {"done": "false", "due": None}),
        ]:
            with self.subTest(key=key, entry=entry):
                journal = deepcopy(demo_journal())
                journal["entries"][key] = entry
                response = self.client.post("/api/plan/restore", json=journal)
                self.assertEqual(response.status_code, 422)

    def test_plan_orders_open_tasks_by_due_date(self):
        journal = demo_journal()
        result = summarize(Journal.model_validate(journal), date(2026, 4, 3))
        self.assertEqual(result, {
            "completed": 1, "total": 4, "remaining_minutes": 60, "overdue": 1, "next_id": "line",
        })
        journal["entries"]["line"]["done"] = True
        response = self.client.post("/api/plan/summary?today=2026-04-03", json=journal)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["next_id"], "stock")
        self.assertEqual(response.json()["remaining_minutes"], 30)


if __name__ == "__main__":
    unittest.main()
