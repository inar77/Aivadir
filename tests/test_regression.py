"""Publiczne ścieżki Aivadir: bez bazy użytkowników, makiet fetch i utrwalania sesji."""
import unittest

from fastapi.testclient import TestClient

from assessment_catalog import SAMPLES
from catalog import BY_ID
from main import app


def anonymous_profile(catalog):
    return {
        "skills": dict.fromkeys(catalog["skills"]),
        "topics": [], "goal": "explore", "sector": "all",
        "style": [None] * len(catalog["style"]), "minutes": 45, "onsite": False,
    }


class PersonalPracticeFlow(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.catalog = self.client.get("/api/catalog").json()
        self.profile = anonymous_profile(self.catalog)

    def private_json(self, response, status=200):
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn("no-store", response.headers.get("cache-control", ""))
        self.assertNotIn("set-cookie", response.headers)
        return response.json()

    def post(self, url, data):
        return self.private_json(self.client.post(url, json=data))

    def test_from_public_questions_to_feedback_then_personal_plan(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("text/html", home.headers["content-type"])
        self.assertNotIn("set-cookie", home.headers)

        bank = self.private_json(self.client.get("/api/assessment"))["samples"]
        good, bad, skipped, *_ = bank
        for public in bank.values():
            self.assertTrue(public["choices"])
            self.assertTrue({"answer", "explanation"}.isdisjoint(public))

        right = SAMPLES[good].answer
        wrong = (SAMPLES[bad].answer + 1) % len(bank[bad]["choices"])
        answers = {"behavior": {}, "samples": {good: right, bad: wrong, skipped: None}}
        request = {"profile": self.profile, "answers": answers}
        result = self.post("/api/assessment", request)
        self.assertEqual(result["attempted"], 2)
        self.assertEqual(result["total_samples"], len(bank))
        self.assertEqual(sum(skill["correct"] for skill in result["skills"]), 1)
        grades = {row["id"]: row for row in result["review"]}
        self.assertEqual(set(grades), {good, bad})
        self.assertIs(grades[good]["correct"], True)
        self.assertIs(grades[bad]["correct"], False)
        self.assertTrue(all(row["explanation"].strip() for row in grades.values()))
        self.assertEqual(self.post("/api/assessment", request), result)

        available = self.post("/api/suggest", self.profile)["items"]
        by_id = {task["id"]: task for task in available}
        self.assertTrue(result["duties"])
        self.assertTrue(all(not row["onsite"] and row["minutes"] <= self.profile["minutes"]
                            for row in result["duties"]))
        task_id = result["duties"][0]["id"]
        task = by_id[task_id]
        self.assertIn(task_id, self.catalog["tasks"])
        self.assertNotIn("answer", task)
        answer = BY_ID[task_id].answer
        route = f"/api/tasks/{task_id}/check"
        for choice, expected in (((answer + 1) % len(task["choices"]), False), (answer, True)):
            checked = self.post(route, {"choice": choice})
            self.assertIs(checked["correct"], expected)
            self.assertTrue(checked["explanation"].strip())

        journal = {"version": 1, "profile": self.profile,
                   "entries": {task_id: {"duty": True, "done": False, "due": "2027-01-03"}},
                   "samples": {task_id: True}, "assessment": answers}
        loaded = self.post("/api/plan/restore", journal)
        self.assertEqual(loaded, journal)
        summary_url = "/api/plan/summary?today=2027-01-04"
        before = self.post(summary_url, loaded)
        self.assertEqual((before["completed"], before["total"], before["overdue"]), (0, 1, 1))
        self.assertEqual(before["next_id"], task_id)
        self.assertEqual(before["remaining_minutes"], task["minutes"])
        loaded["entries"][task_id]["done"] = True
        after = self.post(summary_url, loaded)
        self.assertEqual((after["completed"], after["overdue"], after["remaining_minutes"]), (1, 0, 0))
        self.assertIsNone(after["next_id"])

        # Osobny klient zaczyna od pustego planu; samo wysłanie pierwszego niczego nie zapisuje.
        with TestClient(app) as new_client:
            clean = {"version": 1, "profile": self.profile, "entries": {}, "samples": {}}
            empty = self.private_json(new_client.post(summary_url, json=clean))
            self.assertEqual(empty["total"], 0)
            self.assertIsNone(empty["next_id"])
            self.assertFalse(new_client.cookies)

    def test_no_claims_if_nothing_was_observed(self):
        bank = self.private_json(self.client.get("/api/assessment"))
        report = self.post("/api/assessment", {
            "profile": self.profile,
            "answers": {"behavior": dict.fromkeys(bank["capabilities"], 3), "samples": {}},
        })
        self.assertEqual(report["attempted"], 0)
        self.assertFalse(report["review"])
        self.assertTrue(all(skill["support"] == "missing" for skill in report["skills"]))
        self.assertEqual(report["duties"], [])

    def test_validation_does_not_repeat_personal_payload(self):
        # Zwykła literówka formatu: klient nie powinien otrzymać kopii wartości w błędzie.
        marker = "FIKCYJNY-PROFIL-QA"
        response = self.client.post("/api/suggest", json={**self.profile, "minutes": marker})
        error = self.private_json(response, 422)
        self.assertTrue(error)
        self.assertNotIn(marker, response.text)
        self.assertNotIn('"input":', response.text)


if __name__ == "__main__":
    unittest.main()
