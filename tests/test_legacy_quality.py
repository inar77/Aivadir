"""Large invalid shapes and legacy public-contract preservation (synthetic only)."""
from copy import deepcopy
import json
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError

from api_privacy import MAX_BODY_BYTES
from assessment import AssessmentRequest, BANK_VERSION, METHOD_VERSION
from assessment_catalog import CAPABILITIES, SAMPLES
from catalog import TOPICS
from custom_tasks import CustomBoard, CustomMatchRequest, MAX_CUSTOM_TASKS
from engine import Profile
from journal_seal import verify_revision, sealed_revision, bank_digest, method_digest, BANK_SEALS, METHOD_SEALS
from main import app, Answer
from planner import Journal, PlanSummaryRequest
from practice_lab import PracticeAnswer
from revision_pin import AssessmentRevisionConflict
from scripts.bench_legacy_quality import valid_cases, hostiles, compact
from test_python_quality import maximal_file

PINS={'/api/assessment':'evaluate_assessment','/api/development':'evaluate_development',
      '/api/career-exploration':'explore_careers','/api/custom/match':'match_custom_tasks'}
ERROR={'detail':[{'loc':['body'],'type':'validation_error','msg':'Nieprawidłowe dane wejściowe.'}]}
CONFLICT={'code':'assessment_revision_mismatch',
          'detail':'Zestaw prób się zmienił. Zachowaj szkic bez oceny i rozpocznij nową próbę.'}
MODELS={'/api/assessment':AssessmentRequest, '/api/development':AssessmentRequest,
        '/api/career-exploration':AssessmentRequest, '/api/custom/match':CustomMatchRequest,
        '/api/custom/restore':CustomBoard, '/api/suggest':Profile, '/api/plan/restore':Journal,
        '/api/plan/summary?today=2026-12-28':PlanSummaryRequest,
        '/api/tasks/line/check':Answer, '/api/practice/diagnosis-delay/check':PracticeAnswer}


