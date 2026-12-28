"""Documentation metadata checks: no new serialization contract or scoring."""
from random import Random
import unittest

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import api_contract
from api_privacy import MAX_BODY_BYTES
from assessment import BANK_VERSION,METHOD_VERSION
from catalog import SKILLS,SECTORS,TOPICS
from journal_seal import verify_revision, sealed_revision
from main import app, Problem, InputIssue, InvalidInput, WRITE_ERRORS


class ApiDocsTests(unittest.TestCase):
    def setUp(self):
        self.api=TestClient(app);self.addCleanup(self.api.close)
        self.spec=self.api.get('/openapi.json').json()

    def get(self,path,status=200):
        r=self.api.get(path);self.assertEqual(r.status_code,status,r.text);return r.json()

    def post(self,path,body,status=200):
        r=self.api.post(path,json=body);self.assertEqual(r.status_code,status,r.text[:256]);return r.json()

    def ref(self,path,method,status):
        return self.spec['paths'][path][method]['responses'][str(status)]['content']['application/json']['schema']['$ref']

    def test_assessment_documents_only_no_runtime_response_model(self):
        self.assertEqual(self.ref('/api/assessment','get',200),'#/components/schemas/AssessmentQuestionnaireDoc')
        self.assertEqual(self.ref('/api/assessment','post',200),'#/components/schemas/AssessmentReportDoc')
        self.assertEqual(self.ref('/api/assessment','post',409),'#/components/schemas/RevisionConflict')
        p=self.spec['paths']['/api/assessment']['post']['requestBody']['content']['application/json']['schema']
        self.assertEqual(p['$ref'],'#/components/schemas/AssessmentRequest')
        routes=[r for r in app.routes if isinstance(r,APIRoute) and r.path=='/api/assessment']
        self.assertEqual(len(routes),2)
        self.assertTrue(all(r.response_model is None and r.response_field is None for r in routes))
        self.assertTrue(verify_revision());self.assertTrue(sealed_revision())

    def test_questionnaire_schema_models_actual_public_values_without_answer_key(self):
        q=self.get('/api/assessment')
        doc=api_contract.AssessmentQuestionnaireDoc.model_validate(q)
        self.assertEqual(doc.model_dump(mode='json'),q)
        schema=self.spec['components']['schemas']['AssessmentSampleDoc']['properties']
        for item in q['samples'].values():self.assertEqual(set(item),set(schema))
        self.assertNotIn('answer',schema);self.assertNotIn('explanation',schema)
        self.assertEqual((q['bank_version'],q['method_version']),(BANK_VERSION,METHOD_VERSION))

    def test_report_doc_matches_zero_partial_complete_and_constrained_examples(self):
        q=self.get('/api/assessment');rng=Random(62011);ids=list(q['samples']);axes=list(q['capabilities'])
        def profile(**overrides):
            return dict(skills=dict.fromkeys(SKILLS),topics=[],goal='explore',sector='all',style=[None]*3,minutes=45,onsite=False)|overrides
        fixtures=[(profile(),{}),(profile(minutes=1),{'samples':{ids[0]:0}}),
                  (profile(),{'samples':{ids[0]:0}}),(profile(),{'samples':{i:j%3 for j,i in enumerate(ids)}})]
        for _ in range(40):
            topics=rng.sample(list(TOPICS),rng.randrange(len(TOPICS)+1))
            answers={'samples':{i:rng.choice([None,0,1,2]) for i in rng.sample(ids,rng.randrange(len(ids)+1))},
                     'behavior':{i:rng.choice([None,0,1,2,3]) for i in axes}}
            fixtures.append((profile(topics=topics,sector=rng.choice(list(SECTORS)),style=[rng.choice([None,0,1,2,3,4]) for _ in range(3)],
                                     minutes=rng.choice([1,15,30,45,480]),onsite=rng.choice([True,False])),answers))
        saw_empty=saw_review=saw_duties=saw_zero=False
        for i,(p,a) in enumerate(fixtures):
            body={'profile':p,'answers':a}
            if i%2:body.update(bank_version=BANK_VERSION,method_version=METHOD_VERSION)
            result=self.post('/api/assessment',body)
            # This validates a separate metadata model only for QA. The route
            # itself continues returning its original dictionary unchanged.
            doc=api_contract.AssessmentReportDoc.model_validate(result)
            self.assertEqual(doc.model_dump(mode='json'),result)
            saw_empty|=not result['duties'];saw_review|=bool(result['review']);saw_duties|=bool(result['duties']);saw_zero|=result['attempted']==0
        self.assertTrue(saw_empty and saw_review and saw_duties and saw_zero)

    def test_casebook_error_mappings_match_runtime_contract(self):
        for path,method in [('/api/casebook','get'),('/api/casebook/{case_id}','get'),('/api/casebook/{case_id}/check','post')]:
            self.assertEqual(self.ref(path,method,422),'#/components/schemas/InvalidInput')
        for path,method in [('/api/casebook/{case_id}','get'),('/api/casebook/{case_id}/check','post'),('/api/tasks/{key}/check','post')]:
            self.assertEqual(self.ref(path,method,404),'#/components/schemas/Problem')
        self.assertEqual(self.ref('/api/casebook/{case_id}/check','post',413),'#/components/schemas/Problem')
        cases=[self.get('/api/casebook?edition=99',422),self.get('/api/casebook/weigh?variant=99',422),
               self.post('/api/casebook/weigh/check',{'version':'private-marker','variant':True},422)]
        for case in cases:
            self.assertEqual(api_contract.InvalidInput.model_validate(case).model_dump(),case)
            self.assertNotIn('private-marker',str(case))
        self.assertEqual(api_contract.Problem.model_validate(self.get('/api/casebook/nonexistent',404)).detail,'Nie ma takiej teczki.')
        missing=self.post('/api/casebook/nonexistent/check',dict(version='casebook.v1',variant=0,row_id='a',value=0,decision_id='n1'),404)
        self.assertEqual(api_contract.Problem.model_validate(missing).detail,'Nie ma takiej teczki.')
        over=self.api.post('/api/casebook/weigh/check',content=b' '*(MAX_BODY_BYTES+1),headers={'content-type':'application/json'})
        self.assertEqual(over.status_code,413);self.assertEqual(over.headers['cache-control'],'no-store');self.assertEqual(api_contract.Problem.model_validate(over.json()).detail,'Dane przekraczają limit 512 KiB.')
        self.assertEqual(self.post('/api/tasks/nonexistent/check',{'choice':1},404),{'detail':'Brak takiego zadania'})

    def test_shared_contract_symbols_remain_available_via_main(self):
        self.assertIs(Problem,api_contract.Problem);self.assertIs(InputIssue,api_contract.InputIssue)
        self.assertIs(InvalidInput,api_contract.InvalidInput);self.assertIs(WRITE_ERRORS,api_contract.WRITE_ERRORS)
        # Prior legacy paths should keep their exact common error schema names.
        for path in ('/api/plan/restore','/api/custom/match','/api/learning-progress','/api/study-week'):
            self.assertEqual(self.ref(path,'post',422),'#/components/schemas/InvalidInput')
            self.assertEqual(self.ref(path,'post',413),'#/components/schemas/Problem')
