"""Independent checks of the public v2 short worksheet. No answer-key imports."""
import re
import unittest
from fastapi.testclient import TestClient
from main import app


def only(items):
    value,=items
    return value


def integer(s):return int(re.match(r'\d+',s)[0])


def minute(s):
    h,m=map(int,s.split(':'));return h*60+m


def source_solution(s):
    family=s['id'];rows=s['rows'];o=s['choices'];scenario=s['scenario'];i=s['variant']
    if family=='diagnosis-delay':
        totals=[sum(int(x)-int(r[1]) for x in r[2:]) for r in rows]
        key=only(j for j,v in enumerate(totals) if v==max(totals));return o.index(rows[key][0]),totals
    if family=='precision-pieces':
        mass=int(re.search(r'wzorcową masę (\d+) g',scenario)[1]);tol=int(re.search(r'±(\d+) g',scenario)[1]);delta=[int(gross)-int(tare)-mass*int(q) for _,q,gross,tare in rows];key=only(j for j,v in enumerate(delta) if not -tol<=v<=tol);return o.index(rows[key][0]),delta
    if family=='planning-slots':
        ready,due=map(minute,re.findall(r'\d\d:\d\d',scenario));duration=int(re.search(r'trwa (\d+) min',scenario)[1])
        # Enumerate minute-by-minute start times, not the evaluator's formula.
        valid=[list(t for t in range(ready,due+1) if minute(lo)<=t and t+duration<=min(minute(hi),due)) for _,lo,hi in rows];key=only(j for j,w in enumerate(valid) if w);return o.index(rows[key][0]),[len(w) for w in valid]
    if family=='systems-flow':
        opening=int(re.search(r'na początku jest (\d+) paczek',scenario)[1]);q=[None]*opening;trail=[len(q)]
        for _,n,cap in rows:q.extend([None]*int(n));del q[:int(cap)];trail.append(len(q))
        return only(j for j,v in enumerate(o) if integer(v)==len(q)),trail
    if family=='handover-check':
        assert len(o)==3
        lengths=list(map(len,o));assert max(lengths)/min(lengths)<1.17,lengths
        # Assess statements by checking all required elements against actual
        # public source facts; never use order, character count or evaluator.
        if i==0:
            assert rows[0][1].startswith('40') and rows[1][1].startswith('38') and rows[2][2]=='Oczekuje'
            good=[j for j,t in enumerate(o) if all(x in t for x in ('Dokument: 40','liczenie: 38','Przyjęcia','14:30','ponownie policzyć','wpisać wynik w karcie'))]
        elif i==1:
            assert rows[0][2]=='Zatwierdzona' and rows[1][2]=='Projekt' and '10:00' in rows[2][1]
            good=[j for j,t in enumerate(o) if all(x in t for x in ('Wersja 2 obowiązuje','wersja 3 jest projektem','Zespół dokumentacji','10:00','zweryfikować 3'))]
        else:
            assert rows[0][2]=='Potwierdzona' and rows[1][2]=='Brak potwierdzenia' and '11:15' in rows[2][1]
            good=[j for j,t in enumerate(o) if all(x in t for x in ('Rejestracja potwierdzona','kontrola otwarta','Stanowisko kontroli','11:15','sprawdzić oznaczenie'))]
        a=only(good);assert lengths[a]<=max(v for j,v in enumerate(lengths) if j!=a),lengths
        return a,lengths
    raise ValueError(family)


EXPECTED_V2={'diagnosis-delay':[1,0,1], 'precision-pieces':[0,2,0],
             'planning-slots':[2,1,1], 'handover-check':[1,2,1], 'systems-flow':[1,1,2]}

