"""Synthetic local regression & preflight benchmark; no server/load/SLA claims.

Usage: python scripts/bench_legacy_quality.py --quick --snapshot OUTPUT.json
See LEGACY_QUALITY.md. Sequential TestClient measurements, then one extra
single-operation tracemalloc peak; not process RSS or real deployment throughput.
"""
from argparse import ArgumentParser
from copy import deepcopy
import gc
import hashlib
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
import tracemalloc

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from fastapi.testclient import TestClient
from api_privacy import MAX_BODY_BYTES
from assessment import BANK_VERSION,METHOD_VERSION
from catalog import SKILLS
from main import app


def profile():
    return dict(skills=dict.fromkeys(SKILLS),topics=[],goal='explore',sector='all',style=[None]*3,minutes=30,onsite=False)


def sample_answers():
    return {'behavior':{'diagnosis':0,'precision':None},'samples':{'cycle':0,'batch':None}}


def archive():
    id='00000000-0000-4000-8000-000000000001'
    row=dict(id='diagnosis',label='Archiwalny obszar',attempted=1,correct=0,total=4)
    return dict(version=1,active_attempt_id=id,attempts=[dict(attempt_id=id,saved_at='2024-02-29T10:15:30.125Z',
        bank_version='old-bank',method_version='old-method',skills=[row])])


def valid_cases():
    a=dict(profile=profile(),answers=sample_answers())
    task=dict(id='00000000-0000-4000-8000-000000000002',title='Syntetyczny przykład',description='Sprawdź dane ćwiczenia.',
        success='Wyjaśnij wynik.',skill_id='diagnosis',secondary_skill_ids=[],topics=[],sector='all',minutes=30,onsite=False,status='available')
    board=dict(version=1,tasks=[task]);journal=dict(version=1,profile=profile(),entries={'line':{'done':False,'due':'2026-12-29'}},
        samples={'line':True},assessment=sample_answers())
    return {'/api/assessment':deepcopy(a),'/api/development':deepcopy(a),'/api/career-exploration':deepcopy(a),
              '/api/custom/match':dict(deepcopy(a),board=deepcopy(board)), '/api/custom/restore':board,
              '/api/suggest':profile(),'/api/plan/restore':journal,
              '/api/plan/summary?today=2026-12-28':{'entries':journal['entries']},
              '/api/tasks/line/check':{'choice':1}, '/api/practice/diagnosis-delay/check':{'variant':0,'choice':1,'version':'practice-v1'}}


def hostiles(n=25000):
    """Large invalid shapes using already-closed schemas and known max sizes."""
    cases=valid_cases();many={f'field{i}':0 for i in range(n)}
    for path,body in cases.items():
        yield ('outer extra keys',path,dict(body,**many))
    for path in ('/api/assessment','/api/development','/api/career-exploration','/api/custom/match'):
        body=cases[path];yield ('nested answer map',path,dict(body,answers={'behavior':{},'samples':dict.fromkeys(many,True)}))
    yield ('nested profile keys','/api/assessment',dict(cases['/api/assessment'],profile=dict(profile(),**many)))
    yield ('profile skills too many','/api/suggest',dict(profile(),skills=dict.fromkeys(many,False)))
    custom=cases['/api/custom/restore'];task=custom['tasks'][0]
    yield ('custom task extra keys','/api/custom/restore',dict(custom,tasks=[dict(task,**many)]))
    yield ('custom many invalid tasks','/api/custom/restore',dict(version=1,tasks=[{'bad':0}]*20000))
    j=cases['/api/plan/restore'];yield ('legacy embedded answer extra keys','/api/plan/restore',dict(j,assessment=dict(sample_answers(),**many)))
    yield ('legacy embedded answer map','/api/plan/restore',dict(j,assessment={'behavior':dict.fromkeys(many,False),'samples':{}}))
    yield ('legacy many plan entries','/api/plan/restore',dict(j,entries=dict.fromkeys(many,None)))
    yield ('legacy nested entry fields','/api/plan/restore',dict(j,entries={'line':dict(done=False,**many)}))
    h=archive();h['attempts'][0]['skills'][0].update(many)
    yield ('legacy history nested fields','/api/plan/restore',dict(j,version=2,history=h))


def compact(data):return json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()


def main():
    parser=ArgumentParser(description=__doc__);parser.add_argument('--quick',action='store_true');parser.add_argument('--snapshot',type=Path)
    args=parser.parse_args();count=3 if args.quick else 12;records=[];valid_results={}
    with TestClient(app) as c:
        headers={'content-type':'application/json'}
        def post(path,b,expected):
            r=c.post(path,content=b,headers=headers)
            assert r.status_code==expected, (path,r.status_code,r.text[:256])
            assert r.headers.get('cache-control')=='no-store' and 'set-cookie' not in r.headers
            return r
        for path,body in valid_cases().items():
            valid_results[path]=post(path,compact(body),200).json()
            post(path,compact(body).ljust(MAX_BODY_BYTES,b' '),200)
        for label,path,body in hostiles():
            data=compact(body);assert len(data)<MAX_BODY_BYTES,(path,label,len(data))
            for _ in range(2):post(path,data,422)
            durations=[]
            for _ in range(count):
                start=perf_counter();r=post(path,data,422);durations.append(1000*(perf_counter()-start))
                assert 'field24999' not in r.text and '"input"' not in r.text
            gc.collect();tracemalloc.start();post(path,data,422);_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
            records.append(dict(path=path,shape=label,bytes=len(data),n=count,median_ms=round(median(durations),3),peak_traced_kib=round(peak/1024,1)))
        # Valid current pin produces the exact old response; stale pin precedes
        # old-index and extra-field validation. This is measured in both copies.
        for path in ('/api/assessment','/api/development','/api/career-exploration','/api/custom/match'):
            body=valid_cases()[path]
            assert valid_results[path]==post(path,compact(dict(body,bank_version=BANK_VERSION,method_version=METHOD_VERSION)),200).json()
            stale=dict(body,bank_version='old-bank',method_version=METHOD_VERSION,answers={'samples':{'old-question':1}},**{'unexpected':0})
            assert post(path,compact(stale),409).json()['code']=='assessment_revision_mismatch'
        if args.snapshot:
            args.snapshot.write_text(json.dumps(valid_results,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),request_limit=MAX_BODY_BYTES,
       valid_sha256=hashlib.sha256(json.dumps(valid_results,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),results=records),
       ensure_ascii=False,indent=2))


if __name__=='__main__':main()
