"""Independent post-answer illustration checks, no server answer-key imports."""
from itertools import product
import re
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from practice_review import _BUILD


def time(s):
    h,m=map(int,s.split(':'));return h*60+m


def observed(s):
    rows=s['rows'];k=s['id'];out=[]
    if k=='diagnosis-delay':
        for label,base,a,b in rows:
            first,second=int(a)-int(base),int(b)-int(base)
            out.append({'label':label,'first_change':first,'second_change':second,'total':first+second})
        return {'kind':'diagnosis','rows':out}
    if k=='precision-pieces':
        mass=int(re.search(r'wzorcową masę (\d+) g',s['scenario'])[1]);tol=int(re.search(r'±(\d+) g',s['scenario'])[1])
        for label,n,brutto,tara in rows:
            target=int(n)*mass;net=int(brutto)-int(tara);d=net-target
            out.append({'label':label,'target':target,'net':net,'difference':d,'within':abs(d)<=tol})
        return {'kind':'precision','per_piece':mass,'tolerance':tol,'rows':out}
    if k=='planning-slots':
        ready,due=map(time,re.findall(r'\d\d:\d\d',s['scenario']));duration=int(re.search(r'trwa (\d+) min',s['scenario'])[1])
        for label,lo,hi in rows:
            a,b=time(lo),time(hi);start=max(a,ready);limit=min(b,due);finish=start+duration
            # Independent feasible-start enumeration verifies the meaning of
            # zero margin and prevents an accidental strict inequality.
            feasible=any(t>=ready and t+duration<=min(b,due) for t in range(a,b+1))
            out.append({'label':label,'window_start':a,'window_end':b,'start':start,'finish':finish,'limit':limit,'margin':limit-finish,'fits':feasible})
        return {'kind':'planning','ready':ready,'deadline':due,'duration':duration,'rows':out}
    if k=='systems-flow':
        initial=int(re.search(r'na początku jest (\d+) paczek',s['scenario'])[1]);queue=[None]*initial
        for label,incoming,capacity in rows:
            opening=len(queue);n,cap=int(incoming),int(capacity);queue.extend([None]*n);available=len(queue);del queue[:cap];closing=len(queue);received=available-closing
            out.append({'label':label,'opening':opening,'incoming':n,'capacity':cap,'available':available,'received':received,'closing':closing,'unused':cap-received})
        return {'kind':'systems','initial':initial,'rows':out}
    assert k=='handover-check';return None


