"""Public-source oracle for the two opt-in dossier families (no internal solver imports)."""
import re
import unittest
from itertools import accumulate, product

from fastapi.testclient import TestClient
from main import app

# A separate fixture for explicit regression of the original kind of API data;
# values are for rows A/B/C in order, even when the learner picks a different row.
EXTRA = {
    'flow': [('c',(8,10,12),'n1'), ('a',(15,12,11),'n2'), ('b',(8,10,8),'n3')],
    'documents': [('a',(2,0,1),'n2'), ('c',(1,0,2),'n3'), ('b',(1,3,0),'n1')],
}


def solve_flow(source):
    limit = int(source['facts'][0]['value'].split()[0])
    rows = [list(accumulate(map(int,row['values']))) for row in source['rows']]
    assert all(min(path)>=0 and path[-1]<=limit for path in rows)
    peaks = tuple(max(path) for path in rows)
    [idx] = [idx for idx,peak in enumerate(peaks) if peak>limit]
    first = next(n for n,v in enumerate(rows[idx]) if v>limit)
    clock = source['columns'][first]
    [note] = [d['id'] for d in source['decisions']
              if re.findall(r'\d{2}:\d{2}',d['text'])==[clock]
              and int(re.search(r'(\d+) ark\.$',d['text']).group(1))==rows[idx][-1]]
    return source['rows'][idx]['id'], peaks, note


def solve_documents(source):
    names={f['label'].split()[-1]:f['value'] for f in source['facts'] if re.fullmatch('Kod [MORST]',f['label'])}
    assert set(names)==set('MORST') and len(set(names.values()))==5
    counts, missing_by_row = [], []
    for row in source['rows']:
        version,slots,bundle=row['values']
        required=set(slots.split(', '))
        delivered={part.split(':')[0] for part in bundle.split(', ') if part.split(':')[1]==version}
        missing=required-delivered
        counts.append(len(missing));missing_by_row.append(missing)
    [idx]=[i for i,n in enumerate(counts) if n==max(counts)]
    required_version=source['rows'][idx]['values'][0]
    wanted={names[c] for c in missing_by_row[idx]}
    candidates=[]
    for d in source['decisions']:
        match=re.fullmatch(r'Braki dla wydania (\d+): ([^.]*)\.',d['text'])
        if match and match[1]==required_version and set(match[2].split(', '))==wanted:candidates.append(d['id'])
    [note]=candidates
    return source['rows'][idx]['id'], tuple(counts), note


SOLVE={'flow':solve_flow,'documents':solve_documents}


class ExtraDossierTest(unittest.TestCase):
    def setUp(self):
        self.http=TestClient(app);self.addCleanup(self.http.close)
    def read(self,response,status=200):
        self.assertEqual(response.status_code,status,response.text)
        self.assertIn('no-store',response.headers['cache-control'])
        self.assertNotIn('set-cookie',response.headers)
        return response.json()

    def test_expanded_catalog_is_an_opt_in(self):
        classic=self.read(self.http.get('/api/casebook'))
        expanded=self.read(self.http.get('/api/casebook?edition=2'))
        self.assertEqual(self.read(self.http.get('/api/casebook?edition=1')),classic)
        self.assertEqual(classic['version'],expanded['version'])
        self.assertEqual(expanded['cases'][:3],classic['cases'])
        self.assertEqual([c['id'] for c in expanded['cases']],['weigh','schedule','edition','flow','documents'])
        self.assertEqual(sum(c['variants'] for c in expanded['cases']),15)
        for out_of_range in ('0','4','other'):
            self.read(self.http.get('/api/casebook',params={'edition':out_of_range}),422)

    def test_independent_public_oracle_and_each_grading_component(self):
        for cid,variants in EXTRA.items():
            docs=set()
            for variant,fixture in enumerate(variants):
                data=self.read(self.http.get(f'/api/casebook/{cid}',params={'variant':variant}))
                self.assertEqual((data['id'],data['version'],data['variant']),(cid,'casebook.v1',variant))
                self.assertTrue({'key','answer','solution','correct','expected','checks'}.isdisjoint(data))
                docs.add(str(data['rows']))
                best, values, note=SOLVE[cid](data)
                self.assertEqual((best,values,note),fixture)
                for idx,nudge,choice in product(range(3),(0,1),('n1','n2','n3')):
                    row='abc'[idx];answer={'version':'casebook.v1','variant':variant,'row_id':row,'value':values[idx]+nudge,'decision_id':choice}
                    got=self.read(self.http.post(f'/api/casebook/{cid}/check',json=answer))
                    expected=(row==best,nudge==0,choice==note)
                    self.assertEqual(tuple(c['correct'] for c in got['checks']),expected)
                    self.assertEqual(got['complete'],all(expected))
                    self.assertEqual(got['checks'][1]['expected'],f'{values[idx]} {data["unit"]}')
                    self.assertIn(data['rows'][idx]['label'],got['checks'][1]['explanation'])
                    self.assertEqual({k:got[k] for k in answer},answer)
            self.assertEqual(len(docs),3)

    def test_boundary_and_duplicate_are_real_source_features(self):
        f=self.read(self.http.get('/api/casebook/flow?variant=2'))
        limit=int(f['facts'][0]['value'].split()[0])
        paths=[list(accumulate(map(int,r['values']))) for r in f['rows']]
        self.assertTrue(any(max(p)==limit for p in paths))
        self.assertTrue(any(sum(x>limit for x in p)>1 and p[-1]<=limit for p in paths))
        d=self.read(self.http.get('/api/casebook/documents'))
        trips=[(int(r['values'][0]),r['values'][1].split(', '),r['values'][2].split(', ')) for r in d['rows']]
        self.assertTrue(any(len(copies)!=len(set(copies)) for _,_,copies in trips))
        self.assertTrue(any(int(tag.split(':')[1])>v for v,_,copies in trips for tag in copies))
        self.assertTrue(any(tag.split(':')[0] not in req for _,req,copies in trips for tag in copies))
        # Zero is a valid result for a fully documented file, even if it is
        # not the file with the largest gap.
        self.assertTrue(any(n==0 for n in solve_documents(d)[1]))

if __name__=='__main__':unittest.main()
