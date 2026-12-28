"""Deterministic cross-domain limits and invariants: synthetic data only."""
from copy import deepcopy
from datetime import date, timedelta
from itertools import combinations
import json
from random import Random
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from api_privacy import MAX_BODY_BYTES
from assessment import BANK_VERSION, METHOD_VERSION
from assessment_catalog import CAPABILITIES
from catalog import BY_ID, SKILLS
from journal_v3 import parse_local_journal, project_restore, RestoreV3Request
from learning_progress import LearningProgressRequest, learning_progress
from main import app
from study_week import StudyWeekRequest, study_week
from casebook import CaseAnswer
from test_casebook import ANSWERS
from test_casebook_extra import EXTRA

SEED = 941071
BASE = date(2026, 12, 28)
ORDER = tuple(BY_ID)
PROGRESS = '/api/learning-progress'
WEEK = '/api/study-week'
JOURNAL = '/api/plan/restore-v3'
CASE = '/api/casebook/weigh/check'


def iso(offset=0): return (BASE + timedelta(days=offset)).isoformat()


def profile():
    return dict(skills=dict.fromkeys(SKILLS),topics=[],goal='explore',sector='all',style=[None]*3,minutes=30,onsite=False)


def maximal_file():
    # Legal maximum history and four fully occupied detached drafts; Unicode
    # astral labels make the escaped JSON substantially larger than UTF-8.
    attempts=[]
    for i in range(40):
        attempts.append(dict(attempt_id=f'00000000-0000-4000-8000-{i+1:012x}',
          saved_at='2024-02-29T10:15:30.125Z',bank_version='b'*40,method_version='m'*40,
          skills=[dict(id=f'arch-{j:02d}-'+'k'*32,label='🚀'*80,attempted=1000,correct=999,total=1000) for j in range(8)]))
    def answers(i):
        return {'behavior':{f'b{i}-{j:03d}-'+'x'*32:j%4 for j in range(128)},
                'samples':{f's{i}-{j:03d}-'+'y'*32:j%3 for j in range(128)}}
    detached=[dict(encoding='choice-index.v1',bank_version='retired-bank',method_version='retired-method',
                   answers=answers(i),saved_snapshot_id=None) for i in range(4)]
    # All fields use valid shapes; current draft is deliberately absent.
    return dict(version=3,profile=profile(),entries={k:dict(done=False,duty=False,due='9999-12-31') for k in ORDER},
                samples={k:False for k in ORDER},history=dict(version=1,active_attempt_id=None,attempts=attempts),
                assessment_draft=None,detached_drafts=detached)


def oracle_assign(payload):
    """Independent exact search: enumerate subsets by preference, DFS dates.

    This is not the production subset DP. With cardinality descending, sorted
    combinations prefer earlier-deadline/catalog tasks. For that fixed subset,
    DFS trying dates chronologically returns lexicographically earliest days.
    """
    jobs=sorted([x for x in payload['entries'] if not x['done']], key=lambda x:
        (x['due'] is None,x['due'] or '',ORDER.index(x['id'])))
    days=sorted(payload['days'],key=lambda x:x['date'])
    options=[]
    for job in jobs:
        task=BY_ID[job['id']]
        options.append([j for j,d in enumerate(days) if (job['due'] is None or d['date']<=job['due'])
                      and (not task.onsite or d.get('onsite',False)) and d['minutes']>=task.minutes])
    for count in range(len(jobs), -1, -1):
        for subset in combinations(range(len(jobs)),count):
            if any(not options[i] for i in subset): continue
            free=[d['minutes'] for d in days]; allocation={}
            def search(level):
                if level==len(subset):return True
                idx=subset[level];job=jobs[idx];duration=BY_ID[job['id']].minutes
                # Independent capacity and eligibility checks before recursing.
                for j in options[idx]:
                    if free[j]<duration:continue
                    free[j]-=duration;allocation[job['id']]=days[j]['date']
                    if search(level+1):return True
                    free[j]+=duration;del allocation[job['id']]
                return False
            if search(0):return allocation
    raise AssertionError('Empty subset must be feasible')


