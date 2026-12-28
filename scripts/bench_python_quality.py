"""Local synthetic microbenchmarks (no throughput/load/production claims).

Run: python scripts/bench_python_quality.py --quick
Remove --quick for more samples. Timing uses sequential warm requests, and
separate single-operation tracemalloc measurements estimate Python heap peaks.
"""
from argparse import ArgumentParser
import gc
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
import tracemalloc

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]

from fastapi.testclient import TestClient
from api_privacy import MAX_BODY_BYTES
from assessment import BANK_VERSION,METHOD_VERSION
from assessment_catalog import CAPABILITIES
from casebook import make_case, case_check, CaseAnswer
from catalog import BY_ID
from journal_seal import verify_revision
from journal_v3 import parse_local_journal, project_restore, restore_v3
from learning_progress import LearningProgressRequest, learning_progress
from main import app
from study_week import StudyWeekRequest,study_week
from test_python_quality import core_payloads,maximal_file,iso


def measure(label,fn,count):
    for _ in range(3): fn()
    durations=[]
    for _ in range(count):
        start=perf_counter();fn();durations.append(1000*(perf_counter()-start))
    ordered=sorted(durations); p95=ordered[(95*len(ordered)+99)//100-1]
    gc.collect();tracemalloc.start();fn();_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    return dict(name=label,n=count,median_ms=round(median(durations),3),p95_ms=round(p95,3),peak_traced_kib=round(peak/1024,1))


def main():
    arg=ArgumentParser(description=__doc__);arg.add_argument('--quick',action='store_true');quick=arg.parse_args().quick
    rec=[]
    week=StudyWeekRequest.model_validate({'entries':[dict(id=k,done=False,due=None) for k in BY_ID],
                   'days':[dict(date=iso(i),minutes=480,onsite=True) for i in range(7)]})
    def snap(correct):return dict(bank_version=BANK_VERSION,method_version=METHOD_VERSION,
                    skills=[dict(id=k,total=4,attempted=4,correct=correct) for k in CAPABILITIES])
    progress=LearningProgressRequest.model_validate(dict(previous=snap(3),current=snap(4),
              plan={k:'planned' for k in BY_ID},conditions={'sector':'all','minutes':480,'onsite':True}))
    book=json.dumps(maximal_file(),ensure_ascii=True,indent=2).encode()
    local=parse_local_journal(book)
    wire=project_restore(local.journal)
    cases=[(cid,variant,make_case(cid,variant)) for cid in ('weigh','schedule','edition','flow','documents') for variant in range(3)]
    def all_cases():
        for cid,variant,case in cases:
            prompt=make_case(cid,variant).prompt
            selected=prompt.rows[case.key.record].id; choice=prompt.decisions[case.key.decision].id
            result=case_check(cid,CaseAnswer(version='casebook.v1',variant=variant,row_id=selected,value=case.key.values[case.key.record],decision_id=choice))
            assert result.complete
    def full_week():
        r=study_week(week);assert r.summary.scheduled==8
    def full_progress():
        r=learning_progress(progress);assert all(x.comparison=='comparable' for x in r.rows)
    count=30 if quick else 150
    rec.append(measure('study_week exact 8×7, generous capacities/all eligible',full_week,count))
    rec.append(measure('learning_progress complete five areas + 8 tasks',full_progress,count*4))
    rec.append(measure('casebook all 15 prompts + 15 successful checks per iteration',all_cases,count))
    rec.append(measure('journal v3 maximum escaped local file, parse/upgrade',lambda:parse_local_journal(book),max(10,count//3)))
    rec.append(measure('journal v3 minimal restore projection, validated model',lambda:restore_v3(wire),count*4))
    rec.append(measure('verify_revision source fingerprint (normally startup only)',lambda:verify_revision(),max(10,count//3)))

    with TestClient(app) as c:
        p=core_payloads();hdr={'content-type':'application/json'}
        def request(path,body,expected):
            r=c.post(path,content=body,headers=hdr);assert r.status_code==expected and r.headers['cache-control']=='no-store'
        for path,body in p.items():
            valid=json.dumps(body).encode();big=valid.ljust(MAX_BODY_BYTES,b' ')
            rec.append(measure(f'HTTP TestClient {path}, typical request',lambda path=path,valid=valid:request(path,valid,200),count))
            rec.append(measure(f'HTTP TestClient {path}, 512KiB padded valid',lambda path=path,big=big:request(path,big,200),max(10,count//3)))
        hostile=json.dumps(dict(p['/api/learning-progress'],**{f'unknown{i}':0 for i in range(25000)}),separators=(',',':')).encode()
        assert len(hostile)<MAX_BODY_BYTES
        rec.append(measure(f'HTTP TestClient progress, {len(hostile)}B with 25000 unknown keys (invalid)',
                           lambda:request('/api/learning-progress',hostile,422),3 if quick else 10))
    print(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'local_max_file_bytes':len(book),
                      'request_limit':MAX_BODY_BYTES,'results':rec},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