class LegacyQualityTest(TestCase):
    def setUp(self):
        self.api=TestClient(app);self.addCleanup(self.api.close)

    def post(self,path,payload,status):
        r=self.api.post(path,json=payload)
        self.assertEqual(r.status_code,status,r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertNotIn('set-cookie',r.headers);self.assertEqual(r.headers['referrer-policy'],'no-referrer')
        return r.json()

    def test_all_large_invalid_objects_reject_once_before_item_validation(self):
        for label,path,body in hostiles():
            with self.subTest(path=path,label=label):
                self.assertLess(len(compact(body)),MAX_BODY_BYTES)
                with self.assertRaises(ValidationError) as error:MODELS[path].model_validate(body)
                self.assertEqual(error.exception.error_count(),1)
                out=self.post(path,body,422);self.assertEqual(out,ERROR)
        # The public union used by plan/summary may legitimately issue one
        # error from each branch, not tens of thousands from each branch.
        many={f'field{i}':0 for i in range(25000)}
        with self.assertRaises(ValidationError) as e:TypeAdapter(Journal|PlanSummaryRequest).validate_python(dict(entries={},**many))
        self.assertEqual(e.exception.error_count(),2)

    def test_mismatch_has_priority_before_guard_and_scoring_even_under_large_input(self):
        many={f'field{i}':0 for i in range(25000)};cases=valid_cases()
        for path,fn in PINS.items():
            with self.subTest(path=path), patch('main.'+fn,side_effect=AssertionError('unexpected scoring')) as scoring:
                outer=dict(cases[path],bank_version='old-bank-marker',method_version=METHOD_VERSION,**many)
                nested=dict(cases[path],bank_version=BANK_VERSION,method_version='old-method-marker',
                            answers={'behavior':{},'samples':dict.fromkeys(many,True)})
                for data in (outer,nested):
                    self.assertLess(len(compact(data)),MAX_BODY_BYTES)
                    self.assertEqual(self.post(path,data,409),CONFLICT)
                    with self.assertRaises(AssessmentRevisionConflict):MODELS[path].model_validate(data)
                self.assertEqual(self.post(path,dict(outer,bank_version=BANK_VERSION),422),ERROR)
                self.assertEqual(self.post(path,dict(nested,method_version=METHOD_VERSION),422),ERROR)
                scoring.assert_not_called()

    def test_new_guard_does_not_change_old_or_current_pinned_good_outputs(self):
        for path,body in valid_cases().items():
            out=self.post(path,body,200);self.assertEqual(out,self.post(path,body,200))
            if path in PINS:
                self.assertEqual(out,self.post(path,dict(body,bank_version=BANK_VERSION,method_version=METHOD_VERSION),200))
        self.assertTrue(verify_revision());self.assertTrue(sealed_revision())
        self.assertEqual(bank_digest(),BANK_SEALS[BANK_VERSION]);self.assertEqual(method_digest(),METHOD_SEALS[METHOD_VERSION])

    def test_partial_legacy_assessment_maps_and_nullable_fields_still_accepted(self):
        # Default factories on the sealed model allow absent maps. Guard must
        # not invent the stronger v3 shape restrictions for v1/v2 clients.
        for answers in ({},{'behavior':{'diagnosis':None}},{'samples':{'cycle':None}},
                        {'behavior':{},'samples':{'cycle':0,'batch':None}}):
            for path in PINS:
                b=dict(valid_cases()[path],answers=answers)
                self.post(path,b,200)
        b=valid_cases()['/api/plan/restore'];b['assessment']=None
        self.assertEqual(self.post('/api/plan/restore',b,200),b)
        del b['assessment'];self.assertEqual(self.post('/api/plan/restore',b,200),b)

    def test_boundary_maximum_valid_custom_board_history_and_raw_answers(self):
        task=valid_cases()['/api/custom/restore']['tasks'][0]
        board={'version':1,'tasks':[dict(task,id=f'00000000-0000-4000-8000-{i+1:012x}',
                   title='🚀'*80,description='ą'*300,success='ź'*200,topics=list(TOPICS),
                   secondary_skill_ids=['precision','planning']) for i in range(MAX_CUSTOM_TASKS)]}
        self.assertLess(len(compact(board)),MAX_BODY_BYTES)
        self.assertEqual(self.post('/api/custom/restore',board,200),board)
        out=self.post('/api/custom/match',dict(valid_cases()['/api/custom/match'],board=board),200)
        self.assertEqual(len(out['matches']),MAX_CUSTOM_TASKS)
        raw=maximal_file();journal={k:v for k,v in raw.items() if k not in ('assessment_draft','detached_drafts')}
        journal['version']=2;journal['assessment']={'behavior':dict.fromkeys(CAPABILITIES,None),
                                                   'samples':dict.fromkeys(SAMPLES,None)}
        self.assertLess(len(compact(journal)),MAX_BODY_BYTES)
        self.assertEqual(self.post('/api/plan/restore',journal,200),journal)

    def test_body_bytes_boundary_and_non_echo_all_ten_routes(self):
        for path,body in valid_cases().items():
            good=compact(body).ljust(MAX_BODY_BYTES,b' ')
            foreign=compact(dict(body,synthetic_marker='🚀')).ljust(MAX_BODY_BYTES,b' ')
            for content,status in [(good,200),(good+b' ',413),(foreign,422),(foreign+b' ',413),
                                   (b'['*2000+b']'*2000,422)]:
                with self.subTest(path=path,status=status):
                    r=self.api.post(path,content=content,headers={'content-type':'application/json'})
                    self.assertEqual(r.status_code,status,r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store')
                    self.assertNotIn('synthetic_marker',r.text);self.assertNotIn('set-cookie',r.headers)

    def test_deterministic_shape_fuzz_all_ten_routes_no_500(self):
        rng=Random(882001);atoms=[None,True,False,0,1.0,999999999999,'synthetic-marker',[],{},['synthetic-marker'],{'x':'synthetic-marker'}]
        for path,body in valid_cases().items():
            for _ in range(40):
                candidate=deepcopy(body);key=rng.choice(list(candidate));candidate[key]=deepcopy(rng.choice(atoms))
                r=self.api.post(path,json=candidate)
                with self.subTest(path=path,key=key):
                    self.assertIn(r.status_code,(200,422),r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store')
                    self.assertNotIn('synthetic-marker',r.text);self.assertNotIn('set-cookie',r.headers)

    def test_cli_old_save_unchanged_valid_legacy_journal(self):
        # Genuine command in a disposable directory; all prompts skipped.
        with TemporaryDirectory() as work:
            path=Path(work)/'synthetic.json'
            run=subprocess.run([sys.executable,'-m','assess_cli','--save',str(path)],input='\n'*50,
                     text=True,capture_output=True,timeout=10,cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(run.returncode,0,run.stderr[-1000:]);self.assertTrue(path.is_file())
            doc=json.loads(path.read_text());self.assertEqual(doc['version'],1);self.assertNotIn('history',doc)
            expected=Journal.model_validate(doc).model_dump(mode='json',exclude_unset=True)
            self.assertEqual(self.post('/api/plan/restore',doc,200),expected)