def week_cases(seed=SEED,count=96):
    rng=Random(seed)
    for n in range(count):
        entries=[dict(id=k,done=(rng.random()<.16 if n%4 else False),due=rng.choice([None,iso(-1),iso(0),iso(2),iso(4),iso(6)]),
                      duty=bool(rng.randrange(2))) for k in ORDER]
        days=[dict(date=iso(i),minutes=rng.choice([0,5,14,15,29,30,44,45,60,120,480]),onsite=bool(rng.randrange(2))) for i in range(7)]
        # Every fifth instance has intentionally no deadlines, no onsite
        # restrictions, all 8 tasks and enough capacity to force full DP state.
        if n%5==0:
            entries=[dict(x,due=None,done=False) for x in entries]
            days=[dict(x,onsite=True,minutes=480) for x in days]
        rng.shuffle(entries);rng.shuffle(days)
        yield dict(entries=entries,days=days)


def core_payloads():
    return {
        WEEK: {'entries':[{'id':'line','done':False,'due':None}],'days':[{'date':iso(),'minutes':30}]},
        PROGRESS: {'previous':None,'current':None},
        JOURNAL: {'version':3,'profile':profile(),'entries':{},'samples':{},'assessment_draft':None},
        CASE: {'version':'casebook.v1','variant':0,'row_id':'b','value':10,'decision_id':'n2'},
    }


