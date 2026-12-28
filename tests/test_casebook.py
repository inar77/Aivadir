"""Independent checks of the casebook through its public, stateless HTTP API."""
import unittest
from itertools import product

from fastapi.testclient import TestClient
from main import app


# Recomputed independently from all three rows of each public worksheet.
# Triples: correct row, arithmetic expected for EACH row, sound note.
ANSWERS = {
    'weigh': [('b', (1, 10, 3), 'n2'), ('c', (2, 2, 11), 'n3'), ('a', (9, 1, 4), 'n1')],
    'schedule': [('a', (10, -10, -5), 'n3'), ('b', (-3, 7, -10), 'n1'), ('c', (-3, -3, 0), 'n2')],
    'edition': [('c', (0, 3, 7), 'n1'), ('a', (9, 0, 2), 'n2'), ('b', (3, 6, 0), 'n3')],
}


class CasebookTest(unittest.TestCase):
    def setUp(self):
        self.http = TestClient(app)
        self.addCleanup(self.http.close)

    def read(self, response, status=200):
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn('no-store', response.headers['cache-control'])
        self.assertNotIn('set-cookie', response.headers)
        return response.json()

    def test_source_data_and_no_answer_keys(self):
        catalog = self.read(self.http.get('/api/casebook'))
        self.assertEqual(catalog['version'], 'casebook.v1')
        self.assertEqual([x['id'] for x in catalog['cases']], list(ANSWERS))
        self.assertTrue(all(x['variants'] == 3 for x in catalog['cases']))
        for name in ANSWERS:
            distinct = []
            for i in range(3):
                url = f'/api/casebook/{name}?variant={i}'
                p = self.read(self.http.get(url))
                self.assertEqual(p, self.read(self.http.get(url)))
                self.assertEqual((p['id'], p['version'], p['variant']), (name, catalog['version'], i))
                self.assertEqual([r['id'] for r in p['rows']], list('abc'))
                self.assertTrue(all(len(r['values']) == len(p['columns']) for r in p['rows']))
                self.assertEqual([r['id'] for r in p['decisions']], ['n1', 'n2', 'n3'])
                self.assertTrue({'key','checks','expected','answer','correct','complete','solution'}.isdisjoint(p))
                self.assertTrue(all(set(r) == {'id', 'text'} for r in p['decisions']))
                self.assertTrue(all(set(r) == {'id','label','values'} for r in p['rows']))
                distinct.append((p['facts'], p['rows']))
            self.assertTrue(all(distinct[i] != distinct[j] for i,j in [(0,1),(1,2),(0,2)]))

    def test_every_row_and_decision_and_calculation_independently(self):
        for name, variants in ANSWERS.items():
            for i, (best, expected, note) in enumerate(variants):
                url = f'/api/casebook/{name}/check'
                for row_index, nudge, decision in product(range(3), (0,1), ('n1','n2','n3')):
                    row = 'abc'[row_index]
                    answer = {'version':'casebook.v1', 'variant':i, 'row_id':row, 'value':expected[row_index]+nudge, 'decision_id':decision}
                    result = self.read(self.http.post(url, json=answer))
                    bits = (row == best, nudge == 0, decision == note)
                    self.assertEqual(result['id'], name)
                    self.assertEqual({k:result[k] for k in answer}, answer)
                    self.assertEqual([x['step'] for x in result['checks']], ['record','calculation','decision'])
                    self.assertEqual(tuple(x['correct'] for x in result['checks']), bits)
                    self.assertEqual(result['complete'], all(bits))
                    self.assertTrue(result['checks'][1]['expected'].startswith(str(expected[row_index])+' '))
                    self.assertTrue(all(x['explanation'] and x['expected'] for x in result['checks']))

    def test_strict_version_bounds_and_no_echo(self):
        good={'version':'casebook.v1','variant':0,'row_id':'b','value':10,'decision_id':'n2'}
        marker='dane-prywatne-test'
        self.read(self.http.get('/api/casebook/' + marker), 404)
        for key, v in [('version',marker),('variant',-1),('variant',3),('variant','0'),('variant',True),('row_id',marker),
                       ('value',-10000),('value',10000),('value',7.0),('value','7'),('value',True),('decision_id',marker),(marker,marker)]:
            with self.subTest(key=key,v=v):
                r=self.http.post('/api/casebook/weigh/check',json={**good,key:v});self.read(r,422);self.assertNotIn(marker,r.text)
        for v in ('-1','3',marker):
            r=self.http.get('/api/casebook/weigh',params={'variant':v});self.read(r,422);self.assertNotIn(marker,r.text)
        self.read(self.http.post('/api/casebook/weigh/check',content=b'{'+b' '*(512*1024)),413)

    def test_repeated_check_does_not_change_old_lab_or_profile(self):
        version=self.read(self.http.get('/api/practice'))
        p=self.read(self.http.get('/api/assessment'));self.assertEqual(len(version['exercises']),5)
        original=self.read(self.http.get('/api/practice/diagnosis-delay?variant=2'))
        url='/api/casebook/schedule/check';body={'version':'casebook.v1','variant':2,'row_id':'c','value':0,'decision_id':'n2'}
        a=self.read(self.http.post(url,json=body));self.assertTrue(a['complete']);self.assertEqual(a,self.read(self.http.post(url,json=body)))
        self.assertEqual(p,self.read(self.http.get('/api/assessment')));self.assertEqual(version,self.read(self.http.get('/api/practice')))
        self.assertEqual(original,self.read(self.http.get('/api/practice/diagnosis-delay?variant=2')))
        self.assertFalse(self.http.cookies)


if __name__=='__main__': unittest.main()
