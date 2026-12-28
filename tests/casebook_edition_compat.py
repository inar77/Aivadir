"""Byte-for-byte valid v1 HTTP response parity against a frozen earlier checkout."""
from pathlib import Path
from itertools import product
import argparse,sys,json
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from practice_browser import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_casebook import ANSWERS
from test_casebook_extra import EXTRA


def run(old,new):
    n=0
    def fetch(url,path,body=None):
        q=Request(url+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
        try:r=urlopen(q,timeout=10)
        except HTTPError as r:return r.code,r.read(),r.headers.get('Content-Type'),r.headers.get('Cache-Control')
        with r:return r.status,r.read(),r.headers.get('Content-Type'),r.headers.get('Cache-Control')
    def compare(path,body=None):
        a,b=fetch(old,path,body),fetch(new,path,body);assert a==b,(path,body,a,b)
        nonlocal n;n+=1
    for ed in ('','?edition=1','?edition=2'):compare('/api/casebook'+ed)
    for key,vs in {**ANSWERS,**EXTRA}.items():
        for variant,(_,vals,_) in enumerate(vs):
            for ed in ('','&edition=1','&edition=2'):
                compare(f'/api/casebook/{key}?variant={variant}'+ed)
            for j,off,note in product(range(3),(0,1),('n1','n2','n3')):
                body=dict(version='casebook.v1',variant=variant,row_id='abc'[j],value=vals[j]+off,decision_id=note)
                for ed in ('','?edition=1','?edition=2'):compare(f'/api/casebook/{key}/check'+ed,body)
    assert n==858,n
    print(f'{n} v1 catalog/worksheet/feedback responses identical byte-for-byte, status, content type and cache policy.')
    # Additional old v1 structural errors remain identical. Future v2 mismatch
    # is intentionally a new 409; never compare it as a valid old request.
    for ed in ('','?edition=1','?edition=2'):
        bad=dict(version='casebook.v1',variant=9,row_id='a',value=0,decision_id='n2')
        compare('/api/casebook/flow/check'+ed,bad)
        compare('/api/casebook/unknown/check'+ed,dict(bad,variant=0))
        compare('/api/casebook/flow/check'+ed,dict(bad,variant=0,version='unknown-marker'))
    print(f'{n-858} additional old errors also identical.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);a=p.parse_args()
    with serve(a.baseline.resolve()) as old,serve(Path.cwd()) as new:run(old,new)
