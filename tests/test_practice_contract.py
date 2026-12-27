"""Independent contract QA of a local Aivadir practice integration; run from checkout."""
from collections import Counter
import json
import re
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path.cwd()))
from main import app
from fastapi.testclient import TestClient


def independently_solve(prompt):
    rows=prompt['rows']; skill=prompt['skill']; scenario=prompt['scenario'];choices=prompt['choices']
    if skill=='diagnosis':
        totals=[int(a)+int(b)-2*int(base) for _,base,a,b in rows]
        return choices.index(rows[totals.index(max(totals))][0])
    if skill=='precision':
        unit=int(re.search(r'wzorcową masę (\d+) g',scenario).group(1))
        margin=int(re.search(r'±(\d+) g',scenario).group(1))
        label,=[label for label,count,gross,pack in rows if abs(int(gross)-int(pack)-int(count)*unit)>margin]
        return choices.index(label)
    if skill=='planning':
        minute=lambda hour: int(hour[:2])*60+int(hour[3:])
        arrival,deadline=map(minute,re.findall(r'\b\d\d:\d\d\b',scenario))
        duration=int(re.search(r'trwa (\d+) min',scenario).group(1))
        label,=[label for label,start,stop in rows if max(minute(start),arrival)+duration<=min(minute(stop),deadline)]
        return choices.index(label)
    if skill=='handover':
        expected_fragments=['ponowne liczenie do 14:30','Wersja 3 jest projektem','kontrola oznaczenia nadal otwarta']
        fragment=expected_fragments[prompt['variant']]
        choice,=[i for i,t in enumerate(choices) if fragment in t]
        return choice
    if skill=='systems':
        queue=int(re.search(r'na początku jest (\d+) paczek',scenario).group(1))
        for _,arrival,capacity in rows: queue=max(0,queue+int(arrival)-int(capacity))
        return choices.index(f'{queue} szt.')
    raise AssertionError(skill)


class PracticeContract(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.addCleanup(self.client.close)
        self.bank=self.ok(self.client.get('/api/practice'))

    def ok(self,response,status=200):
        self.assertEqual(response.status_code,status,response.text)
        self.assertIn('no-store',response.headers.get('cache-control',''))
        self.assertNotIn('set-cookie',response.headers)
        return response.json()

    def test_all_skills_and_variant_contracts(self):
        caps=set(self.ok(self.client.get('/api/assessment'))['capabilities'])
        exercises=self.bank['exercises']
        self.assertEqual(Counter(item['skill'] for item in exercises),dict.fromkeys(caps,1))
        self.assertEqual(len(set(x['id'] for x in exercises)),len(exercises))
        self.assertTrue(self.bank['version'])
        checked=0
        for item in exercises:
            self.assertTrue(item['title'].strip() and item['summary'].strip())
            self.assertGreaterEqual(item['variants'],2)
            item_id=item['id']; distinct=[]
            self.assertTrue({'answer','explanation','correct_choice'}.isdisjoint(item))
            for i in range(item['variants']):
                url=f'/api/practice/{item_id}'
                variant=self.ok(self.client.get(url,params={'variant':i}))
                self.assertEqual(variant['id'],item_id);self.assertEqual(variant['variant'],i)
                self.assertEqual(variant['skill'],item['skill'])
                self.assertEqual(variant['version'],self.bank['version'])
                self.assertEqual(variant['variants'],item['variants'])
                self.assertEqual(variant,self.ok(self.client.get(url,params={'variant':i})))
                self.assertEqual(len(set(variant['choices'])),len(variant['choices']))
                self.assertGreaterEqual(len(variant['choices']),2)
                self.assertTrue(all(len(row)==len(variant['columns']) for row in variant['rows']))
                self.assertTrue({'answer','explanation','correct_choice'}.isdisjoint(variant))
                distinct.append(json.dumps([variant['scenario'],variant['columns'],variant['rows'],variant['question']],ensure_ascii=False))
                body={'variant':i,'choice':0,'version':variant['version']}
                result=self.ok(self.client.post(url+'/check',json=body))
                correct=result['correct_choice']
                self.assertEqual(independently_solve(variant),correct)
                self.assertTrue(type(correct) is int and 0<=correct<len(variant['choices']))
                self.assertIs(result['correct'],correct==0)
                for choice,expected in [(correct,True),((correct+1)%len(variant['choices']),False)]:
                    answer=self.ok(self.client.post(url+'/check',json={**body,'choice':choice}))
                    self.assertIs(answer['correct'],expected)
                    self.assertEqual(answer['correct_choice'],correct)
                    self.assertEqual(answer['version'],variant['version'])
                    self.assertTrue(answer['explanation'].strip())
                checked+=1
            self.assertEqual(len(set(distinct)),item['variants'],item_id)
        print(f'Validated {checked} distinct practice variants with correct/incorrect feedback')

    def test_invalid_simple_choices_do_not_echo_data(self):
        module=self.bank['exercises'][0];path='/api/practice/'+module['id'];version=self.bank['version']
        self.ok(self.client.get('/api/practice/nonexistent'),404)
        self.ok(self.client.get(path,params={'variant':module['variants']}),422)
        bad=[{'variant':0,'choice':True,'version':version},
             {'variant':module['variants'],'choice':0,'version':version},
             {'variant':0,'choice':99,'version':version},
             {'variant':0,'choice':0,'version':'FIKCYJNY-DANY-QA'}]
        for entry in bad:
            r=self.client.post(path+'/check',json=entry);self.ok(r,422)
            self.assertNotIn('FIKCYJNY-DANY-QA',r.text)
            self.assertNotIn('"input":',r.text)

    def test_practice_independent_of_personal_assessment(self):
        c=self.ok(self.client.get('/api/catalog'))
        profile={'skills':dict.fromkeys(c['skills']),'topics':[],'goal':'explore','sector':'all',
                 'style':[None]*len(c['style']),'minutes':45,'onsite':False}
        payload={'profile':profile,'answers':{'behavior':{},'samples':{}}}
        before=self.ok(self.client.post('/api/assessment',json=payload))
        exercise=self.bank['exercises'][0]
        self.ok(self.client.post('/api/practice/'+exercise['id']+'/check',json={'variant':0,'choice':0,'version':self.bank['version']}))
        self.assertEqual(before,self.ok(self.client.post('/api/assessment',json=payload)))
        self.assertEqual(before['attempted'],0)
        journal={'version':1,'profile':profile,'entries':{},'samples':{}}
        self.assertEqual(journal,self.ok(self.client.post('/api/plan/restore',json=journal)))
        self.assertFalse(self.client.cookies)


if __name__=='__main__': unittest.main(verbosity=2)
