"""Public suggestion contract consumed by the map availability inventory."""
from itertools import product
import unittest

from fastapi.testclient import TestClient

from catalog import EXERCISES, SKILLS, TOPICS
from main import app


class MapAvailabilityContract(unittest.TestCase):
    def profile(self, sector, minutes, onsite, preferences=False):
        return {
            "skills": dict.fromkeys(SKILLS, 3 if preferences else None),
            "topics": list(TOPICS) if preferences else [],
            "goal": "solve" if preferences else "explore",
            "sector": sector, "minutes": minutes, "onsite": onsite,
            "style": [1, 4, 3] if preferences else [None] * 3,
        }

    def test_inventory_partitions_catalogue_in_order_of_hard_filters(self):
        client = TestClient(app)
        for sector, minutes, onsite in product(
            ("all", "industry", "energy", "support"), (1, 15, 30, 45, 60, 480), (False, True)
        ):
            with self.subTest(sector=sector, minutes=minutes, onsite=onsite):
                within = [e for e in EXERCISES if sector in ("all", e.area)]
                by_time = [e for e in within if e.minutes > minutes]
                by_site = [e for e in within if e.minutes <= minutes and e.onsite and not onsite]
                available = [e for e in within if e.minutes <= minutes and (onsite or not e.onsite)]
                expect = {e.id: e for e in available}
                for preference in (False, True):
                    response = client.post("/api/suggest", json=self.profile(sector, minutes, onsite, preference))
                    self.assertEqual(response.status_code, 200, response.text)
                    report = response.json()
                    self.assertEqual(set(report), {"items", "excluded"})
                    self.assertEqual(report["excluded"], {"time": len(by_time), "site": len(by_site)})
                    self.assertEqual(len(report["items"]), len(expect))
                    self.assertEqual({row["id"] for row in report["items"]}, set(expect))
                    for row in report["items"]:
                        item = expect[row["id"]]
                        self.assertEqual((row["minutes"], row["onsite"], row["title"]), (item.minutes, item.onsite, item.title))
                    self.assertEqual(len(available)+len(by_site)+len(by_time),len(within))

    def test_preferences_can_change_order_but_not_availability(self):
        client = TestClient(app)
        neutral = client.post("/api/suggest", json=self.profile("all", 60, True)).json()
        changed_profile = self.profile("all", 60, True)
        changed_profile.update(topics=["energy"], goal="practice", style=[4, 3, 0])
        changed = client.post("/api/suggest", json=changed_profile).json()
        self.assertEqual(neutral["excluded"], changed["excluded"])
        self.assertEqual({i["id"] for i in neutral["items"]}, {i["id"] for i in changed["items"]})
        self.assertNotEqual([i["id"] for i in neutral["items"]], [i["id"] for i in changed["items"]])


if __name__ == "__main__":
    unittest.main()
