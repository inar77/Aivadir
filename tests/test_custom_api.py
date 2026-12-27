"""HTTP boundary of the optional, locally owned task board. Synthetic data only."""
from copy import deepcopy
import unittest

from fastapi.testclient import TestClient

from api_privacy import MAX_BODY_BYTES
from assessment_catalog import SAMPLES
from main import app
from test_workflow import demo_journal, demo_profile


MARKER = 'FIKCYJNY-TEKST-ZADANIA'


def task(index=1, **updates):
    return {
        'id': f'00000000-0000-4000-8000-{index:012x}',
        'title': f'Zadanie ćwiczebne {index}',
        'description': 'Przygotuj fikcyjną tabelę odczytów i zaznacz brakujące wartości.',
        'success': 'Tabela zawiera wartości, jednostki i opis braków.',
        'skill_id': 'diagnosis',
        'secondary_skill_ids': [],
        'sector': 'all',
        'minutes': 15,
        'onsite': False,
        'topics': ['data'],
        'status': 'available',
        **updates,
    }


def board(*tasks):
    return {'version': 1, 'tasks': list(tasks)}


def match_request(plan, *, profile=None, samples=None):
    return {'board': plan, 'profile': profile or demo_profile(),
            'answers': {'samples': samples or {}}}


class CustomApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.match = '/api/custom/match'
        self.restore = '/api/custom/restore'

    def assert_private(self, response):
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
        self.assertNotIn('set-cookie', response.headers)

    def test_explicit_restore_round_trip_preserves_only_the_board(self):
        sample = board(task(1), task(2, title='Porównanie odczytów – próba', status='done'),
                       task(3, title='Czytelna karta', status='planned'))
        result = self.client.post(self.restore, json=sample)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), sample)
        self.assertEqual(set(result.json()), {'version', 'tasks'})
        self.assert_private(result)

    def test_match_gives_factual_evidence_and_never_echoes_board_free_text(self):
        # One fully answered area is insufficient for a task requiring a second one.
        data = board(task(title=MARKER, description=MARKER, success=MARKER,
                          secondary_skill_ids=['precision']))
        completed_diagnosis = {key: value.answer for key, value in SAMPLES.items() if value.skill == 'diagnosis'}
        response = self.client.post(self.match, json=match_request(data, samples=completed_diagnosis))
        self.assertEqual(response.status_code, 200)
        self.assert_private(response)
        self.assertNotIn(MARKER, response.text)
        self.assertNotIn('"description"', response.text)
        result = response.json()
        self.assertEqual(set(result), {'version', 'matches', 'note'})
        self.assertEqual(result['version'], 'custom.v1')
        self.assertEqual(len(result['matches']), 1)
        row = result['matches'][0]
        self.assertEqual(set(row), {'id', 'eligible', 'blockers', 'category', 'reason', 'preferences', 'skills', 'status'})
        self.assertEqual(row['id'], data['tasks'][0]['id'])
        self.assertEqual(row['category'], 'develop')
        self.assertTrue(row['eligible'])
        self.assertEqual(row['blockers'], [])
        areas = {item['id']: item for item in row['skills']}
        self.assertEqual(set(areas), {'diagnosis', 'precision'})
        self.assertEqual(areas['diagnosis']['support'], 'supported')
        self.assertEqual(areas['diagnosis']['correct'], len(completed_diagnosis))
        self.assertEqual(areas['diagnosis']['attempted'], len(completed_diagnosis))
        self.assertEqual(areas['precision']['correct'], 0)
        self.assertEqual(areas['precision']['attempted'], 0)
        self.assertEqual(areas['precision']['support'], 'missing')
        samples = {key: value.answer for key, value in SAMPLES.items() if value.skill in ('diagnosis', 'precision')}
        full = self.client.post(self.match, json=match_request(data, samples=samples)).json()
        self.assertEqual(full['matches'][0]['category'], 'strength')
        self.assertTrue(all(i['correct'] == i['attempted'] == i['total'] for i in full['matches'][0]['skills']))

    def test_capacity_filters_and_board_status_are_separate_from_evidence(self):
        data = board(task(1, sector='all', minutes=15, status='done'),
                     task(2, sector='industry', minutes=30, onsite=True, status='planned'),
                     task(3, sector='support', minutes=15, status='available'))
        body = match_request(data, profile=demo_profile(sector='support', minutes=15, onsite=False))
        result = self.client.post(self.match, json=body).json()
        self.assertEqual(len(result['matches']), 3)
        rows = {r['id']: r for r in result['matches']}
        for entry in data['tasks']:
            row = rows[entry['id']]
            self.assertEqual(row['status'], entry['status'])
            self.assertEqual(row['category'], 'explore')
            self.assertTrue(all(skill['attempted'] == skill['correct'] == 0 for skill in row['skills']))
        blocked = rows[data['tasks'][1]['id']]
        self.assertFalse(blocked['eligible'])
        self.assertEqual(blocked['blockers'], ['Inny obszar pracy', 'Za mało dostępnego czasu', 'Wymaga pracy na miejscu'])
        self.assertTrue(rows[data['tasks'][0]['id']]['eligible'])
        self.assertTrue(rows[data['tasks'][2]['id']]['eligible'])

    def test_self_description_and_preferences_are_not_evidence(self):
        data = board(task())
        body = match_request(data)
        body['profile']['skills'] = dict.fromkeys(body['profile']['skills'], 3)
        body['answers']['behavior'] = {'diagnosis': 3}
        result = self.client.post(self.match, json=body)
        self.assertEqual(result.status_code, 200)
        row = result.json()['matches'][0]
        self.assertEqual(row['category'], 'explore')
        self.assertTrue(all(i['correct'] == i['attempted'] == 0 for i in row['skills']))

    def test_invalid_board_or_request_returns_422_without_unsafe_echo(self):
        invalid = [
            board(task(id=MARKER)), board(task(id='00000000-0000-1000-8000-000000000001')),
            board(task(title='A'*81)), board(task(description='B'*301)), board(task(success='C'*201)),
            board(task(title='')), board(task(description='')), board(task(success='')),
            board(task(description=MARKER+'\n')), board(task(title=MARKER+'\t')),
            board(task(skill_id=MARKER)), board(task(secondary_skill_ids=['diagnosis'])),
            board(task(secondary_skill_ids=['precision','precision'])), board(task(topics=[MARKER])),
            board(task(topics=['data','data'])), board(task(sector=MARKER)),
            board(task(minutes=True)), board(task(minutes='15')), board(task(minutes=0)),
            board(task(onsite='false')), board(task(status=MARKER)), board(task(**{MARKER: MARKER})),
            board(task(1), task(1, title='Inny tytuł')),
            board(task()) | {'version': 2}, board(task()) | {'version': '1'},
            board(task()) | {'version': True}, board(task()) | {'version': 1.0},
            board(task()) | {'profile': demo_profile()},
        ]
        for value in invalid:
            for path, body in ((self.restore, value), (self.match, match_request(value))):
                with self.subTest(path=path, body=body):
                    result = self.client.post(path, json=body)
                    self.assertEqual(result.status_code, 422, result.text)
                    self.assert_private(result)
                    self.assertNotIn(MARKER, result.text)
                    self.assertNotIn('"input"', result.text)
        bad = match_request(board(task())) | {MARKER: MARKER}
        result = self.client.post(self.match, json=bad)
        self.assertEqual(result.status_code, 422)
        self.assertNotIn(MARKER, result.text)
        malformed = self.client.post(self.restore, content='{"version":1,"tasks":[' + MARKER,
                                     headers={'content-type': 'application/json'})
        self.assertEqual(malformed.status_code, 422)
        self.assertNotIn(MARKER, malformed.text)

    def test_maximum_board_size_and_empty_board(self):
        data = board(*(task(i, title='ą'*80, description='ż'*300, success='y'*200) for i in range(1, 41)))
        valid = self.client.post(self.restore, json=data)
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json(), data)
        full = self.client.post(self.match, json=match_request(data))
        self.assertEqual(full.status_code, 200)
        self.assertEqual(len(full.json()['matches']), 40)
        data['tasks'].append(task(41))
        self.assertEqual(self.client.post(self.restore, json=data).status_code, 422)
        self.assertEqual(self.client.post(self.match, json=match_request(data)).status_code, 422)
        empty = self.client.post(self.match, json=match_request(board())).json()
        self.assertEqual(empty['matches'], [])
        self.assertEqual(self.client.post(self.restore, json=board()).json(), board())
        for path in (self.restore, self.match):
            payload = b'{}'.ljust(MAX_BODY_BYTES + 1, b' ')
            result = self.client.post(path, content=payload, headers={'content-type': 'application/json'})
            self.assertEqual(result.status_code, 413)
            self.assert_private(result)

    def test_custom_board_is_stateless_and_existing_workflow_is_unchanged(self):
        sample = board(task())
        body = match_request(sample)
        profile = body['profile']
        journal = demo_journal()
        original = self.client.post(self.match, json=body).json()
        existing_paths = [('/api/assessment', {'profile': profile, 'answers': body['answers']}),
                          ('/api/development', {'profile': profile, 'answers': body['answers']}),
                          ('/api/plan/restore', journal), ('/api/plan/summary?today=2026-04-04', journal)]
        before = [self.client.post(path, json=value).json() for path, value in existing_paths]
        changed = deepcopy(sample)
        changed['tasks'][0]['status'] = 'done'
        self.assertEqual(self.client.post(self.restore, json=changed).status_code, 200)
        self.assertEqual(self.client.post(self.match, json=match_request(changed)).json()['matches'][0]['status'], 'done')
        self.assertEqual(self.client.post(self.match, json=body).json(), original)
        with TestClient(app) as new_client:
            self.assertEqual(new_client.post(self.match, json=match_request(board())).json()['matches'], [])
            self.assertEqual(new_client.post(self.match, json=body).json(), original)
            self.assertFalse(new_client.cookies)
        self.assertEqual(before, [self.client.post(path, json=value).json() for path, value in existing_paths])

    def test_openapi_documents_custom_board_endpoints_and_errors(self):
        spec = self.client.get('/openapi.json').json()
        for path, request_model, response_model in ((self.restore, 'CustomBoard', 'CustomBoard'),
                                                    (self.match, 'CustomMatchRequest', 'CustomMatchReport')):
            route = spec['paths'][path]['post']
            self.assertEqual(route['requestBody']['content']['application/json']['schema']['$ref'],
                             f'#/components/schemas/{request_model}')
            self.assertEqual(route['responses']['200']['content']['application/json']['schema']['$ref'],
                             f'#/components/schemas/{response_model}')
            self.assertTrue({'200', '413', '422'}.issubset(route['responses']))
        self.assertEqual(set(spec['components']['schemas']['CustomBoard']['properties']), {'version', 'tasks'})


if __name__ == '__main__':
    unittest.main()
