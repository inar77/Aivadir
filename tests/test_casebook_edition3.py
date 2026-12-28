"""Public edition revision. Independent reasoning using only the HTTP worksheet."""
from collections import Counter
from itertools import product, accumulate
import re
import unittest
from fastapi.testclient import TestClient
from main import app
from test_casebook import ANSWERS  # unchanged original fixtures


def solve_new(s):
    if s['id']=='flow':
        data=[list(accumulate(map(int,r['values']))) for r in s['rows']]
        vals=[max(x) for x in data];cap=int(s['facts'][0]['value'].split()[0]);a,=[j for j,v in enumerate(vals) if v>cap]
        t=next(i for i,v in enumerate(data[a]) if v>cap)
        opts=[m[1] for n in s['decisions'] if (m:=re.fullmatch(r'Pierwsze przekroczenie odnotowano o (\d\d:\d\d)\.',n['text']))]
        # All choices have exactly one piece of evidence: chronological time.
        # No ending value is available for a mode or a single-field shortcut.
        assert len(opts)==3 and set(opts)==set(s['columns'][1:])
        assert len({len(n['text']) for n in s['decisions']})==1
        chosen,=[j for j,x in enumerate(opts) if x==s['columns'][t]]
        return 'abc'[a],tuple(vals),s['decisions'][chosen]['id']
    if s['id']=='documents':
        names={r['label'][-1]:r['value'] for r in s['facts'] if r['label'].startswith('Kod ')}
        missing=[]
        for r in s['rows']:
            issue,codes,slips=r['values'];required={(c,issue) for c in codes.split(', ')};actual={tuple(p.split(':')) for p in slips.split(', ')};missing.append({names[c] for c,_ in required-actual})
        vals=list(map(len,missing));a,=[i for i,v in enumerate(vals) if v==max(vals)];options=[]
        for n in s['decisions']:
            m=re.fullmatch(r'W zatwierdzonym wydaniu brakuje: ([^0-9]+)\.',n['text']);assert m;options.append(set(m[1].split(', ')))
        assert len({frozenset(x) for x in options})==3
        chosen,=[j for j,q in enumerate(options) if q==missing[a]]
        # A previous numerical answer alone cannot uniquely determine the
        # note; nor can the list of notes reveal the numerical answer.
        assert sum(len(x)==vals[a] for x in options)==2
        assert len(set(map(len,options)))>1
        mode={k for k,n in Counter(m for x in options for m in x).items() if n>=2}
        assert mode!=missing[a]
        assert len(s['decisions'][chosen]['text'])<=max(len(q['text']) for j,q in enumerate(s['decisions']) if j!=chosen)
        return 'abc'[a],tuple(vals),s['decisions'][chosen]['id']
    raise ValueError(s['id'])


NEW_EXPECTED={'flow':[('c',(8,10,12),'n2'),('a',(15,12,11),'n2'),('a',(9,8,8),'n3')],
              'documents':[('a',(2,0,1),'n3'),('c',(1,0,2),'n1'),('a',(3,1,0),'n1')]}

class Edition3(unittest.TestCase):
    def setUp(self):self.c=TestClient(app);self.addCleanup(self.c.close)
    def get(self,path):
        r=self.c.get(path);self.assertEqual(r.status_code,200);self.assertIn('no-store',r.headers['cache-control']);return r.json()
    def test_explicit_revision_only(self):
        default=self.get('/api/casebook');v1=self.get('/api/casebook?edition=2');v2=self.get('/api/casebook?edition=3')
        self.assertEqual(self.get('/api/casebook?edition=1'),default);self.assertEqual(v1['version'],'casebook.v1');self.assertEqual(v2,dict(v1,version='casebook.v2'))
        for cid in ('weigh','schedule','edition','flow','documents'):
            for i in range(3):
                p=f'/api/casebook/{cid}?variant={i}';old=self.get(p);new=self.get(p+'&edition=3')
                self.assertEqual(self.get(p+'&edition=1'),old);self.assertEqual(self.get(p+'&edition=2'),old);self.assertEqual(new['version'],'casebook.v2')
                self.assertTrue({'key','answer','solution','correct','expected','checks'}.isdisjoint(new))
                if cid in ANSWERS:self.assertEqual(new,dict(old,version='casebook.v2'))
                elif i!=2:self.assertEqual(new['rows'],old['rows'])
                else:self.assertNotEqual(new['rows'],old['rows'])
    def test_all_new_feedback(self):
        for cid,vs in {**ANSWERS,**NEW_EXPECTED}.items():
            for i,(wanted,nums,note) in enumerate(vs):
                s=self.get(f'/api/casebook/{cid}?variant={i}&edition=3')
                if cid in NEW_EXPECTED:self.assertEqual(solve_new(s),(wanted,nums,note))
                for j,offset,decision in product(range(3),(0,1),('n1','n2','n3')):
                    body=dict(version='casebook.v2',variant=i,row_id='abc'[j],value=nums[j]+offset,decision_id=decision)
                    r=self.c.post(f'/api/casebook/{cid}/check?edition=3',json=body);self.assertEqual(r.status_code,200);res=r.json()
                    truth=['abc'[j]==wanted,offset==0,decision==note];self.assertEqual([x['correct'] for x in res['checks']],truth);self.assertEqual(res['complete'],all(truth));self.assertEqual(res['version'],'casebook.v2')
                    for ed in ('1','2'):
                        incompatible=self.c.post(f'/api/casebook/{cid}/check?edition={ed}',json=body);self.assertEqual(incompatible.status_code,409);self.assertNotIn('checks',incompatible.json())
    def test_mismatch_and_boundaries(self):
        old=dict(version='casebook.v1',variant=0,row_id='c',value=12,decision_id='n1')
        new=dict(old,version='casebook.v2',decision_id='n2')
        p='/api/casebook/flow/check'
        self.assertTrue(self.c.post(p,json=old).json()['complete']);self.assertTrue(self.c.post(p+'?edition=3',json=new).json()['complete'])
        for url,body in ((p+'?edition=3',old),(p,new),(p+'?edition=1',new),(p+'?edition=2',new)):
            r=self.c.post(url,json=body);self.assertEqual(r.status_code,409);self.assertNotIn('checks',r.json());self.assertNotIn('set-cookie',r.headers);self.assertIn('no-store',r.headers['cache-control'])
        for route in ('/api/casebook?edition=4','/api/casebook/flow?edition=4','/api/casebook/flow?variant=3&edition=3'):
            self.assertEqual(self.c.get(route).status_code,422)
        self.assertEqual(self.c.post(p+'?edition=4',json=new).status_code,422)
        for family in NEW_EXPECTED.values():
            self.assertLess(len(set(k for k,_,_ in family)),3);self.assertLess(len(set(n for _,_,n in family)),3)
