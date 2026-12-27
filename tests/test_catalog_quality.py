"""Integralność banku prób i niezależne sprawdzenie rozwiązań z danych tabel."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
import unittest

from fastapi.testclient import TestClient

from assessment_catalog import BANK_VERSION, CAPABILITIES, DUTIES, SAMPLES
from catalog import EXERCISES
from main import app
from test_workflow import demo_profile


def correct_text(key):
    sample = SAMPLES[key]
    return sample.choices[sample.answer]


def amount(label):
    return Fraction(label.split()[0].replace(",", ".").replace("−", "-"))


def minutes_since_midnight(clock):
    hours, minutes = map(int, clock.split(":"))
    return 60 * hours + minutes


class CatalogQualityTest(unittest.TestCase):
    def test_existing_answers_keep_their_meaning(self):
        legacy = {
            "cycle": (0, "Ułożenie"), "batch": (1, "Sprawdź obie rolki na drugiej sprawnej drukarce"),
            "limits": (2, "C"), "units": (0, "45 g"), "order": (1, "X"), "stock": (2, "3 sztuk"),
            "owner": (1, "Jola przeliczy dostawę do 14:30 i zapisze liczbę w karcie"),
            "instruction": (0, "Sprawdź, czy numer wpisu pojawił się na liście"),
            "flow": (2, "3 l/min"), "power": (0, "1 kW"),
        }
        for key, expected in legacy.items():
            with self.subTest(key=key):
                self.assertEqual((SAMPLES[key].answer, correct_text(key)), expected)

    def test_each_capability_has_four_distinct_cases_and_valid_choices(self):
        self.assertEqual(BANK_VERSION, "work-samples.v2")
        self.assertEqual(Counter(item.skill for item in SAMPLES.values()), {key: 4 for key in CAPABILITIES})
        self.assertEqual({e.id for e in EXERCISES}, set(DUTIES))
        for _, _, skills in DUTIES.values():
            self.assertTrue(skills and set(skills) <= CAPABILITIES.keys())
        self.assertEqual(len({s.question for s in SAMPLES.values()}), len(SAMPLES))
        for key, item in SAMPLES.items():
            with self.subTest(key=key):
                self.assertEqual(len(item.choices), 3)
                self.assertEqual(len({c.strip().casefold() for c in item.choices if c.strip()}), 3)
                self.assertIn(item.answer, range(len(item.choices)))
                self.assertTrue(item.prompt.strip() and item.explanation.strip() and item.columns and item.rows)
                self.assertTrue(all(len(row) == len(item.columns) for row in item.rows))

    def test_rejection_rate_counts_relative_to_each_batch(self):
        rates = {name: Fraction(int(rejected), int(total)) for name, total, rejected in SAMPLES["reject_rate"].rows}
        highest = [name for name, rate in rates.items() if rate == max(rates.values())]
        self.assertEqual(highest, [correct_text("reject_rate").split()[-1]])

    def test_inventory_counts_one_delta_per_movement(self):
        unique = {}
        for key, delta in SAMPLES["receipt_ledger"].rows:
            self.assertEqual(unique.setdefault(key, amount(delta)), amount(delta))
        self.assertEqual(amount(correct_text("receipt_ledger")), 50 + sum(unique.values()))

    def test_revision_and_measurement_not_later_entry(self):
        a, b = SAMPLES["revision_window"].rows
        self.assertLess(minutes_since_midnight("11:58"), minutes_since_midnight("12:00"))
        measurement = amount("10,08")
        self.assertTrue(amount(a[2]) <= measurement <= amount(a[3]))
        self.assertFalse(amount(b[2]) <= measurement <= amount(b[3]))
        self.assertEqual(correct_text("revision_window"), f"{a[0]}: wynik w zakresie")

    def test_parallel_finish_depends_on_the_slower_team(self):
        start, first, second, end = [amount(duration) for _, duration, _ in SAMPLES["parallel_path"].rows]
        self.assertEqual(amount(correct_text("parallel_path")), start + max(first, second) + end)

    def test_station_schedule_has_one_feasible_order(self):
        jobs = {key: (int(amount(duration)), minutes_since_midnight(due)) for key, duration, due in SAMPLES["one_station"].rows}
        def feasible(order):
            now = minutes_since_midnight("09:00")
            for key in order:
                duration, due = jobs[key]
                now += duration
                if now > due:
                    return False
            return True
        self.assertEqual([" → ".join(p) for p in permutations(jobs) if feasible(p)], [correct_text("one_station")])

    def test_warehouse_balance_and_physical_energy_import(self):
        backlog = 6
        for _, duration, incoming, outgoing in SAMPLES["buffer_backlog"].rows:
            backlog += amount(duration) * (int(incoming) - int(outgoing))
            self.assertGreaterEqual(backlog, 0)
        self.assertEqual(amount(correct_text("buffer_backlog")), backlog)
        imported = sum(amount(duration) / 60 * max(int(load) - int(pv), 0)
                       for _, duration, pv, load in SAMPLES["grid_intervals"].rows)
        self.assertEqual(amount(correct_text("grid_intervals")), imported)

    def test_public_questions_and_actual_grading_agree_for_each_choice(self):
        with TestClient(app) as client:
            response = client.get("/api/assessment")
            self.assertEqual(response.status_code, 200)
            questions = response.json()["samples"]
            self.assertEqual(set(questions), set(SAMPLES))
            for key, row in questions.items():
                self.assertNotIn("answer", row)
                self.assertNotIn("explanation", row)
                self.assertEqual(row["choices"], list(SAMPLES[key].choices))
            for choice in range(3):
                with self.subTest(choice=choice):
                    response = client.post("/api/assessment", json={
                        "profile": demo_profile(), "answers": {"samples": dict.fromkeys(questions, choice)},
                    })
                    self.assertEqual(response.status_code, 200)
                    result = response.json()
                    self.assertEqual(result["attempted"], len(questions))
                    review = {r["id"]: r for r in result["review"]}
                    self.assertEqual(set(review), set(questions))
                    for key, item in SAMPLES.items():
                        self.assertEqual(review[key]["correct"], choice == item.answer)
                        self.assertEqual(review[key]["explanation"], item.explanation)
