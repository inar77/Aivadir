"""The independent practice lab runs using only fictional examples."""
import unittest
from itertools import product

from fastapi.testclient import TestClient

from main import app
from test_workflow import demo_journal, demo_profile


# Expected results calculated independently from the public exercise tables.
# Diagnosis: compare total deviation from twice baseline (9,9,10 min winners).
# Precision: compare corrected net weight with expected (−7,−10,+11 g).
# Planning: only 09:05–09:45, 09:25–10:00, 13:10–13:35 fit.
# Systems: queue empties; unused service doesn't carry forward (4,8,6).
EXPECTED = {
    'diagnosis-delay': ('diagnosis', ['Sprawdzenie', 'Kompletowanie', 'Przekazanie']),
    'precision-pieces': ('precision', ['Zestaw A', 'Zestaw C', 'Zestaw B']),
    'planning-slots': ('planning', ['Okno C', 'Okno B', 'Okno A']),
    'handover-check': ('handover', [
        '„Dokument: 40, pierwsze liczenie: 38. Stanowisko przyjęć: ponowne liczenie do 14:30, wynik do karty.”',
        '„Obowiązuje wersja 2. Wersja 3 jest projektem; weryfikacja do 10:00 przez zespół dokumentacji.”',
        '„Rejestracja potwierdzona, kontrola oznaczenia nadal otwarta. Stanowisko kontroli: do 11:15.”',
    ]),
    'systems-flow': ('systems', ['4 szt.', '8 szt.', '6 szt.']),
}


class PracticeLabTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_catalog_lists_five_subjects_without_answers(self):
        response = self.client.get('/api/practice')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        catalog = response.json()
        self.assertEqual(set(catalog), {'version', 'exercises'})
        self.assertEqual(catalog['version'], 'practice-v1')
        self.assertEqual(len(catalog['exercises']), 5)
        self.assertEqual({row['id']: row['skill'] for row in catalog['exercises']},
                         {id: skill for id, (skill, _) in EXPECTED.items()})
        for row in catalog['exercises']:
            self.assertEqual(set(row), {'id', 'skill', 'title', 'summary', 'variants'})
            self.assertEqual(row['variants'], 3)

    def test_every_variant_yields_unique_deterministic_data_without_answer_key(self):
        for id, (skill, _) in EXPECTED.items():
            distinct = []
            for i in range(3):
                with self.subTest(id=id, variant=i):
                    path = f'/api/practice/{id}?variant={i}'
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers['cache-control'], 'no-store')
                    row = response.json()
                    self.assertEqual(set(row), {'id', 'skill', 'title', 'variant', 'variants', 'scenario',
                                                'columns', 'rows', 'question', 'choices', 'version'})
                    self.assertEqual((row['id'], row['skill'], row['variant'], row['variants'], row['version']),
                                     (id, skill, i, 3, 'practice-v1'))
                    self.assertTrue(all(len(r) == len(row['columns']) for r in row['rows']))
                    self.assertTrue(all(isinstance(value, str) for r in row['rows'] for value in r))
                    self.assertEqual(len(set(row['choices'])), 3)
                    self.assertEqual(row, self.client.get(path).json())
                    distinct.append(row['rows'])
            self.assertNotEqual(distinct[0], distinct[1])
            self.assertNotEqual(distinct[1], distinct[2])
            self.assertNotEqual(distinct[2], distinct[0])
            self.assertEqual(self.client.get(f'/api/practice/{id}').json()['variant'], 0)

    def test_correctness_and_feedback_for_every_possible_choice(self):
        for id, (_, expected) in EXPECTED.items():
            positions = []
            for variant in range(3):
                question = self.client.get(f'/api/practice/{id}?variant={variant}').json()
                positions.append(question['choices'].index(expected[variant]))
                for choice in range(3):
                    with self.subTest(id=id, variant=variant, choice=choice):
                        body = {'variant': variant, 'choice': choice, 'version': question['version']}
                        result = self.client.post(f'/api/practice/{id}/check', json=body)
                        self.assertEqual(result.status_code, 200)
                        response = result.json()
                        self.assertEqual(set(response), {'correct', 'explanation', 'correct_choice', 'version'})
                        self.assertEqual(question['choices'][response['correct_choice']], expected[variant])
                        self.assertEqual(response['correct'], question['choices'][choice] == expected[variant])
                        self.assertGreater(len(response['explanation']), 30)
                        self.assertEqual(response['version'], question['version'])
                        self.assertEqual(response, self.client.post(f'/api/practice/{id}/check', json=body).json())
            self.assertEqual(set(positions), {0, 1, 2})

    def test_invalid_input_is_rejected_without_reflecting_values(self):
        path = '/api/practice/diagnosis-delay'
        self.assertEqual(self.client.get('/api/practice/not-present').status_code, 404)
        valid = {'variant': 0, 'choice': 0, 'version': 'practice-v1'}
        self.assertEqual(self.client.post('/api/practice/not-present/check', json=valid).status_code, 404)
        for variant in ('-1', '3', 'abc'):
            self.assertEqual(self.client.get(f'{path}?variant={variant}').status_code, 422)
        marker = 'fikcyjna-dana-testowa'
        for field, value in (list(product(['variant', 'choice'], [-1, 3, True, 0.0, '0', marker, None]))
                             + [('version', 'practice-v0'), ('version', marker), ('version', 1), (marker, marker)]):
            with self.subTest(field=field, value=value):
                response = self.client.post(f'{path}/check', json=valid | {field: value})
                self.assertEqual(response.status_code, 422)
                self.assertNotIn(marker, response.text)
        self.assertEqual(self.client.post(f'{path}/check', json={'variant': 0, 'choice': 0}).status_code, 422)

    def test_practice_results_neither_update_plan_nor_assessment(self):
        profile = demo_profile()
        journal = demo_journal()
        assessment = {'profile': profile, 'answers': {'samples': {'cycle': 0}}}
        requests = [('/api/assessment', assessment), ('/api/plan/restore', journal),
                    ('/api/plan/summary?today=2026-04-03', journal)]
        before = [self.client.post(path, json=body).json() for path, body in requests]
        for id, variant in product(EXPECTED, range(3)):
            result = self.client.post(f'/api/practice/{id}/check', json={
                'variant': variant, 'choice': 0, 'version': 'practice-v1',
            })
            self.assertEqual(result.status_code, 200)
        self.assertEqual(before, [self.client.post(path, json=body).json() for path, body in requests])

    def test_openapi_documents_only_public_lab_payloads(self):
        spec = self.client.get('/openapi.json').json()
        paths = spec['paths']
        self.assertIn('/api/practice', paths)
        self.assertIn('/api/practice/{id}', paths)
        response = paths['/api/practice/{id}']['get']['responses']['200']
        self.assertEqual(response['content']['application/json']['schema']['$ref'], '#/components/schemas/PracticePrompt')
        self.assertNotIn('correct', spec['components']['schemas']['PracticePrompt']['properties'])
        self.assertNotIn('explanation', spec['components']['schemas']['PracticePrompt']['properties'])
        response_codes = paths['/api/practice/{id}/check']['post']['responses']
        self.assertTrue({'200', '404', '413', '422'}.issubset(response_codes))


if __name__ == '__main__':
    unittest.main()
