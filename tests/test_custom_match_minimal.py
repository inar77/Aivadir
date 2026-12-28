"""Equivalent scoring for legacy boards and deliberate text-free matching contracts."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from assessment import BANK_VERSION,METHOD_VERSION
from main import app
from test_custom_api import task,board,match_request
from assessment_catalog import SAMPLES

MATCH='/api/custom/match';RESTORE='/api/custom/restore'; VERSION='custom.requirements.v1'
META={'id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'}
PIN=dict(bank_version=BANK_VERSION,method_version=METHOD_VERSION)
TEXT='Syntetyczna notatka w prywatnym pliku'

def reduced(b):return {'version':VERSION,'tasks':[{k:item[k] for k in META} for item in b['tasks']]}

class MinimalCustomTest(unittest.TestCase):
    def setUp(self):self.c=TestClient(app);self.addCleanup(self.c.close)
    def post(self,b,**kw):return self.c.post(MATCH,json=dict(match_request(b),**kw))
    def test_equivalent_optional_pin_and_earnings_free_learning_output(self):
        full=board(task(1,title=TEXT,description=TEXT,success=TEXT,secondary_skill_ids=['precision']),
                   task(2,sector='industry',minutes=45,onsite=True,status='planned'),task(3,status='done'))
        for pin in ({},PIN):
            for answered in ({},{k:v.answer for k,v in SAMPLES.items() if v.skill in {'diagnosis','precision'}}):
                for b in (board(),full):
                    left=self.c.post(MATCH,json=dict(match_request(b,samples=answered),**pin));right=self.c.post(MATCH,json=dict(match_request(reduced(b),samples=answered),**pin))
                    with self.subTest(pinned=bool(pin),answered=len(answered),size=len(b['tasks'])):
                        self.assertEqual((left.status_code,right.status_code),(200,200))
                        self.assertEqual(left.content,right.content)
                        self.assertNotIn(TEXT,right.text)
                        self.assertNotIn('set-cookie',right.headers);self.assertEqual(right.headers['cache-control'],'no-store')
    def test_exact_capacity_and_stable_order(self):
        full=board(*(task(i+1,minutes=1+i,title=TEXT) for i in range(40)))
        left=self.post(full,**PIN);right=self.post(reduced(full),**PIN)
        self.assertEqual((left.status_code,right.status_code),(200,200));self.assertEqual(left.content,right.content)
        self.assertEqual(len(right.json()['matches']),40)
    def test_minimal_contract_cannot_be_guessed_or_mixed(self):
        full=board(task());mini=reduced(full)
        for obj in [dict(mini,version=1),dict(full,version=VERSION),
                    dict(mini,version=True),dict(full,version=1.0),dict(mini,version='1'),dict(mini,version='custom.requirements.v2'),
                    {'tasks':mini['tasks']},dict(mini,extra=1),
                    dict(mini,tasks=[dict(mini['tasks'][0],title=TEXT)]),
                    dict(mini,tasks=[{k:v for k,v in mini['tasks'][0].items() if k!='status'}])]:
            with self.subTest(version=obj.get('version'),fields=len(obj['tasks'][0])):self.assertEqual(self.post(obj).status_code,422)
    def test_guards_and_identical_stale_pin_precedence(self):
        full=board(task());mini=reduced(full);r=mini['tasks'][0]
        trials=[dict(mini,tasks=[r]*41),dict(mini,tasks=[r,r]),
                dict(mini,tasks=[dict(r,minutes=0)]),dict(mini,tasks=[dict(r,onsite=1)]),
                dict(mini,tasks=[dict(r,secondary_skill_ids=['precision']*3)]),
                dict(mini,tasks=[dict(r,secondary_skill_ids=[r['skill_id']])]),
                dict(mini,tasks=[dict(r,topics=['data','data'])]),dict(mini,tasks=[dict(r,sector='other')])]
        for item in trials:
            with self.subTest(field=str(item)[:70]):
                self.assertEqual(self.post(item,**PIN).status_code,422)
                with patch('main.match_custom_tasks') as matcher:
                    self.assertEqual(self.post(item,bank_version='archive.v0',method_version=METHOD_VERSION).status_code,409)
                    matcher.assert_not_called()
    def test_restore_remains_full_board_only_and_match_has_no_side_effects(self):
        original=board(task(title=TEXT,description=TEXT,success=TEXT));saved=deepcopy(original)
        self.assertEqual(self.c.post(RESTORE,json=reduced(original)).status_code,422)
        self.assertEqual(self.c.post(RESTORE,json=dict(reduced(original),version=1)).status_code,422)
        self.assertEqual(self.c.post(RESTORE,json=original).json(),saved)
        self.assertEqual(self.post(reduced(original),**PIN).status_code,200)
        self.assertEqual(self.c.post(RESTORE,json=original).json(),saved)
    def test_openapi_distinguishes_the_two_match_shapes_not_restore(self):
        sch=self.c.get('/openapi.json').json()['components']['schemas']
        task_fields={'title','description','success'}|META
        self.assertEqual(set(sch['CustomTask']['required']),task_fields)
        self.assertEqual(set(sch['CustomTaskRequirements']['required']),META)
        branches=sch['CustomMatchRequest']['properties']['board']['oneOf']
        self.assertEqual({row['$ref'].split('/')[-1] for row in branches},{'CustomBoard','CustomRequirementsBoard'})
        self.assertEqual(sch['CustomBoard']['properties']['version']['const'],1)
        self.assertEqual(sch['CustomRequirementsBoard']['properties']['version']['const'],VERSION)