class PracticeVisualReviewTest(TestCase):
    def setUp(self):self.c=TestClient(app);self.addCleanup(self.c.close)
    def test_all_reviews_derived_from_actual_public_sources(self):
        count=0
        for ed in (1,2):
            bank=self.c.get(f'/api/practice?edition={ed}').json();self.assertEqual(bank['version'],f'practice-v{ed}')
            for family in bank['exercises']:
                k=family['id']
                for i in range(family['variants']):
                    p=f'/api/practice/{k}?variant={i}&edition={ed}';s=self.c.get(p).json()
                    self.assertEqual(self.c.get(p+'&review=1').json(),s)
                    self.assertTrue({'review','correct_choice','explanation'}.isdisjoint(s))
                    data=observed(s)
                    for j in range(3):
                        route=f'/api/practice/{k}/check?edition={ed}';body=dict(version=bank['version'],variant=i,choice=j)
                        legacy=self.c.post(route,json=body);zero=self.c.post(route+'&review=0',json=body);enriched=self.c.post(route+'&review=1',json=body)
                        self.assertEqual(legacy.status_code,200);self.assertEqual(zero.content,legacy.content)
                        self.assertEqual(enriched.status_code,200);self.assertIn('no-store',enriched.headers['cache-control']);self.assertNotIn('set-cookie',enriched.headers)
                        res=enriched.json();review=res.pop('review');self.assertEqual(res,legacy.json())
                        if data is None:self.assertIsNone(review)
                        else:self.assertEqual(review,dict(revision='practice-review.v1',practice_version=bank['version'],id=k,variant=i,choice=j,correct_choice=res['correct_choice'],data=data))
                        count+=1
        self.assertEqual(count,90)
    def test_invalid_queries_and_stale_version_are_fixed_errors(self):
        p='/api/practice/diagnosis-delay/check';body=dict(version='practice-v2',variant=0,choice=0)
        for query in ('?edition=2&review=marker-secret','?edition=2&review=2','?edition=2&review=01','?edition=2&review=true','?edition=2&review=1&review=0','?edition=2&review=1&edition=1','?edition=3&review=1'):
            r=self.c.post(p+query,json=body);self.assertEqual(r.status_code,422,(query,r.text));self.assertNotIn('marker-secret',r.text);self.assertEqual(r.json()['detail'][0]['loc'],['query']);self.assertNotIn('review',r.json())
        for route,b in ((p+'?edition=2&review=1',dict(body,version='practice-v1')),(p+'?edition=1&review=1',body),(p+'?review=1',body)):
            r=self.c.post(route,json=b);self.assertEqual(r.status_code,409);self.assertEqual(set(r.json()),{'detail'})
        r=self.c.post('/api/practice/unknown/check?edition=2&review=1',json=body);self.assertEqual(r.status_code,404)
        self.assertNotIn('review',r.json())
    def test_bad_explanation_falls_back_to_canonical_text(self):
        p='/api/practice/diagnosis-delay/check?edition=2';body=dict(version='practice-v2',variant=0,choice=0);expected=self.c.post(p,json=body).json()
        original=_BUILD['diagnosis-delay']
        def wrong(prompt):
            result,key=original(prompt);return result,(key+1)%3
        with patch.dict(_BUILD,{'diagnosis-delay':wrong}):
            actual=self.c.post(p+'&review=1',json=body);self.assertEqual(actual.status_code,200);self.assertEqual(actual.json(),dict(expected,review=None))
        def unsupported(prompt):raise ValueError('unsupported new source')
        with patch.dict(_BUILD,{'diagnosis-delay':unsupported}):
            self.assertEqual(self.c.post(p+'&review=1',json=body).json(),dict(expected,review=None))
    def test_documented_opt_in_and_no_personal_side_effect(self):
        spec=self.c.get('/openapi.json').json();route=spec['paths']['/api/practice/{id}/check']['post'];param,=[x for x in route['parameters'] if x['name']=='review'];self.assertIn('omówienie',param['description']);self.assertIn('422',route['responses']);self.assertIn('409',route['responses'])
        self.assertIn('review',spec['components']['schemas']['PracticeIllustratedFeedback']['properties']);self.assertNotIn('review',spec['components']['schemas']['PracticePrompt']['properties'])
        bank=self.c.get('/api/assessment').content
        profile={'skills':dict.fromkeys(self.c.get('/api/catalog').json()['skills']),'topics':[],'goal':'explore','sector':'all','style':[None]*3,'minutes':60,'onsite':False}
        requests=[('/api/assessment',{'profile':profile,'answers':{'behavior':{},'samples':{'cycle':0}}}),('/api/plan/restore',{'version':1,'profile':profile,'entries':{},'samples':{}})]
        originals=[self.c.post(p,json=b) for p,b in requests];self.assertTrue(all(r.status_code==200 for r in originals))
        for ed,k,i in product((1,2),('diagnosis-delay','precision-pieces','planning-slots','systems-flow'),range(3)):
            self.assertEqual(self.c.post(f'/api/practice/{k}/check?edition={ed}&review=1',json=dict(version=f'practice-v{ed}',variant=i,choice=0)).status_code,200)
        self.assertEqual([self.c.post(p,json=b).content for p,b in requests],[r.content for r in originals]);self.assertEqual(bank,self.c.get('/api/assessment').content)
