"""Plan summary accuracy, backwards compatibility and minimal data interface."""
from datetime import date
import unittest

from fastapi.testclient import TestClient
from main import app
from planner import PlanEntry
from catalog import SKILLS


class PlanMinimumTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.url = "/api/plan/summary?today=2026-12-28"
        self.entries = {"line": {"due": "2026-12-27"}, "guide": {"done": True}}
        self.profile = {"sector": "all", "minutes": 30, "onsite": False,
                        "style": [None]*3, "topics": [], "skills": dict.fromkeys(SKILLS), "goal": "explore"}

    def test_minimal_body(self):
        result = self.client.post(self.url, json={"entries": self.entries})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json(), {
            "completed": 1, "total": 2, "remaining_minutes": 30,
            "overdue": 1, "next_id": "line"
        })
        self.assertEqual(result.headers["cache-control"], "no-store")

    def test_legacy_body_and_minimal_body_agree(self):
        # Obtain an existing valid legacy profile from the public model.
        legacy = {"version":1,"profile":self.profile,
                  "entries":self.entries,"samples":{}}
        a = self.client.post(self.url, json=legacy)
        b = self.client.post(self.url, json={"entries":self.entries})
        self.assertEqual(a.status_code, 200, a.text)
        self.assertEqual(a.json(), b.json())

    def test_not_epoch_or_invalid_calendar_date(self):
        for due in (0, 86400, True, 0.0, "0", "20261228", "2026-02-30", "2026-12-28T00:00:00"):
            with self.subTest(due=due):
                response = self.client.post(self.url, json={"entries":{"line":{"due":due}}})
                self.assertEqual(response.status_code, 422, response.text)
        for day in ("0", "86400", "20261228", "2026-02-30"):
            result = self.client.post("/api/plan/summary?today="+day, json={"entries":{}})
            self.assertEqual(result.status_code, 422, result.text)

    def test_date_roundtrip_and_domain(self):
        self.assertEqual(PlanEntry(due=date(2028,2,29)).model_dump(mode="json")["due"], "2028-02-29")
        self.assertEqual(self.client.post(self.url,json={"entries":{"line":{"due":None}}}).status_code, 200)
        self.assertEqual(self.client.post(self.url,json={"entries":{"not-a-task":{}}}).status_code, 422)

    def test_legacy_restore_rejects_numeric_due(self):
        body={"version":1,"profile":self.profile,
              "entries":{"line":{"due":0}},"samples":{}}
        response=self.client.post("/api/plan/restore",json=body)
        self.assertEqual(response.status_code,422,response.text)


if __name__ == "__main__":
    unittest.main()