class PracticeEdition2Test(unittest.TestCase):
    def setUp(self):self.c=TestClient(app);self.addCleanup(self.c.close)
    def get(self,path):
        r=self.c.get(path);self.assertEqual(r.status_code,200);self.assertIn('no-store',r.headers['cache-control']);return r.json()
    def test_explicit_revision_only(self):
        old=self.get('/api/practice');new=self.get('/api/practice?edition=2');self.assertEqual(self.get('/api/practice?edition=1'),old);self.assertEqual(old['version'],'practice-v1');self.assertEqual(new,dict(old,version='practice-v2'))
        self.assertEqual(len(old['exercises']),5)
        for k in EXPECTED_V2:
            for i in range(3):
                path=f'/api/practice/{k}?variant={i}';old=self.get(path);new=self.get(path+'&edition=2')
                self.assertEqual(self.get(path+'&edition=1'),old);self.assertEqual(new['version'],'practice-v2')
                self.assertTrue({'key','answer','correct','correct_choice','explanation'}.isdisjoint(new))
                if k in ('diagnosis-delay','precision-pieces','planning-slots'):
                    if i<2:self.assertEqual(new,dict(old,version='practice-v2'))
                    else:self.assertNotEqual(new['rows'],old['rows'])
                else:self.assertEqual(new['rows'],old['rows']);self.assertNotEqual(new['choices'],old['choices'])
    def test_all_new_responses_and_practice_only(self):
        old_bank=self.c.get('/api/assessment').content
        profile={'skills':dict.fromkeys(self.get('/api/catalog')['skills']),'topics':[],'goal':'explore','sector':'all','style':[None]*3,'minutes':60,'onsite':False}
        requests=[('/api/assessment',{'profile':profile,'answers':{'behavior':{},'samples':{'cycle':0}}}),('/api/plan/restore',{'version':1,'profile':profile,'entries':{},'samples':{}})]
        responses=[self.c.post(p,json=b) for p,b in requests];self.assertTrue(all(r.status_code==200 for r in responses),[r.text for r in responses]);before=[r.content for r in responses]
        for k,variants in EXPECTED_V2.items():
            results=[]
            for i,a in enumerate(variants):
                s=self.get(f'/api/practice/{k}?variant={i}&edition=2');key,detail=source_solution(s);self.assertEqual(key,a);results.append(a)
                if k=='diagnosis-delay' and i==2:self.assertEqual(detail,[2,8,6])
                if k=='precision-pieces' and i==2:self.assertEqual(detail,[-7,2,5])
                if k=='planning-slots' and i==2:self.assertEqual(detail,[0,1,0])
                if k=='systems-flow':
                    self.assertIn(str(detail[-2])+' szt.',s['choices'])
                    unrestricted=int(re.search(r'na początku jest (\d+) paczek',s['scenario'])[1])+sum(int(a)-int(b) for _,a,b in s['rows'])
                    self.assertIn(str(unrestricted)+' szt.',s['choices'])
                for n in range(3):
                    body=dict(version='practice-v2',variant=i,choice=n);route=f'/api/practice/{k}/check';r=self.c.post(route+'?edition=2',json=body)
                    self.assertEqual(r.status_code,200);f=r.json();self.assertEqual((f['version'],f['correct'],f['correct_choice']),('practice-v2',n==a,a));self.assertIn('no-store',r.headers['cache-control']);self.assertNotIn('set-cookie',r.headers)
                    for p,b in ((route,body),(route+'?edition=1',body),(route+'?edition=2',dict(body,version='practice-v1'))):
                        mismatch=self.c.post(p,json=b);self.assertEqual(mismatch.status_code,409);self.assertEqual(set(mismatch.json()),{'detail'});self.assertNotIn('correct',mismatch.json());self.assertNotIn('set-cookie',mismatch.headers)
            self.assertLess(len(set(results)),3)
        self.assertEqual(before,[self.c.post(p,json=b).content for p,b in requests]);self.assertEqual(old_bank,self.c.get('/api/assessment').content)
    def test_bounds_and_documentation(self):
        for path in ('/api/practice?edition=3','/api/practice/diagnosis-delay?edition=0','/api/practice/diagnosis-delay?variant=3&edition=2'):
            self.assertEqual(self.c.get(path).status_code,422)
        self.assertEqual(self.c.post('/api/practice/diagnosis-delay/check?edition=3',json={'version':'practice-v2','variant':0,'choice':1}).status_code,422)
        spec=self.get('/openapi.json');routes=spec['paths']
        for p,m in (('/api/practice','get'),('/api/practice/{id}','get'),('/api/practice/{id}/check','post')):
            params=routes[p][m]['parameters'];param=only(x for x in params if x['name']=='edition');self.assertEqual((param['schema']['default'],param['schema']['minimum'],param['schema']['maximum']),(1,1,2));self.assertIn('422',routes[p][m]['responses']);self.assertIn('practice-v2',param['description'])
        self.assertIn('409',routes['/api/practice/{id}/check']['post']['responses'])