class PythonQualityTest(TestCase):
    def setUp(self):
        self.api=TestClient(app)
        self.addCleanup(self.api.close)

    def test_exact_week_matches_independent_larger_oracle(self):
        for n,payload in enumerate(week_cases()):
            with self.subTest(case=n):
                request=StudyWeekRequest.model_validate(payload);before=request.model_dump()
                r=study_week(request)
                self.assertEqual({t.id:d.date for d in r.days for t in d.tasks},oracle_assign(payload))
                ids=[t.id for d in r.days for t in d.tasks]+[x.id for x in r.conflicts]+r.completed_ids
                self.assertCountEqual(ids,ORDER)
                self.assertEqual(request.model_dump(),before)
                self.assertEqual(r.summary.scheduled_minutes+ r.summary.free_minutes,r.summary.available_minutes)
                for d in r.days:
                    self.assertEqual(d.used_minutes,sum(t.minutes for t in d.tasks))
                    self.assertEqual(d.free_minutes+d.used_minutes,d.minutes)
                for c in r.conflicts:
                    if c.best_day is not None:
                        d=next(x for x in r.days if x.date==c.best_day)
                        self.assertEqual(c.extra_minutes,c.minutes-d.free_minutes);self.assertGreater(c.extra_minutes,0)
                        self.assertEqual(c.related_ids,[x.id for x in d.tasks])
                reverse=StudyWeekRequest.model_validate({'entries':payload['entries'][::-1],'days':payload['days'][::-1]})
                self.assertEqual(study_week(reverse),r)

    def test_week_date_extremes_and_no_selected_entries(self):
        for day in ('0001-01-01','9999-12-31','2000-02-29'):
            # Dates are inclusive; no calendar arithmetic overflow at year 9999.
            r=self.api.post(WEEK,json={'entries':[dict(id='line',done=False,due=day)],'days':[dict(date=day,minutes=30)]})
            self.assertEqual(r.status_code,200);self.assertEqual(r.json()['days'][0]['tasks'][0]['id'],'line')
        r=self.api.post(WEEK,json={'entries':[],'days':[dict(date='9999-12-31',minutes=480)]}).json()
        self.assertEqual(r['summary']['selected'],0);self.assertEqual(r['summary']['free_minutes'],480)

    def test_progress_refuses_same_revision_when_seal_is_invalid(self):
        def snapshot(n):return {'bank_version':BANK_VERSION,'method_version':METHOD_VERSION,
                    'skills':[{'id':k,'attempted':4,'correct':n,'total':4} for k in CAPABILITIES]}
        p={'previous':snapshot(3),'current':snapshot(4),'plan':{'line':'planned'},
           'conditions':{'sector':'all','minutes':480,'onsite':True}}
        a=self.api.post(PROGRESS,json=p);self.assertEqual(a.status_code,200)
        self.assertTrue(all(x['comparison']=='comparable' for x in a.json()['rows']))
        with patch('journal_seal.sealed_revision',return_value=False):
            r=self.api.post(PROGRESS,json=p);self.assertEqual(r.status_code,200)
            self.assertTrue(all(x['comparison']=='unsupported_version' and x['delta_correct'] is None and
                   x['delta_attempted'] is None and x['next_step']['kind']=='sample' for x in r.json()['rows']))
            self.assertEqual([x['current'] for x in r.json()['rows']],[x['current'] for x in a.json()['rows']])

    def test_progress_boundary_and_revision_fuzz(self):
        rng=Random(SEED+1)
        revisions=[(BANK_VERSION,METHOD_VERSION),('retired','old'),(BANK_VERSION,'different')]
        dims=list(CAPABILITIES)
        def snapshot():
            if rng.randrange(6)==0:return None
            b,m=rng.choice(revisions); rows=[]
            for k in rng.sample(dims,rng.randrange(6)):
                total=rng.choice([1,4,4,1000]);attempted=rng.choice([0,total,rng.randrange(total+1)])
                correct=rng.randrange(attempted+1);rows.append(dict(id=k,total=total,attempted=attempted,correct=correct))
            return dict(bank_version=b,method_version=m,skills=rows)
        for _ in range(500):
            prev,now=snapshot(),snapshot(); req=LearningProgressRequest.model_validate({'previous':prev,'current':now})
            result=learning_progress(req)
            for row in result.rows:
                a,b=row.previous,row.current
                if row.delta_correct is not None:
                    self.assertEqual(row.comparison,'comparable')
                    self.assertEqual((a.total,a.attempted,b.total,b.attempted),(4,4,4,4))
                    self.assertEqual(row.delta_correct,b.correct-a.correct)
                    self.assertEqual(row.delta_attempted,0)
                if row.delta_attempted is not None:
                    self.assertEqual(row.delta_attempted,b.attempted-a.attempted)
                if row.comparison not in ('partial','comparable'):
                    self.assertIsNone(row.delta_correct);self.assertIsNone(row.delta_attempted)
                if now is None or (now['bank_version'],now['method_version'])!=(BANK_VERSION,METHOD_VERSION):
                    self.assertEqual(row.next_step.kind,'sample')
                self.assertEqual(a.model_dump() if a else None,next((dict(attempted=x['attempted'],total=x['total'],correct=x['correct'])
                    for x in (prev or {}).get('skills',[]) if x['id']==row.id),None))

    def test_maximum_local_file_preserves_every_detached_answer_and_unicode_snapshot(self):
        raw=maximal_file(); before=deepcopy(raw)
        for escaped in (False,True):
            blob=json.dumps(raw,ensure_ascii=escaped,indent=2).encode()
            self.assertLessEqual(len(blob),MAX_BODY_BYTES)
            local=parse_local_journal(blob);self.assertEqual(local.journal.model_dump(mode='json'),raw)
            wire=project_restore(local.journal).model_dump(mode='json')
            self.assertNotIn('history',wire);self.assertNotIn('detached_drafts',wire);self.assertIsNone(wire['assessment_draft'])
            self.assertLess(len(json.dumps(wire)),2000)
        self.assertEqual(raw,before)

    def test_bound_and_no_echo_across_all_four_endpoints(self):
        for path,good in core_payloads().items():
            for body,status in [(json.dumps(good).encode().ljust(MAX_BODY_BYTES,b' '),200),
                                (json.dumps(good).encode().ljust(MAX_BODY_BYTES+1,b' '),413),
                                (json.dumps(dict(good,synthetic_marker='🚀'),ensure_ascii=False).encode().ljust(MAX_BODY_BYTES,b' '),422),
                                (b'['*2000+b']'*2000,422)]:
                with self.subTest(path=path,status=status):
                    r=self.api.post(path,content=body,headers={'content-type':'application/json'})
                    self.assertEqual(r.status_code,status,r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store')
                    self.assertNotIn('synthetic_marker',r.text);self.assertNotIn('set-cookie',r.headers)

    def test_deterministic_shape_fuzz_no_500_or_echo(self):
        rng=Random(SEED+2)
        atoms=[None,False,True,0,1.0,999999999999,'synthetic-marker',[],{},['synthetic-marker'],{'unrecognized':'synthetic-marker'}]
        for path,good in core_payloads().items():
            for _ in range(48):
                payload=deepcopy(good);key=rng.choice(list(payload));payload[key]=deepcopy(rng.choice(atoms))
                r=self.api.post(path,json=payload)
                with self.subTest(path=path,key=key):
                    self.assertIn(r.status_code,(200,422),r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store')
                    self.assertNotIn('synthetic-marker',r.text);self.assertNotIn('set-cookie',r.headers)

    def test_oversized_invalid_shapes_fail_before_per_key_error_amplification(self):
        many={f'field{i}':0 for i in range(25000)}
        draft=dict(encoding='choice-index.v1',bank_version=BANK_VERSION,method_version=METHOD_VERSION,
                   answers={'behavior':{},'samples':{k:True for k in many}})
        core=core_payloads()
        probes=[(PROGRESS,LearningProgressRequest,dict(core[PROGRESS],**many)),
                (PROGRESS,LearningProgressRequest,dict(core[PROGRESS],current={'bank_version':BANK_VERSION,
                    'method_version':METHOD_VERSION,'skills':[{'bad':0}]*20000})),
                (WEEK,StudyWeekRequest,dict(core[WEEK],entries=[{'bad':0}]*20000)),
                (JOURNAL,RestoreV3Request,dict(core[JOURNAL],profile=dict(profile(),**many))),
                (JOURNAL,RestoreV3Request,dict(core[JOURNAL],assessment_draft=draft)),
                (CASE,CaseAnswer,dict(core[CASE],**many))]
        for path, model, body in probes:
            with self.subTest(path=path):
                size=len(json.dumps(body,separators=(',',':')).encode());self.assertLess(size,MAX_BODY_BYTES)
                with self.assertRaises(ValidationError) as err:model.model_validate(body)
                self.assertEqual(err.exception.error_count(),1)
                r=self.api.post(path,json=body);self.assertEqual(r.status_code,422)
                self.assertEqual(r.json(),{'detail':[{'loc':['body'],'type':'validation_error','msg':'Nieprawidłowe dane wejściowe.'}]})

    def test_document_example_matches_source_notation(self):
        for variant in range(3):
            doc=self.api.get(f'/api/casebook/documents?variant={variant}').json()
            self.assertIn('O:3',doc['facts'][0]['value'])
            self.assertIn('opis',doc['facts'][0]['value'])
            self.assertTrue(all(':' in row['values'][2] for row in doc['rows']))

    def test_all_15_casebook_variants_signed_and_extreme_calculation(self):
        rng=Random(SEED+3)
        rows=list((case,i,row,values,note) for case,variants in (ANSWERS|EXTRA).items()
                  for i,(row,values,note) in enumerate(variants));rng.shuffle(rows)
        self.assertEqual(len(rows),15)
        for case,i,best,values,note in rows:
            source=self.api.get(f'/api/casebook/{case}?variant={i}').json()
            self.assertEqual(len(set(x['text'] for x in source['decisions'])),3)
            self.assertEqual(len(set(x['label'] for x in source['rows'])),3)
            for idx,value in enumerate(values):
                for observed in (value,-9999,9999,value-1):
                    body={'version':'casebook.v1','variant':i,'row_id':'abc'[idx],'value':observed,'decision_id':note}
                    r=self.api.post(f'/api/casebook/{case}/check',json=body)
                    self.assertEqual(r.status_code,200);result=r.json()
                    self.assertEqual(tuple(x['correct'] for x in result['checks']),('abc'[idx]==best,observed==value,True))
            self.assertEqual(self.api.get(f'/api/casebook/{case}?variant={i}').json(),source)
