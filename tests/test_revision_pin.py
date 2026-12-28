"""Versioned index submissions reject stale content before validation or scoring."""
from copy import deepcopy
from contextlib import ExitStack
import json
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from assessment import BANK_VERSION, METHOD_VERSION, AssessmentRequest
from api_privacy import MAX_BODY_BYTES
from catalog import SKILLS
from custom_tasks import CustomMatchRequest
from main import app
from revision_pin import AssessmentRevisionConflict

ROUTES = {
    '/api/assessment': 'evaluate_assessment',
    '/api/development': 'evaluate_development',
    '/api/career-exploration': 'explore_careers',
    '/api/custom/match': 'match_custom_tasks',
}
CONFLICT = {'code':'assessment_revision_mismatch',
            'detail':'Zestaw prób się zmienił. Zachowaj szkic bez oceny i rozpocznij nową próbę.'}


def data(path):
    body=dict(profile=dict(skills=dict.fromkeys(SKILLS),topics=[],goal='explore',sector='all',
                            minutes=45,onsite=False,style=[None]*3),
              answers={'behavior':{'diagnosis':0},'samples':{'cycle':0,'batch':None}})
    if path.endswith('/match'):
        body['board']={'version':1,'tasks':[]}
    return body


def pin(body,bank=BANK_VERSION,method=METHOD_VERSION):
    return dict(body,bank_version=bank,method_version=method)


