"""A missed opportunity to answer is not an incorrect answer in the direction view."""
import unittest
from itertools import product

from assessment import AssessmentAnswers
from assessment_catalog import SAMPLES
from catalog import SKILLS
from development import evaluate_development
from engine import Profile


class DevelopmentExplanationTest(unittest.TestCase):
    def setUp(self):
        self.profile = Profile(skills=dict.fromkeys(SKILLS), topics=[], goal='explore', sector='all',
                               style=[None]*3, minutes=45, onsite=True)
        self.items = [(key, sample) for key, sample in SAMPLES.items() if sample.skill == 'precision']

    def test_partial_coverage_and_partial_accuracy_are_distinct_for_all_answer_patterns(self):
        # Ordinary public report, not a direct call to the text formatter.
        for choices in product((None, False, True), repeat=len(self.items)):
            answers = {key: None if verdict is None else sample.answer if verdict else (sample.answer+1) % 3
                       for (key, sample), verdict in zip(self.items, choices)}
            report = evaluate_development(self.profile, AssessmentAnswers(samples=answers))
            suggestion = next(s for s in report['suggestions'] if s['id']=='quality')
            attempted = sum(verdict is not None for verdict in choices)
            correct = sum(verdict is True for verdict in choices)
            total = len(choices)
            with self.subTest(choices=choices):
                self.assertEqual((suggestion['correct'],suggestion['attempted'],suggestion['total']), (correct,attempted,total))
                self.assertEqual(suggestion['category'], 'explore' if not attempted else 'strength' if correct==total else 'develop')
                reason=suggestion['reason']
                self.assertEqual(reason,suggestion['evidence_note'])
                self.assertIn(f'wykonane próby: {attempted} z {total}',reason)
                if attempted:
                    self.assertIn(f'trafne odpowiedzi: {correct} z {attempted}',reason)
                self.assertEqual('Brak odpowiedzi nie jest wynikiem.' in reason,not attempted)
                self.assertEqual('Pozostałe próby nie były oceniane.' in reason,0 < correct == attempted < total)
                self.assertEqual('Wróć do błędnych odpowiedzi' in reason,0 < correct < attempted)
                self.assertEqual('jeden z wykonanych przykładów' in reason,0 < attempted and not correct)
                self.assertEqual('w nowym przykładzie' in reason,correct==total)

    def test_secondary_area_with_no_answer_is_not_reported_as_a_wrong_answer(self):
        report=evaluate_development(self.profile,AssessmentAnswers(samples={'limits':2}))
        suggestion=next(s for s in report['suggestions'] if s['id']=='bench')
        self.assertIn('Dodatkowo: Dokładność i kontrola (trafne odpowiedzi: 1 z 1; wykonane próby: 1 z 4)',suggestion['reason'])
        report=evaluate_development(self.profile,AssessmentAnswers())
        suggestion=next(s for s in report['suggestions'] if s['id']=='bench')
        self.assertIn('Dodatkowo: Dokładność i kontrola (wykonane próby: 0 z 4)',suggestion['reason'])
        self.assertNotIn('trafne odpowiedzi: 0 z 0',suggestion['reason'])
