"""The journal is a private, versioned record, not another assessment request."""
from copy import deepcopy
import json
import unittest

from fastapi.testclient import TestClient

from catalog import SKILLS
from main import app
from planner import Journal


def journal():
    return dict(version=1, profile=dict(skills=dict.fromkeys(SKILLS), topics=[], goal="explore",
        sector="all", minutes=30, onsite=False, style=[None]*3), entries={}, samples={})


def snapshot():
    return dict(attempt_id="00000000-0000-4000-8000-000000000001",
        saved_at="2024-02-29T10:15:30.125Z", bank_version="retired-bank.1",
        method_version="retired-method.1",
        skills=[dict(id="retired_skill", label="Nazwa z dawnego zestawu", attempted=1, correct=0, total=4)])


def with_history():
    attempt = snapshot()
    return dict(journal(), version=2, history={
        "version":1, "attempts":[attempt], "active_attempt_id":attempt["attempt_id"]})


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)
        self.addCleanup(self.api.close)

    def restore(self, data):
        return self.api.post("/api/plan/restore", json=data)

    def test_legacy_journal_is_not_rewritten_or_given_a_fictitious_snapshot(self):
        data = journal()
        self.assertEqual(self.restore(data).json(), data)
        self.assertNotIn("history", json.loads(Journal.model_validate(data).model_dump_json()))

    def test_retired_bank_and_historical_label_are_preserved_verbatim(self):
        data = with_history()
        response = self.restore(data)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), data)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(self.restore(response.json()).json(), data)

    def test_empty_new_book_and_duplicate_answers_on_distinct_attempts_are_allowed(self):
        data = with_history()
        data["history"]["attempts"] = []
        data["history"]["active_attempt_id"] = None
        self.assertEqual(self.restore(data).json(), data)
        entries = data["history"]["attempts"]
        for n in (1, 2):
            entries.append(dict(snapshot(), attempt_id=f"00000000-0000-4000-8000-{n:012x}"))
        self.assertEqual(self.restore(data).json(), data)

    def test_snapshot_does_not_change_live_plan_calculation(self):
        url = "/api/plan/summary?today=2026-01-01"
        self.assertEqual(self.api.post(url, json=with_history()).json(),
                         self.api.post(url, json=journal()).json())

    def test_reject_foreign_versions_partial_archives_and_unexpected_person_data(self):
        data = with_history()
        cases = [dict(journal(), history=None), dict(journal(), history=data["history"]),
                 dict(journal(), version=2), dict(data, version=True), dict(data, version=3)]
        for field, value in [("version", True), ("version", 2), ("user_id", "someone"),
                             ("active_attempt_id", "00000000-0000-4000-8000-000000000002"),
                             ("attempts", [snapshot(), snapshot()]),
                             ("attempts", [snapshot()] * 41)]:
            cases.append(dict(data, history=dict(data["history"], **{field:value})))
        for item in cases:
            with self.subTest(item=str(item)[:200]):
                self.assertEqual(self.restore(item).status_code, 422)

    def test_dates_versions_and_minimal_shape_are_enforced(self):
        for field, value in [
            ("saved_at", "2026-02-29T00:00:00.000Z"), ("saved_at", "2026-01-01T10:00:00+02:00"),
            ("bank_version", "a" * 41), ("method_version", " v2"), ("attempt_id", "free text"),
            ("attempt_id", "00000000-0000-4000-8000-000000000001\n"), ("answers", {"cycle": 0}),
            ("skills", []), ("skills", snapshot()["skills"] * 9),
            ("skills", snapshot()["skills"] * 2)
        ]:
            with self.subTest(field=field, value=value):
                data = with_history()
                data["history"]["attempts"][0][field] = value
                self.assertEqual(self.restore(data).status_code, 422)

    def test_row_counts_types_and_labels_are_constrained(self):
        for change in [
            {"attempted":True}, {"correct":False}, {"correct":2}, {"attempted":5}, {"correct":-1},
            {"total":0}, {"total":1001}, {"attempted":0}, {"id":"sk ill"}, {"label":"abc\n"},
            {"label":"\u202edane"}, {"label":" "}, {"label":"A"*81}, {"email":"someone"}
        ]:
            with self.subTest(change=change):
                data = with_history()
                data["history"]["attempts"][0]["skills"][0].update(change)
                self.assertEqual(self.restore(data).status_code, 422)

    def test_maximum_entries_returned_but_next_rejected(self):
        data = with_history()
        entries = data["history"]["attempts"]
        for n in range(2, 41):
            row = deepcopy(entries[0])
            row["attempt_id"] = f"00000000-0000-4000-8000-{n:012x}"
            entries.append(row)
        self.assertEqual(self.restore(data).json(), data)
        entries.append(dict(snapshot(), attempt_id="00000000-0000-4000-8000-000000000041"))
        self.assertEqual(self.restore(data).status_code, 422)


if __name__ == "__main__":
    unittest.main()
