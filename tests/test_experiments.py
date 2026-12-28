"""Public artifact oracles: intentionally never import private expected values."""
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from itertools import product
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from api_privacy import MAX_BODY_BYTES
from experiments import (ArtifactRequest, FitRequest, MAX_FIELDS, VERSION,
                         REVISION_SEALS, content_digest, revision_ready)
from main import app

ROOT='/api/experiments'


def oracle(doc):
    """Independent derivations use only the public worksheet tables/rules."""
    id=doc['item']['id']; tables=[x['rows'] for x in doc['sources']];source=tables[0]
    result={}
    if id=='clean-table':
        # Group normalized valid values first; conflict excludes the group.
        valid_rows=[(r,k,n*(1000 if unit=='g' else 1)) for r,k,n,unit in source
                    if type(n) is int and n>=0 and unit in {'g','mg'}]
        by_key=defaultdict(list)
        for r,k,n in valid_rows:by_key[k].append((r,n))
        accepted=[];valid_id={r:k for r,k,n in valid_rows}
        for r,k,*_ in source:
            if r not in valid_id:st='invalid'
            else:
                group=by_key[k]
                if len({n for _,n in group})>1:st='conflict'
                elif r!=group[0][0]:st='duplicate'
                else:st='accepted';accepted.append(group[0][1])
            result[r+'-status']=st
        result.update({'accepted-count':len(accepted),'total-mg':sum(accepted)})
    elif id=='event-pairs':
        by_job=defaultdict(lambda:defaultdict(list))
        for _,k,event,t in source:by_job[k][event].append(t)
        durations=[]
        for k,events in by_job.items():
            value=None
            if len(events['start'])==len(events['finish'])==1 and events['finish'][0]>=events['start'][0]:value=events['finish'][0]-events['start'][0]
            result['duration-'+k.lower()]=value;durations.append(value)
        result['unresolved-count']=durations.count(None)
    elif id=='temporal-join':
        missing=0
        for observation,item,day in tables[1]:
            candidates=sorted((r for r in source if r[0]==item and r[3]=='approved' and r[2]<=day),key=lambda r:r[2],reverse=True)
            result[observation+'-revision']=candidates[0][1] if candidates else None
            missing+=not candidates
        result['unmatched-count']=missing
    elif id=='counter-reset':
        previous=source[0][1];known=[];missing=0
        for row,observed,reset in source[1:]:
            if observed is None:amount=None
            elif reset:amount=observed
            elif previous is None or observed<previous:amount=None
            else:amount=observed-previous
            result[row+'-increment']=amount
            if amount is None:missing+=1
            else:known.append(amount)
            previous=observed
        result.update({'observed-total':sum(known),'unknown-count':missing})
    elif id=='workflow-trace':
        state='draft';failed=0
        for row,event in tables[1]:
            available=[target for old,wanted,target in source if old==state and event==wanted]
            if available:
                assert len(available)==1;state=available[0]
            else:failed+=1
            result[row+'-state']=state
        result['rejected-count']=failed
    elif id=='boundary-matrix':
        accepted=0
        for row,copies,kind,verified in source:
            if type(copies) is not int or copies not in range(1,6):status='invalid-copies'
            elif kind not in ['report','note']:status='invalid-kind'
            elif type(verified) is not bool:status='invalid-verified'
            else:status='accepted';accepted+=1
            result[row+'-status']=status
        result['accepted-count']=accepted
    elif id=='idempotent-log':
        counts=Counter();prior=[]
        for row,request,payload in source:
            first=next((v for k,v in prior if k==request),None)
            if first is None:status='accepted'
            elif first==payload:status='replay'
            else:status='conflict'
            prior.append((request,payload));counts[status]+=1;result[row+'-status']=status
        for status in ('accepted','replay','conflict'):result[status+'-count']=counts[status]
    elif id=='checksum-manifest':
        for name,text,claim in source:
            # Exact UTF-8 bytes from public JSON; no file reading or hashing
            # a real user's document. This independent stdlib calculation is
            # the natural oracle for a checksum exercise.
            computed=hashlib.sha256(text.encode('utf-8')).hexdigest()
            result[name+'-sha256']=computed;result[name+'-matches']=computed==claim
    elif id=='dependency-dag':
        # Independent iterative topological scheduling, not recursive memoization.
        scheduled={};pending={k:(n,[] if deps=='-' else deps.split(',')) for k,n,deps in source};predecessors={}
        while pending:
            ready=[k for k,(_,deps) in pending.items() if set(deps)<=scheduled.keys()]
            assert ready,'public source must be acyclic'
            for k in ready:
                duration,deps=pending.pop(k);p=max(deps,key=lambda d:scheduled[d][1],default=None)
                start=scheduled[p][1] if p is not None else 0;scheduled[k]=(start,start+duration);predecessors[k]=p
        for k,(a,b) in scheduled.items():result[k.lower()+'-start']=a;result[k.lower()+'-finish']=b
        last=max(scheduled,key=lambda k:scheduled[k][1]);result['project-finish']=scheduled[last][1]
        chain=[]
        while last is not None:chain.insert(0,last);last=predecessors[last]
        result['critical-chain']='-'.join(chain)
    elif id=='batch-size':
        p=dict(source);n=p['Liczba formularzy'];limit=p['Maksymalna wielkość partii'];times={}
        for b, in tables[1]:
            # Sum each full/final partial batch separately, not ceil formula.
            m=None if b>limit else sum(p['Przygotowanie partii [min]']+min(b,n-start)*p['Praca na formularz [min]'] for start in range(0,n,b))
            result[f'b{b}-minutes']=m
            if m is not None:times[f'b{b}']=m
        result['best-size']=min(times,key=times.get)
    elif id=='allocation-rounding':
        total=sum(v for _,v in source);quota={k:Fraction(10*v,total) for k,v in source};base={k:q.numerator//q.denominator for k,q in quota.items()}
        # Use exact rational remainders rather than integer divmod logic.
        remaining=10-sum(base.values());chosen=sorted(quota,key=lambda k:(-(quota[k]-base[k]),k))[:remaining]
        for k,n in base.items():result[k.lower()+'-floor']=n;result[k.lower()+'-allocated']=n+(k in chosen)
        result['allocated-total']=sum(result[k.lower()+'-allocated'] for k in base)
    elif id=='document-diff':
        a,b=source,tables[1];old=dict(a);new=dict(b);changed=0
        for k in old.keys()|new.keys():
            if k not in old:status='added'
            elif k not in new:status='removed'
            else:
                pos=[x[0] for x in a].index(k)!=[x[0] for x in b].index(k);text=old[k]!=new[k]
                status={(True,True):'moved-and-text-changed',(True,False):'moved',(False,True):'text-changed',(False,False):'unchanged'}[(pos,text)]
            result[k+'-change']=status;changed+=status!='unchanged'
        result['changed-count']=changed
    elif id=='test-traceability':
        known={k for k,_ in source};links=tables[1]
        for k in known:
            states={s for _,key,s in links if key==k}
            status='missing' if not states else ('failed' if 'fail' in states else ('all-pass' if states=={'pass'} else 'pending'))
            result[k.lower()+'-status']=status
        result['orphan-tests']=sum(key not in known for _,key,_ in links)
    elif id=='three-way-merge':
        conflicts=0
        for k,base,a,b in source:
            altered_a=a!=base;altered_b=b!=base
            if not altered_a and not altered_b:status='unchanged'
            elif altered_a and not altered_b:status='use-a'
            elif altered_b and not altered_a:status='use-b'
            elif a==b:status='both-agree'
            else:status='conflict';conflicts+=1
            result[k+'-action']=status
        result['conflict-count']=conflicts
    elif id=='minimal-projection':
        allowed={s[0] for s in tables[1]};projected={k:v for k,v in source if k in allowed}
        for k,_ in source:result[k.replace('_','-')+'-keep']=k in allowed
        result.update({'kept-count':len(projected),'omitted-count':len(source)-len(projected),
                       'record-id-value':projected['record_id'],'kind-value':projected['kind'],'duration-value':projected['duration_min'],'verified-value':projected['verified']})
    else:raise AssertionError(id)
    return result


def different(field,value):
    if field['nullable'] and value is not None:return None
    if field['kind']=='integer':return 0 if value is None else (value+1 if value<field['maximum'] else value-1)
    if field['kind']=='boolean':return not value
    if field['kind']=='digest':return ('0' if value!='0'*64 else '1')*64
    return next(x for x in field['choices'] if x!=value)


class ExperimentsTest(TestCase):
    def setUp(self):
        self.api=TestClient(app);self.addCleanup(self.api.close)

    def get(self,path,status=200):
        r=self.api.get(path);self.assertEqual(r.status_code,status,r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store');self.assertNotIn('set-cookie',r.headers);return r.json()

    def post(self,path,body,status=200):
        r=self.api.post(path,json=body);self.assertEqual(r.status_code,status,r.text[:256]);self.assertEqual(r.headers['cache-control'],'no-store');self.assertNotIn('set-cookie',r.headers);return r.json()

    def test_authored_catalogue_separate_from_existing_tasks_no_public_key(self):
        cat=self.get(ROOT);self.assertEqual(cat['version'],VERSION);ids=[x['id'] for x in cat['items']]
        self.assertEqual(len(ids),len(set(ids)));self.assertEqual(len(ids),15)
        old=self.get('/api/catalog');self.assertEqual(len(old['tasks']),8);self.assertFalse(set(ids)&old['tasks'].keys())
        self.assertEqual(set(Counter(f for x in cat['items'] for f in x['focus']).values()),{3})
        self.assertEqual(cat,self.get(ROOT))
        for x in cat['items']:
            self.assertTrue(15<=x['minutes']<=90);self.assertTrue(x['methods']);self.assertTrue(x['deliverable'])
            detail=self.get(ROOT+'/'+x['id']);self.assertEqual(detail['item'],x)
            self.assertTrue(1<=len(detail['fields'])<=MAX_FIELDS);self.assertEqual(len({f['id'] for f in detail['fields']}),len(detail['fields']))
            self.assertTrue(detail['steps'] and detail['criteria'] and detail['sources'])
            for table in detail['sources']:
                self.assertTrue(table['rows']);self.assertTrue(all(len(row)==len(table['columns']) for row in table['rows']))
            def public_keys(value):
                if isinstance(value,dict):
                    for key,v in value.items():
                        self.assertNotIn(key,('expected','answer','solution','correct','score','rank','suitability','profile','personality'))
                        public_keys(v)
                elif isinstance(value,list):
                    for v in value:public_keys(v)
            public_keys(detail);public_keys(cat)

    def test_all_15_artifacts_independent_public_oracle(self):
        cat=self.get(ROOT);fields_checked=0
        for x in cat['items']:
            id=x['id'];detail=self.get(ROOT+'/'+id);answers=oracle(detail)
            with self.subTest(id=id):
                self.assertEqual(set(answers),{f['id'] for f in detail['fields']})
                path=ROOT+'/'+id+'/check';result=self.post(path,{'version':VERSION,'values':answers})
                self.assertEqual(result['id'],id);self.assertEqual(result['version'],VERSION)
                self.assertTrue(all(c['state']=='match' for c in result['checks']))
                self.assertEqual({c['id']:c['expected'] for c in result['checks']},answers)
                fields_checked+=len(answers)
                # Independently change every field to a *schema-valid* wrong
                # value. Each mismatch gets a criterion and reference, no score.
                wrong={f['id']:different(f,answers[f['id']]) for f in detail['fields']}
                for key in answers:self.assertNotEqual(wrong[key],answers[key])
                feedback=self.post(path,{'version':VERSION,'values':wrong})
                self.assertTrue(all(c['state']=='review' and c['detail'] for c in feedback['checks']))
                self.assertEqual({c['id']:c['expected'] for c in feedback['checks']},answers)
                empty=self.post(path,{'version':VERSION,'values':{}})
                self.assertTrue(all(c['state']=='missing' and c['expected'] is None for c in empty['checks']))
                self.assertEqual(result,self.post(path,{'version':VERSION,'values':answers}))
                self.assertEqual(detail,self.get(ROOT+'/'+id))
                self.assertEqual(set(result),{'version','id','checks','note'})
        self.assertGreaterEqual(fields_checked,120)

    def test_absence_explicit_null_and_false_not_the_same(self):
        path=ROOT+'/counter-reset/check'
        missing=self.post(path,{'version':VERSION,'values':{}})
        answered=self.post(path,{'version':VERSION,'values':{'s5-increment':None}})
        a=next(x for x in missing['checks'] if x['id']=='s5-increment');b=next(x for x in answered['checks'] if x['id']=='s5-increment')
        self.assertEqual((a['state'],a['expected']),('missing',None));self.assertEqual((b['state'],b['expected']),('match',None))
        wrong=self.post(path,{'version':VERSION,'values':{'s5-increment':0}});self.assertEqual(next(x for x in wrong['checks'] if x['id']=='s5-increment')['state'],'review')
        path=ROOT+'/minimal-projection/check';r=self.post(path,{'version':VERSION,'values':{'verified-value':False}})
        self.assertEqual(next(x for x in r['checks'] if x['id']=='verified-value')['state'],'match')
        for value in (0,'false',None):self.post(path,{'version':VERSION,'values':{'verified-value':value}},422)

    def test_fit_all_empty_null_and_explicit_conditions(self):
        cat=self.get(ROOT);ids=[x['id'] for x in cat['items']];by={x['id']:x for x in cat['items']}
        for minutes,methods,focus in product([None,0,25,45,75,480],[None,[],['paper'],['python'],['spreadsheet','python']],
                                            [[],['diagnosis'],['precision','planning']]):
            request=dict(minutes=minutes,methods=methods,focus=focus);r=self.post(ROOT+'/fit',request)
            self.assertEqual([x['id'] for x in r['rows']],ids)
            for row in r['rows']:
                item=by[row['id']];tf=None if minutes is None else minutes>=item['minutes']
                mm=[] if methods is None else [x for x in item['methods'] if x in methods]
                mf=None if methods is None else bool(mm);fm=[x for x in item['focus'] if x in focus];ff=not focus or bool(fm)
                blocked=[name for name,ok in [('time',tf),('method',mf),('focus',ff)] if ok is False]
                unknown=[name for name,ok in [('time',tf),('method',mf)] if ok is None]
                self.assertEqual((row['time_fits'],row['method_fits'],row['focus_fits']),(tf,mf,ff))
                self.assertEqual(row['common_methods'],mm);self.assertEqual(row['focus_matches'],fm);self.assertEqual(row['focus_filter_applied'],bool(focus))
                self.assertEqual(row['fits_conditions'],not blocked);self.assertEqual(row['blockers'],blocked);self.assertEqual(row['unknown'],unknown)
                self.assertEqual(row['time_shortfall_minutes'],None if minutes is None else max(0,item['minutes']-minutes))
        self.assertEqual(cat,self.get(ROOT))

    def test_unknown_stale_and_shape_validation_do_not_echo(self):
        self.get(ROOT+'/unknown-project',404)
        self.post(ROOT+'/unknown-project/check',{'version':VERSION,'values':{}},404)
        for version in ('experiments.v0','experiments.v2','private-marker'):
            r=self.post(ROOT+'/clean-table/check',{'version':version,'values':{'old-key':'private-marker'}},409)
            self.assertNotIn('private-marker',json.dumps(r));self.assertEqual(set(r),{'detail'})
        with patch('experiments._SEALED',False):
            self.post(ROOT+'/clean-table/check',{'version':VERSION,'values':{'r01-status':'accepted'}},409)
        path=ROOT+'/clean-table/check'
        for values in [{'unknown-key':'private-marker'}, {'r01-status':'private-marker'}, {'r01-status':True},
                       {'total-mg':True},{'total-mg':1.0},{'total-mg':'123'},{'total-mg':-1},{'total-mg':None},
                       {'r01-status':'x'*65},{'a'*49:1},{'total-mg':1000001}, {'total-mg':[]}, {'total-mg':{}}]:
            r=self.post(path,{'version':VERSION,'values':values},422);self.assertNotIn('private-marker',json.dumps(r));self.assertNotIn('"input"',json.dumps(r))
        for values in ({'notes-sha256':'A'*64},{'notes-sha256':'g'*64},{'notes-sha256':'a'*63}):
            self.post(ROOT+'/checksum-manifest/check',{'version':VERSION,'values':values},422)
        for v in (None,True,1,'bad version','x'*41):self.post(path,{'version':v,'values':{}},422)

    def test_fit_limits_and_malformed_inputs(self):
        ok={'minutes':45,'methods':['python'],'focus':['planning']}
        for x in [dict(ok,minutes=v) for v in (-1,481,True,1.0,'45')]+[
            dict(ok,methods=['python','python']),dict(ok,methods=['unknown']),dict(ok,methods=['python']*4),
            dict(ok,focus=['planning','planning']),dict(ok,focus=['planning']*6),dict(ok,focus=None),dict(ok,focus=['private-marker']),dict(ok,extra='private-marker')]:
            r=self.post(ROOT+'/fit',x,422);self.assertNotIn('private-marker',json.dumps(r))
        for key in ok:
            body=deepcopy(ok);del body[key];self.post(ROOT+'/fit',body,422)

    def test_hostile_shapes_byte_limit_and_clean_errors(self):
        for cls,body in [(ArtifactRequest,{'version':VERSION,'values':{f'field-{i}':True for i in range(20000)}}),
                         (FitRequest,{'minutes':0,'methods':['bad-method']*18000,'focus':[]})]:
            with self.assertRaises(ValidationError) as err:cls.model_validate(body)
            # Pydantic may count distinct branches; the collection guard must
            # avoid constructing tens of thousands of item-level errors.
            self.assertLessEqual(err.exception.error_count(),2)
        base={'version':VERSION,'values':{}}
        self.post(ROOT+'/clean-table/check',dict(base,values={f'x{i}':0 for i in range(33)}),422)
        payload=json.dumps(base).encode().ljust(MAX_BODY_BYTES,b' ')
        for data,status in [(payload,200),(payload+b' ',413),(b'['*2000+b']'*2000,422)]:
            r=self.api.post(ROOT+'/clean-table/check',content=data,headers={'content-type':'application/json'})
            self.assertEqual(r.status_code,status);self.assertEqual(r.headers['cache-control'],'no-store')

    def test_openapi_new_contracts_and_no_submission_of_profile(self):
        spec=self.get('/openapi.json');paths=spec['paths'];schemas=spec['components']['schemas']
        for path,method,name in [(ROOT,'get','ExperimentCatalog'),(ROOT+'/{id}','get','ExperimentDetail'),
                                  (ROOT+'/fit','post','FitReport'),(ROOT+'/{id}/check','post','ArtifactReport')]:
            self.assertEqual(paths[path][method]['responses']['200']['content']['application/json']['schema']['$ref'],'#/components/schemas/'+name)
        for path in (ROOT+'/fit',ROOT+'/{id}/check'):
            self.assertEqual(paths[path]['post']['responses']['422']['content']['application/json']['schema']['$ref'],'#/components/schemas/InvalidInput')
            self.assertEqual(paths[path]['post']['responses']['413']['content']['application/json']['schema']['$ref'],'#/components/schemas/Problem')
        self.assertEqual(paths[ROOT+'/{id}/check']['post']['responses']['409']['content']['application/json']['schema']['$ref'],'#/components/schemas/Problem')
        self.assertEqual(set(schemas['ArtifactRequest']['properties']),{'version','values'})
        self.assertEqual(set(schemas['FitRequest']['properties']),{'minutes','methods','focus'})
        self.assertNotIn('expected',schemas['ArtifactField']['properties'])
        self.post(ROOT+'/fit',{'minutes':45,'methods':['python'],'focus':[],'profile':{'anything':'private-marker'}},422)
        self.post(ROOT+'/clean-table/check',{'version':VERSION,'values':{},'profile':'private-marker'},422)

    def test_revision_fixture_seal(self):
        self.assertTrue(revision_ready());self.assertEqual(content_digest(),REVISION_SEALS[VERSION],
           'Po zmianie źródła, kryterium lub wartości referencyjnej nadaj nową rewizję zamiast nadpisywać pieczęć starej.')
