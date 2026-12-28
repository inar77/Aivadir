"""Compare all valid old short-practice responses across two real server versions."""
from pathlib import Path
from itertools import product
import argparse,json
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from practice_browser import serve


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
    catalog=json.loads(fetch(old,'/api/practice')[1]);assert catalog['version']=='practice-v1';assert len(catalog['exercises'])==5
    for edition in ('','?edition=1'):compare('/api/practice'+edition)
    for item in catalog['exercises']:
        k=item['id'];assert item['variants']==3
        for i in range(item['variants']):
            for edition in ('','&edition=1'):compare(f'/api/practice/{k}?variant={i}'+edition)
            for j in range(3):
                body=dict(version='practice-v1',variant=i,choice=j)
                for edition in ('','?edition=1'):compare(f'/api/practice/{k}/check'+edition,body)
    assert n==122,n
    print(f'{n} v1 catalog/worksheet/feedback responses identical byte-for-byte, status, content type and cache policy.')
    for edition in ('','?edition=1'):
        compare('/api/practice/no-such-id'+edition)
        compare('/api/practice/no-such-id/check'+edition,dict(version='practice-v1',variant=0,choice=0))
        compare('/api/practice/diagnosis-delay/check'+edition,dict(version='unknown-version',variant=0,choice=0))
        compare('/api/practice/diagnosis-delay/check'+edition,dict(version='practice-v1',variant=3,choice=0))
        compare('/api/practice/diagnosis-delay?variant=3'+('&edition=1' if edition else ''))
    print(f'{n-122} additional old errors also identical.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);a=p.parse_args()
    with serve(a.baseline.resolve()) as old,serve(Path.cwd()) as new:run(old,new)
