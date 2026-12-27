"""Boundary checks for the self-directed development recommendations endpoint."""
from copy import deepcopy
import unittest

from fastapi.testclient import TestClient

from api_privacy import MAX_BODY_BYTES
from assessment_catalog import SAMPLES
from main import app
from test_workflow import demo_journal, demo_profile


class DevelopmentApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.path = '/api/development'
        self.body = {
            'profile': demo_profile(),
            'answers': {'behavior': {}, 'samples': {'cycle': SAMPLES['cycle'].answer}},
        }

    def test_api_is_stateless_private_and_deterministic(self):
        initial = self.client.post(self.path, json=self.body)
        self.assertEqual(initial.status_code, 200)
        self.assertEqual(initial.headers['cache-control'], 'no-store')
        self.assertNotIn('set-cookie', initial.headers)
        another = deepcopy(self.body)
        another['answers']['samples'] = {'limits': SAMPLES['limits'].answer}
        self.assertEqual(self.client.post(self.path, json=another).status_code, 200)
        self.assertEqual(initial.json(), self.client.post(self.path, json=self.body).json())
        with TestClient(app) as new_client:
            self.assertEqual(initial.json(), new_client.post(self.path, json=self.body).json())
            self.assertFalse(new_client.cookies)

    def test_report_contains_only_factual_evidence_and_existing_task_ids(self):
        catalog = self.client.get('/api/catalog').json()['tasks']
        result = self.client.post(self.path, json=self.body).json()
        self.assertEqual(set(result), {'method_version', 'bank_version', 'attempted', 'total_samples',
                                       'coverage', 'note', 'suggestions', 'path', 'focus_id'})
        self.assertEqual(result['method_version'], 'development.v1')
        self.assertEqual(result['attempted'], 1)
        self.assertEqual(result['total_samples'], len(SAMPLES))
        self.assertAlmostEqual(result['coverage'], 1 / len(SAMPLES))
        self.assertTrue(result['suggestions'])
        for item in result['suggestions']:
            self.assertIn(item['id'], catalog)
            self.assertGreaterEqual(item['total'], item['attempted'])
            self.assertGreaterEqual(item['attempted'], item['correct'])
            self.assertTrue(item['action'] and item['success'] and item['reason'])
            self.assertEqual(set(item), {'id', 'title', 'area', 'minutes', 'onsite', 'category',
                                        'category_label', 'reason', 'direction', 'preferences', 'evidence_note',
                                        'skill_id', 'skill_label', 'correct',
                                        'attempted', 'total', 'action', 'success'})
        self.assertIn(result['focus_id'], {task['id'] for task in result['suggestions']})
        self.assertEqual([step['number'] for step in result['path']], [1, 2, 3])
        self.assertEqual({step['task_id'] for step in result['path']}, {result['focus_id']})

    def test_no_sample_answers_never_claim_mastery(self):
        body = self.body | {'answers': {'behavior': {'diagnosis': 3}, 'samples': {}}}
        report = self.client.post(self.path, json=body).json()
        self.assertEqual(report['attempted'], 0)
        self.assertTrue(all(item['category'] == 'explore' for item in report['suggestions']))
        self.assertTrue(all(item['correct'] == item['attempted'] == 0 for item in report['suggestions']))

    def test_wrong_and_skipped_samples_are_not_counted_as_supported_strengths(self):
        samples = {'cycle': (SAMPLES['cycle'].answer + 1) % 3, 'batch': None, 'limits': SAMPLES['limits'].answer}
        report = self.client.post(self.path, json=self.body | {'answers': {'samples': samples}}).json()
        self.assertEqual(report['attempted'], 2)
        self.assertTrue(report['suggestions'])
        for item in report['suggestions']:
            bank = {key: value for key, value in SAMPLES.items() if value.skill == item['skill_id']}
            answered = {key: samples[key] for key in bank if samples.get(key) is not None}
            right = sum(answered[key] == bank[key].answer for key in answered)
            self.assertEqual((item['correct'], item['attempted'], item['total']), (right, len(answered), len(bank)))
            if not right:
                self.assertNotEqual(item['category'], 'strength')

    def test_constraints_apply_to_tasks_and_path(self):
        profile = self.body['profile'] | {'sector': 'support', 'onsite': False, 'minutes': 15}
        body = self.body | {'profile': profile}
        result = self.client.post(self.path, json=body).json()
        self.assertEqual([item['id'] for item in result['suggestions']], ['stock'])
        self.assertEqual(result['focus_id'], 'stock')
        self.assertTrue(all(step['task_id'] == 'stock' for step in result['path']))
        body['profile']['minutes'] = 1
        result = self.client.post(self.path, json=body).json()
        self.assertEqual(result['suggestions'], [])
        self.assertEqual(result['path'], [])
        self.assertIsNone(result['focus_id'])

    def test_alternative_focus_changes_only_the_chosen_path(self):
        default = self.client.post(self.path, json=self.body).json()
        alternative = next(item['id'] for item in default['suggestions'] if item['id'] != default['focus_id'])
        selected = self.client.post(self.path, json=self.body, params={'focus_id': alternative})
        self.assertEqual(selected.status_code, 200)
        changed = selected.json()
        self.assertEqual(changed['suggestions'], default['suggestions'])
        for field in ('method_version', 'bank_version', 'attempted', 'total_samples', 'coverage'):
            self.assertEqual(changed[field], default[field])
        self.assertEqual(changed['focus_id'], alternative)
        self.assertEqual([step['number'] for step in changed['path']], [1, 2, 3])
        self.assertEqual({step['task_id'] for step in changed['path']}, {alternative})
        self.assertNotEqual(changed['path'], default['path'])
        self.assertEqual(default, self.client.post(self.path, json=self.body).json())

    def test_invalid_or_unavailable_focus_does_not_echo_input(self):
        # The familiar ID "line" exists but cannot be chosen for this request.
        body = self.body | {'profile': self.body['profile'] | {'sector': 'support', 'onsite': False, 'minutes': 15}}
        for focus in ('line', 'FIKCYJNY-IDENTYFIKATOR', '', 'A' * 33):
            with self.subTest(focus=focus):
                result = self.client.post(self.path, json=body, params={'focus_id': focus})
                self.assertEqual(result.status_code, 422)
                self.assertEqual(result.headers['cache-control'], 'no-store')
                self.assertNotIn('"input"', result.text)
                if focus:
                    self.assertNotIn(focus, result.text)
                self.assertEqual(result.json()['detail'][0]['loc'], ['query'])
        self.assertEqual(self.client.post(self.path, json=body).json()['focus_id'], 'stock')

    def test_boundary_validation_preserves_existing_privacy_guards(self):
        marker = 'DANE-FIKCYJNE-DO-TESTU'
        bodies = [
            self.body | {marker: marker},
            self.body | {'profile': self.body['profile'] | {'minutes': marker}},
            self.body | {'answers': {'samples': {marker: 1}}},
            self.body | {'answers': {'samples': {'cycle': True}}},
            self.body | {'answers': {'samples': {'cycle': 3}}},
            {'profile': self.body['profile']},
        ]
        for value in bodies:
            with self.subTest(value=value):
                result = self.client.post(self.path, json=value)
                self.assertEqual(result.status_code, 422)
                self.assertNotIn(marker, result.text)
                self.assertEqual(result.headers['cache-control'], 'no-store')
                self.assertNotIn('"input"', result.text)
        result = self.client.post(self.path, headers={'content-type': 'application/json'},
                                  content=b'{}'.ljust(MAX_BODY_BYTES + 1, b' '))
        self.assertEqual(result.status_code, 413)

    def test_development_does_not_change_existing_api_or_plan(self):
        paths = [('/api/assessment', self.body), ('/api/plan/restore', demo_journal()),
                 ('/api/plan/summary?today=2026-04-04', demo_journal()),
                 ('/api/suggest', self.body['profile'])]
        responses = [self.client.post(path, json=data) for path, data in paths]
        self.assertTrue(all(result.status_code == 200 for result in responses))
        initial = [result.json() for result in responses]
        self.assertEqual(self.client.post(self.path, json=self.body).status_code, 200)
        self.assertEqual(initial, [self.client.post(path, json=data).json() for path, data in paths])

    def test_development_contract_is_in_openapi(self):
        spec = self.client.get('/openapi.json').json()
        route = spec['paths'][self.path]['post']
        self.assertEqual(route['requestBody']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/AssessmentRequest')
        self.assertTrue({'200', '413', '422'}.issubset(route['responses']))
        self.assertEqual(route['responses']['200']['content']['application/json']['schema']['$ref'],
                         '#/components/schemas/DevelopmentReport')


if __name__ == '__main__':
    unittest.main()
