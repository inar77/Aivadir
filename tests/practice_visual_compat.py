"""Compare all plain v1/v2 short-practice responses to the frozen pre-review server."""
from pathlib import Path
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
    for ed in ('','?edition=1','?edition=2'):
        compare('/api/practice'+ed);catalog=json.loads(fetch(old,'/api/practice'+ed)[1]);assert len(catalog['exercises'])==5
        for m in catalog['exercises']:
            for i in range(3):
                path=f'/api/practice/{m["id"]}?variant={i}'+('&'+ed[1:] if ed else '')
                compare(path)
                for j in range(3):
                    body=dict(version=catalog['version'],variant=i,choice=j);path=f'/api/practice/{m["id"]}/check'+ed
                    compare(path,body);compare(path+('&' if ed else '?')+'review=0',body)
    assert n==318,n
    print(f'{n} v1/v2 catalogs, sources and plain/default/review=0 feedback responses identical (bytes, status, content type, cache policy).')
    for ed,version in (('','practice-v1'),('?edition=1','practice-v1'),('?edition=2','practice-v2')):
        compare('/api/practice/missing'+ed);compare('/api/practice/missing/check'+ed,dict(version=version,variant=0,choice=0))
        compare('/api/practice/diagnosis-delay/check'+ed,dict(version='unknown',variant=0,choice=0));compare('/api/practice/diagnosis-delay/check'+ed,dict(version=version,variant=0,choice=5))
        compare('/api/practice/diagnosis-delay/check'+ed,dict(version=('practice-v2' if version=='practice-v1' else 'practice-v1'),variant=0,choice=0))
    print(f'{n-318} pre-existing error responses also identical.')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--baseline',type=Path,required=True);a=ap.parse_args()
    with serve(a.baseline.resolve()) as old,serve(Path(__file__).resolve().parents[1]) as new:run(old,new)
