"""Independent API contracts for private custom development tasks (synthetic board only)."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from uuid import UUID

sys.path.insert(0,str(Path.cwd()))
from main import app
from fastapi.testclient import TestClient
from assessment_catalog import SAMPLES


def uid(n): return str(UUID(int=n,version=4))


class CustomContract(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app);self.addCleanup(self.client.close)
        definitions=self.json(self.client.get('/api/catalog'))
        self.bank=self.json(self.client.get('/api/assessment'))
        self.profile={'skills':dict.fromkeys(definitions['skills']), 'topics':[], 'goal':'explore','sector':'all',
                      'style':[None]*len(definitions['style']), 'minutes':45,'onsite':False}
        self.groups={skill:[key for key,item in SAMPLES.items() if item.skill==skill] for skill in self.bank['capabilities']}

    def json(self,r,status=200):
        self.assertEqual(r.status_code,status,r.text)
        self.assertIn('no-store',r.headers.get('cache-control',''))
        self.assertNotIn('set-cookie',r.headers)
        return r.json()

    def task(self,n=1,**kwargs):
        return dict(id=uid(n),title=f'Syntetyczny pomysł {n}',description='Zapisz różnicę w fikcyjnym przykładzie.',
                    success='Tabela zawiera trzy wiersze.',skill_id='diagnosis',secondary_skill_ids=[],
                    sector='all',minutes=25,onsite=False,topics=[],status='available',**{})|kwargs

    def request(self,tasks=None,answers=None,profile=None,behavior=None):
        return {'profile':self.profile if profile is None else profile,'answers':{'behavior':behavior or {},'samples':answers or {}},
                'board':{'version':1,'tasks':[] if tasks is None else tasks}}

    def match(self,**kwargs):
        req=self.request(**kwargs)
        result=self.json(self.client.post('/api/custom/match',json=req))
        self.assertEqual(result['version'],'custom.v1')
        self.assertTrue(result['note'].strip())
        self.assertEqual(len(result['matches']),len(req['board']['tasks']))
        self.assertEqual({m['id'] for m in result['matches']},{t['id'] for t in req['board']['tasks']})
        return {m['id']:m for m in result['matches']}

    def assert_evidence(self,task,m,answers):
        self.assertEqual(m['status'],task['status'])
        self.assertTrue(m['reason'].strip())
        self.assertEqual([x['id'] for x in m['skills']],[task['skill_id'],*task['secondary_skill_ids']])
        attempted_all=0;good_all=True
        for row in m['skills']:
            keys=self.groups[row['id']];attempted=[k for k in keys if answers.get(k) is not None]
            correct=sum(answers[k]==SAMPLES[k].answer for k in attempted)
            count=len(keys);attempted_all+=len(attempted);good_all&=(count>=2 and correct==count)
            self.assertEqual((row['correct'],row['attempted'],row['total']),(correct,len(attempted),count))
            self.assertEqual(row['label'],self.bank['capabilities'][row['id']]['label'])
            self.assertEqual(row['support'],'supported' if count>=2 and correct==count else 'partial' if correct else 'review' if attempted else 'missing')
        self.assertEqual(m['category'],'strength' if good_all else 'develop' if attempted_all else 'explore')

    def test_self_description_and_optional_preferences_are_not_evidence(self):
        tasks=[self.task(i+1,skill_id=skill,topics=['data']) for i,skill in enumerate(self.groups)]
        declared={**self.profile,'skills':dict.fromkeys(self.profile['skills'],3),'topics':['data']}
        matches=self.match(tasks=tasks,profile=declared,behavior=dict.fromkeys(self.groups,3),answers=dict.fromkeys(SAMPLES))
        for task in tasks:
            m=matches[task['id']];self.assert_evidence(task,m,{})
            self.assertTrue(m['eligible']);self.assertTrue(m['preferences']);self.assertEqual(m['blockers'],[])
        self.assertEqual(matches,self.match(tasks=tasks,profile=declared,behavior=dict.fromkeys(self.groups,3)))

    def test_actual_evidence_across_every_required_domain(self):
        tasks=[self.task(1),self.task(2,secondary_skill_ids=['precision']),self.task(3,skill_id='precision'),
               self.task(4,skill_id='planning'),self.task(5,skill_id='diagnosis',secondary_skill_ids=['precision','planning'])]
        diagnosis={k:SAMPLES[k].answer for k in self.groups['diagnosis']}
        p=self.groups['precision'][0];q=self.groups['planning'][0]
        for answers in ({},diagnosis,{**diagnosis,p:SAMPLES[p].answer,q:(SAMPLES[q].answer+1)%3},
                        {k:SAMPLES[k].answer for k in SAMPLES}):
            with self.subTest(answers=answers):
                matches=self.match(tasks=tasks,answers=answers)
                for task in tasks:self.assert_evidence(task,matches[task['id']],answers)
        missing=self.match(tasks=tasks,answers=diagnosis)
        self.assertEqual(missing[uid(1)]['category'],'strength')
        self.assertEqual(missing[uid(2)]['category'],'develop')
        self.assertEqual(missing[uid(3)]['category'],'explore')
        # Skill requirement alone changes which work samples can support the task.
        changed=self.match(tasks=[{**tasks[0],'skill_id':'precision'}],answers=diagnosis)
        self.assertEqual(changed[uid(1)]['category'],'explore')

    def test_constraints_and_status_separate_from_evidence(self):
        tasks=[self.task(1,minutes=45),self.task(2,sector='energy'),self.task(3,minutes=46,status='done'),
               self.task(4,onsite=True,status='planned'),self.task(5,sector='energy',minutes=46,onsite=True),
               self.task(6,sector='industry',status='done')]
        profile={**self.profile,'sector':'industry'}
        answers={k:SAMPLES[k].answer for k in self.groups['diagnosis']}
        matches=self.match(tasks=tasks,answers=answers,profile=profile)
        expected=[[],['Inny obszar pracy'],['Za mało dostępnego czasu'],['Wymaga pracy na miejscu'],
                  ['Inny obszar pracy','Za mało dostępnego czasu','Wymaga pracy na miejscu'],[]]
        for task,blockers in zip(tasks,expected,strict=True):
            m=matches[task['id']];self.assert_evidence(task,m,answers)
            self.assertEqual(m['blockers'],blockers);self.assertEqual(m['eligible'],not blockers)
        allowed=self.match(tasks=tasks,answers=answers,profile={**profile,'sector':'all','minutes':46,'onsite':True})
        self.assertTrue(all(m['eligible'] for m in allowed.values()))
        self.assertTrue(all(m['category']=='strength' for m in allowed.values()))

    def test_restore_match_stateless_and_versioned(self):
        board={'version':1,'tasks':[self.task(1),self.task(2,status='planned'),self.task(3,status='done')]}
        r=self.json(self.client.post('/api/custom/restore',json=board));self.assertEqual(r,board)
        req=self.request(tasks=board['tasks']);before=deepcopy(req)
        first=self.json(self.client.post('/api/custom/match',json=req));self.assertEqual(req,before)
        self.assertEqual(self.match(),{})
        self.assertEqual(self.json(self.client.post('/api/custom/match',json=req)),first)
        self.assertEqual(self.json(self.client.post('/api/custom/restore',json=board)),board)
        self.assertEqual(self.json(self.client.get('/api/health')),{'status':'ok'})
        # 40 items are accepted; 41 rejected, no silent truncation.
        maxboard={'version':1,'tasks':[self.task(i+1) for i in range(40)]}
        self.assertEqual(self.json(self.client.post('/api/custom/restore',json=maxboard)),maxboard)
        self.assertEqual(len(self.match(tasks=maxboard['tasks'])),40)
        too_many={**maxboard,'tasks':maxboard['tasks']+[self.task(41)]}
        self.json(self.client.post('/api/custom/restore',json=too_many),422)

    def test_validation_does_not_echo_personal_content(self):
        sentinel='ZX-QA-private-fragment-49291'
        defaults=self.task(title=sentinel)
        bads=[{'version':2,'tasks':[defaults]}, {'version':'1','tasks':[defaults]}, {'version':True,'tasks':[defaults]},
              {'version':1,'tasks':[defaults,defaults]}, {'version':1,'tasks':[defaults],'extra':sentinel},
              {'version':1,'tasks':[dict(defaults, title=sentinel+'x'*81)]},
              {'version':1,'tasks':[dict(defaults, description='x'*301)]},
              {'version':1,'tasks':[dict(defaults, success='x'*201)]},
              {'version':1,'tasks':[dict(defaults, title=sentinel+'\n')]},
              {'version':1,'tasks':[dict(defaults, description='\t'+sentinel)]},
              {'version':1,'tasks':[dict(defaults, skill_id=sentinel)]},
              {'version':1,'tasks':[dict(defaults, secondary_skill_ids=['diagnosis'])]},
              {'version':1,'tasks':[dict(defaults, secondary_skill_ids=['precision','precision'])]},
              {'version':1,'tasks':[dict(defaults, topics=['data','data'])]},
              {'version':1,'tasks':[dict(defaults, topics=[sentinel])]},
              {'version':1,'tasks':[dict(defaults, id=sentinel)]},
              {'version':1,'tasks':[dict(defaults, status='assigned')]},
              {'version':1,'tasks':[dict(defaults, minutes='25')]},
              {'version':1,'tasks':[dict(defaults, minutes=True)]},
              {'version':1,'tasks':[dict(defaults, minutes=0)]},
              {'version':1,'tasks':[dict(defaults, minutes=481)]},
              {'version':1,'tasks':[dict(defaults, onsite=1)]}]
        for board in bads:
            for endpoint,body in (('/api/custom/restore',board),('/api/custom/match',{**self.request(),'board':board})):
                with self.subTest(endpoint=endpoint,board=board):
                    response=self.client.post(endpoint,json=body);data=self.json(response,422)
                    self.assertNotIn(sentinel,response.text)
                    self.assertIsInstance(data['detail'],list)
                    for issue in data['detail']:
                        self.assertEqual(set(issue),{'loc','type','msg'});self.assertEqual(issue['loc'],['body'])
        self.json(self.client.post('/api/custom/restore',json={**self.request(),'board':{'version':1,'tasks':[]}}),422)
        huge='x'*(512*1024)
        response=self.client.post('/api/custom/restore',json={'version':1,'tasks':[dict(defaults,title=huge)]})
        self.json(response,413);self.assertNotIn(huge[:100],response.text)

    def test_ranking_only_orders_tasks_and_changes_with_observed_evidence(self):
        tasks=[self.task(1,skill_id='diagnosis',topics=['data']),self.task(2,skill_id='precision'),
               self.task(3,skill_id='precision',secondary_skill_ids=['planning'],status='done'),
               self.task(4,skill_id='precision',onsite=True,status='planned'),self.task(5,skill_id='planning')]
        p={**self.profile,'topics':['data']}
        neutral=self.match(tasks=tasks,profile=p)
        self.assertEqual(list(neutral),[uid(1),uid(2),uid(3),uid(5),uid(4)])
        full={k:SAMPLES[k].answer for k in self.groups['precision']}
        observed=self.match(tasks=tasks,profile=p,answers=full)
        self.assertEqual(list(observed),[uid(2),uid(3),uid(1),uid(5),uid(4)])
        for task in tasks:
            self.assert_evidence(task,observed[task['id']],full)
            self.assertEqual(observed[task['id']]['status'],task['status'])
        declared=self.match(tasks=tasks,profile=p,answers=full,behavior={'planning':3,'diagnosis':0})
        self.assertEqual(list(declared)[:2],list(observed)[:2])
        self.assertEqual(observed[uid(2)],declared[uid(2)])

    def test_literal_markup_is_data_not_personal_qualification(self):
        literal='<img src=x onerror=alert(1)>'
        task=self.task(title=literal,description=literal,success=literal)
        board={'version':1,'tasks':[task]}
        self.assertEqual(self.json(self.client.post('/api/custom/restore',json=board)),board)
        result=self.match(tasks=[task])[task['id']]
        self.assertEqual(result['category'],'explore');self.assertNotIn('onerror',str(result))
        self.assertNotIn('assigned',result);self.assertFalse(any(k in result for k in ('suitability','percent','rating','rank')))

if __name__=='__main__': unittest.main()
