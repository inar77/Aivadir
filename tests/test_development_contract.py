"""Independent tests of recommendations through the public FastAPI endpoint."""
from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path.cwd()))
from main import app
from fastapi.testclient import TestClient
from catalog import BY_ID
from assessment_catalog import SAMPLES, DUTIES


class DevelopmentContract(unittest.TestCase):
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

    def report(self,answers=None,profile=None,behavior=None):
        return self.json(self.client.post('/api/development',json={
            'profile':self.profile if profile is None else profile,
            'answers':{'behavior':behavior or {},'samples':answers or {}},
        }))

    def evaluate_expected(self,answers,profile,report):
        self.assertEqual(report['method_version'],'development.v1')
        self.assertEqual(report['bank_version'],self.bank['bank_version'])
        total=len(SAMPLES); attempt=sum(v is not None for v in answers.values())
        self.assertEqual((report['attempted'],report['total_samples']),(attempt,total))
        self.assertAlmostEqual(report['coverage'],attempt/total)
        suggestions=report['suggestions']; ids=[s['id'] for s in suggestions]
        self.assertEqual(len(set(ids)),len(ids))
        self.assertTrue(report['note'].strip())
        for item in suggestions:
            task=BY_ID[item['id']];skill=DUTIES[item['id']][2][0]
            self.assertIn(item['id'],BY_ID);self.assertEqual(item['skill_id'],skill)
            self.assertEqual(item['skill_label'],self.bank['capabilities'][skill]['label'])
            self.assertLessEqual(task.minutes,profile['minutes']);self.assertTrue(profile['onsite'] or not task.onsite)
            self.assertIn(profile['sector'],('all',task.area));self.assertEqual(item['minutes'],task.minutes)
            attempts=[k for k in self.groups[skill] if answers.get(k) is not None]
            good=sum(answers[k]==SAMPLES[k].answer for k in attempts);count=len(self.groups[skill])
            self.assertEqual((item['correct'],item['attempted'],item['total']),(good,len(attempts),count))
            expected_category='strength' if good==count and count>=2 else ('develop' if attempts else 'explore')
            self.assertEqual(item['category'],expected_category)
            for key in ('title','direction','reason','evidence_note','action','success','category_label'):
                self.assertIsInstance(item[key],str);self.assertTrue(item[key].strip(),key)
        order={'strength':0,'develop':1,'explore':2}
        self.assertEqual([order[x['category']] for x in suggestions],sorted(order[x['category']] for x in suggestions))
        path=report['path']
        if suggestions:
            self.assertIn(report['focus_id'],ids)
            self.assertEqual([x['number'] for x in path],[1,2,3])
            self.assertEqual(len({step['action'] for step in path}),3)
            for step in path:
                self.assertEqual(step['task_id'],report['focus_id'])
                for key in ('title','action','success'): self.assertTrue(step[key].strip(),key)
        else:
            self.assertIsNone(report['focus_id']);self.assertEqual(path,[])

    def test_self_description_and_missing_samples_do_not_claim_strength(self):
        p={**self.profile,'skills':dict.fromkeys(self.profile['skills'],3)}
        skipped=dict.fromkeys(SAMPLES)
        self.assertEqual(self.report(skipped,p),self.report({},p))
        result=self.report(skipped,p,dict.fromkeys(self.bank['capabilities'],3))
        self.evaluate_expected(skipped,p,result)
        self.assertTrue(result['suggestions'])
        self.assertTrue(all(x['category']=='explore' for x in result['suggestions']))

    def test_declared_skills_only_nudge_exploration_never_support(self):
        profiles=[{**self.profile,'skills':{key:(3 if key==selected else None) for key in self.profile['skills']}}
                  for selected in self.profile['skills']]
        neutral=self.report(); explored=[self.report(profile=p) for p in profiles]
        self.assertTrue(all(x['attempted']==0 for x in explored))
        self.assertTrue(all(s['category']=='explore' for x in explored for s in x['suggestions']))
        self.assertGreater(len({x['focus_id'] for x in [neutral,*explored]}),1)
        full={k:SAMPLES[k].answer for k in SAMPLES}
        baseline=self.report(full)
        for p in profiles:
            report=self.report(full,p)
            self.evaluate_expected(full,p,report)
            self.assertEqual([s['id'] for s in baseline['suggestions'] if s['category']=='strength'],
                             [s['id'] for s in report['suggestions'] if s['category']=='strength'])
            self.assertEqual(report['focus_id'],baseline['focus_id'])

    def test_full_partial_incorrect_and_unanswered_evidence_are_distinct(self):
        diagnosis=self.groups['diagnosis'];precision=self.groups['precision'];planning=self.groups['planning']
        ans={**{k:SAMPLES[k].answer for k in diagnosis}, precision[0]:SAMPLES[precision[0]].answer,
             precision[1]:None,planning[0]:(SAMPLES[planning[0]].answer+1)%3}
        p={**self.profile,'onsite':True,'minutes':480}
        r=self.report(ans,p);self.evaluate_expected(ans,p,r)
        by_skill={x['skill_id']:x for x in r['suggestions']}
        self.assertTrue({'diagnosis','precision','planning'}.issubset(by_skill))
        self.assertEqual(by_skill['diagnosis']['category'],'strength')
        self.assertEqual(by_skill['precision']['category'],'develop')
        self.assertEqual(by_skill['planning']['category'],'develop')
        self.assertEqual((by_skill['planning']['correct'],by_skill['planning']['attempted']),(0,1))

    def test_changed_evidence_changes_direction_with_identical_profile(self):
        p={**self.profile,'sector':'industry','minutes':60,'onsite':False}
        reports=[]
        for skill in ('diagnosis','precision'):
            ans={k:SAMPLES[k].answer for k in self.groups[skill]}
            r=self.report(ans,p);self.evaluate_expected(ans,p,r)
            self.assertEqual(r['suggestions'][0]['skill_id'],skill)
            self.assertEqual(r['suggestions'][0]['category'],'strength')
            reports.append(r)
        self.assertNotEqual(reports[0]['focus_id'],reports[1]['focus_id'])

    def test_filtering_and_empty_state(self):
        answered={k:SAMPLES[k].answer for k in SAMPLES}
        for p in ({**self.profile,'sector':'support','minutes':15,'onsite':False},
                  {**self.profile,'sector':'industry','minutes':60,'onsite':True},
                  {**self.profile,'minutes':1}):
            result=self.report(answered,p);self.evaluate_expected(answered,p,result)
        empty=self.report(answered,{**self.profile,'minutes':1})
        self.assertEqual(empty['suggestions'],[])
        self.assertEqual(empty['attempted'],len(SAMPLES))

    def test_alternative_focus_is_an_explicit_valid_choice_not_an_assignment(self):
        answers={k:SAMPLES[k].answer for k in self.groups['diagnosis']}
        p={**self.profile,'sector':'industry','minutes':60,'onsite':False}
        body={'profile':p,'answers':{'behavior':{},'samples':answers}}
        default=self.report(answers,p);self.assertGreaterEqual(len(default['suggestions']),2)
        alternative=next(x['id'] for x in default['suggestions'] if x['id']!=default['focus_id'])
        chosen=self.json(self.client.post('/api/development',params={'focus_id':alternative},json=body))
        self.evaluate_expected(answers,p,chosen)
        self.assertEqual(chosen['focus_id'],alternative);self.assertEqual(chosen['suggestions'],default['suggestions'])
        self.assertNotEqual(chosen['path'],default['path'])
        self.assertEqual(self.report(answers,p),default)
        marker='FIKCYJNY-NIEISTNIEJACY-ID'
        for invalid in ('bench',marker,''):
            r=self.client.post('/api/development',params={'focus_id':invalid},json=body)
            self.json(r,422);self.assertNotIn(marker,r.text)

    def test_public_contract_stateless_and_private_errors(self):
        key=next(iter(SAMPLES));ans={key:SAMPLES[key].answer}
        payload={'profile':self.profile,'answers':{'samples':ans,'behavior':{}}}
        original=self.json(self.client.post('/api/assessment',json=payload))
        development=self.report(ans)
        with TestClient(app) as new_client:
            self.assertEqual(development,self.json(new_client.post('/api/development',json=payload)))
            self.assertFalse(new_client.cookies)
        self.assertEqual(original,self.json(self.client.post('/api/assessment',json=payload)))
        marker='FIKCYJNE-DANE-QA'
        response=self.client.post('/api/development',json={**payload,'profile':{**self.profile,'minutes':marker}})
        self.json(response,422);self.assertNotIn(marker,response.text);self.assertNotIn('"input":',response.text)


if __name__=='__main__':unittest.main(verbosity=2)