class RevisionPinTest(TestCase):
    def setUp(self):
        self.api=TestClient(app)
        self.addCleanup(self.api.close)

    def post(self,path,body,status=200):
        r=self.api.post(path,json=body)
        self.assertEqual(r.status_code,status,r.text)
        self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertNotIn('set-cookie',r.headers)
        return r.json()

    def test_current_pin_output_matches_legacy_and_not_other_report_version(self):
        q=self.api.get('/api/assessment').json()
        for path in ROUTES:
            with self.subTest(path=path):
                b=data(path); pristine=deepcopy(b)
                unpinned=self.post(path,b)
                pinned=self.post(path,pin(b,q['bank_version'],q['method_version']))
                self.assertEqual(unpinned,pinned)
                self.assertEqual(b,pristine)
        report=self.post('/api/development',data('/api/development'))
        self.assertNotEqual(report['method_version'],q['method_version'])
        self.assertEqual(self.post('/api/development',pin(data('/api/development'),
                  method=report['method_version']),409),CONFLICT)

    def test_old_or_future_revision_same_id_never_scored(self):
        with ExitStack() as stack:
            functions={path:stack.enter_context(patch('main.'+fn,side_effect=AssertionError('unexpected scoring')))
                       for path,fn in ROUTES.items()}
            for path in ROUTES:
                for version in ('stale-marker','future-marker'):
                    for p in (pin(data(path),bank=version),pin(data(path),method=version)):
                        with self.subTest(path=path,version=version):
                            self.assertEqual(self.post(path,p,409),CONFLICT)
            for f in functions.values():f.assert_not_called()

    def test_retired_question_ids_rejected_as_revision_conflict_before_current_id_validation(self):
        for path in ROUTES:
            b=data(path);b['answers']['samples']['retired-sample']=2
            self.post(path,b,422)  # legacy validation remains intact
            self.post(path,pin(b),422)  # correct pin, but invalid today's ID
            self.assertEqual(self.post(path,pin(b,bank='old-bank'),409),CONFLICT)
            self.assertEqual(self.post(path,pin(b,method='old-method'),409),CONFLICT)
            b['answers']['behavior']['retired-axis']=0
            self.assertEqual(self.post(path,pin(b,bank='old-bank'),409),CONFLICT)

    def test_no_single_or_null_or_coerced_pin_can_bypass_conflict_check(self):
        for path in ROUTES:
            b=data(path)
            invalid=[dict(b,bank_version=BANK_VERSION),dict(b,method_version=METHOD_VERSION),
                     pin(b,None,None),pin(b,BANK_VERSION,None),pin(b,None,METHOD_VERSION)]
            for value in (False,True,1,1.0,[],{},'', 'x'*41, 'secret marker', 'abc\n', 'x\u0000'):
                invalid.extend([pin(b,value,METHOD_VERSION),pin(b,BANK_VERSION,value)])
            for body in invalid:
                with self.subTest(path=path,body=str(body)[-120:]):
                    out=self.post(path,body,422)
                    self.assertNotIn('secret marker',json.dumps(out))
                    self.assertNotIn('"input"',json.dumps(out))

    def test_conflict_precedes_any_scoring_and_personal_data_not_echoed(self):
        for path in ROUTES:
            b=pin(data(path),bank='secret-version-marker')
            b['profile']['unexpected-private-key']='private-value-marker'
            b['answers']['samples']['private-unknown-key']=1
            out=self.post(path,b,409)
            self.assertEqual(out,CONFLICT)
            for value in ('secret-version-marker','private-value-marker','private-unknown-key'):
                self.assertNotIn(value,json.dumps(out))

    def test_fail_closed_if_code_revision_seal_not_current_but_legacy_remains(self):
        baseline={path:self.post(path,data(path)) for path in ROUTES}
        with patch('journal_seal.sealed_revision',return_value=False):
            for path in ROUTES:
                self.assertEqual(self.post(path,pin(data(path)),409),CONFLICT)
                self.assertEqual(self.post(path,data(path)),baseline[path])

    def test_unrelated_routes_contracts_still_reject_pin_fields(self):
        for path,body in [('/api/plan/restore',dict(version=1,profile=data('/api/assessment')['profile'],entries={},samples={})),
                          ('/api/custom/restore',dict(version=1,tasks=[])),
                          ('/api/tasks/line/check',dict(choice=1))]:
            self.post(path,body)
            self.post(path,pin(body),422)

    def test_request_models_preserve_unpinned_serialization_and_strict_validation(self):
        for path,cls in [('/api/assessment',AssessmentRequest),('/api/custom/match',CustomMatchRequest)]:
            model=cls.model_validate(data(path)); serialized=model.model_dump(mode='json')
            self.assertNotIn('bank_version',serialized);self.assertNotIn('method_version',serialized)
            self.assertEqual(cls.model_validate(serialized),model)
            self.assertEqual(cls.model_validate(pin(data(path))).method_version,METHOD_VERSION)
            with self.assertRaises(ValidationError):cls.model_validate(pin(data(path),None,None))
            with self.assertRaises(AssessmentRevisionConflict): cls.model_validate(pin(data(path),bank='old'))

    def test_public_openapi_documents_409_only_for_pinned_scoring_routes(self):
        spec=self.api.get('/openapi.json').json()
        for path in ROUTES:
            route=spec['paths'][path]['post'];self.assertIn('409',route['responses'])
            self.assertEqual(route['responses']['409']['content']['application/json']['schema']['$ref'], '#/components/schemas/RevisionConflict')
        self.assertNotIn('409',spec['paths']['/api/plan/restore']['post']['responses'])
        for name in ('AssessmentRequest','CustomMatchRequest'):
            schema=spec['components']['schemas'][name]
            self.assertEqual(schema['dependentRequired'],{'bank_version':['method_version'],'method_version':['bank_version']})
            self.assertEqual(schema['properties']['bank_version']['type'],'string')
            self.assertEqual(schema['properties']['method_version']['type'],'string')
            self.assertNotIn('bank_version',schema['required']);self.assertNotIn('method_version',schema['required'])

    def test_http_size_limit_before_pin(self):
        body=json.dumps(pin(data('/api/assessment'),bank='stale')).encode().ljust(MAX_BODY_BYTES,b' ')
        for content,status in [(body,409),(body+b' ',413)]:
            r=self.api.post('/api/assessment',content=content,headers={'content-type':'application/json'})
            self.assertEqual(r.status_code,status);self.assertEqual(r.headers['cache-control'],'no-store')

    def test_questionnaire_then_simulated_new_deployment_cannot_reuse_old_pin(self):
        questionnaire=self.api.get('/api/assessment').json()
        original={path:pin(data(path),questionnaire['bank_version'],questionnaire['method_version']) for path in ROUTES}
        # Simulate receiving the exact old-origin client payload in a server
        # carrying a newly authored revision; no production catalog is modified.
        with ExitStack() as stack:
            stack.enter_context(patch('assessment.BANK_VERSION','simulated-next-bank'))
            stack.enter_context(patch('journal_seal.sealed_revision',return_value=True))
            for path,fn in ROUTES.items():
                f=stack.enter_context(patch('main.'+fn,side_effect=AssertionError('old data evaluated')))
                self.assertEqual(self.post(path,original[path],409),CONFLICT)
                f.assert_not_called()

    def test_valid_again_after_conflict_same_process(self):
        for path in ROUTES:
            a=self.post(path,pin(data(path)))
            self.assertEqual(self.post(path,pin(data(path),bank='old'),409),CONFLICT)
            self.assertEqual(self.post(path,pin(data(path))),a)
            self.assertEqual(self.post(path,data(path)),a)
