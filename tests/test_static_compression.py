"""Public byte, negotiation and range contract; no real user data."""
import gzip
from pathlib import Path
import os
import tempfile
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.datastructures import Headers
from starlette.routing import Mount

from api_privacy import CSP
from main import app,BASE
from static_compression import PublicStaticFiles,_qualities,ASSET_TYPES

PATH='/static/style.css'
SECURITY={'cache-control':'no-store','content-security-policy':CSP,'x-content-type-options':'nosniff',
          'referrer-policy':'no-referrer','x-frame-options':'DENY','permissions-policy':'camera=(), microphone=(), geolocation=()'}


class StaticCompressionTests(TestCase):
    def setUp(self):
        self.client=TestClient(app);self.addCleanup(self.client.close)

    def headers(self,response,vary=True):
        for name,value in SECURITY.items():self.assertEqual(response.headers.get(name),value,(response.status_code,name))
        self.assertNotIn('set-cookie',response.headers)
        if vary:self.assertIn('accept-encoding',response.headers.get('vary','').lower())

    def test_decoded_bytes_of_every_variant(self):
        mount=next(r for r in app.routes if isinstance(r,Mount));self.assertGreater(len(mount.app.variants),25)
        for filename,variant in mount.app.variants.items():
            path=Path(filename);relative='/static/'+path.relative_to(BASE/'static').as_posix()
            self.assertIn(path.suffix.lower(),ASSET_TYPES)
            with self.subTest(path=relative):
                identity=self.client.get(relative,headers={'Accept-Encoding':'identity'})
                self.assertEqual(identity.content,path.read_bytes());self.assertNotIn('content-encoding',identity.headers)
                with self.client.stream('GET',relative,headers={'Accept-Encoding':'gzip'}) as compressed:
                    raw=b''.join(compressed.iter_raw());self.assertEqual(compressed.headers['content-encoding'],'gzip')
                    self.assertEqual(len(raw),int(compressed.headers['content-length']));self.assertLess(len(raw),len(identity.content));self.assertEqual(gzip.decompress(raw),identity.content)
                    self.assertEqual(compressed.headers['content-type'],identity.headers['content-type'])
                    self.assertEqual(compressed.headers['last-modified'],identity.headers['last-modified'])
                    self.assertNotEqual(compressed.headers['etag'],identity.headers['etag']);self.assertEqual(compressed.headers['accept-ranges'],'none')
                    self.headers(compressed);self.headers(identity)

    def test_negotiation_quality_tokens_and_duplicates(self):
        groups={None:['','identity','br','xgzip','gzip;q=0','GZIP;Q=0','gzip;q=0.1','gzip;q=0, *;q=1',
                        'gzip;q=1.001','gzip;q=.5','gzip;q=-1','gzip;q=abc','gzip;q=0.0000','gzip;q=1;x=2','gzip;q=1,gzip;q=0',
                        'gzip;q=0.3,identity;q=0.4','*;q=0,identity;q=1','zstd,br','gzipx'],
                'gzip':['gzip','GZIP;Q=1','br,gzip,deflate','*;q=1','gzip;q=0.5, identity;q=0','identity;q=0,gzip',
                        '*;q=0,gzip','gzip;q=1,gzip;q=1','gzip;q=1.000,identity;q=0.999',', gzip ,', 'gZiP; q = 1.0']}
        for encoding,offers in groups.items():
            for offer in offers:
                with self.subTest(offer=offer):
                    r=self.client.get(PATH,headers={'Accept-Encoding':offer});self.assertEqual(r.status_code,200);self.assertEqual(r.headers.get('content-encoding'),encoding);self.headers(r)
        for offer in ('*;q=0','gzip;q=0,identity;q=0','identity;q=0,br','identity;q=0,gzip;q=0'):
            r=self.client.get(PATH,headers={'Accept-Encoding':offer});self.assertEqual(r.status_code,406);self.assertEqual(r.content,b'');self.headers(r)
        duplicate=Headers(raw=[(b'accept-encoding',b'gzip'),(b'accept-encoding',b'gzip;q=0')]);self.assertIsNone(_qualities(duplicate))
        combined=Headers(raw=[(b'accept-encoding',b'gzip'),(b'accept-encoding',b'br')]);self.assertEqual(_qualities(combined),(1000,1000))
        self.assertEqual(_qualities(Headers(raw=[])),(0,1000));self.assertIsNone(_qualities(Headers({'Accept-Encoding':'gzip,'*900})))

    def test_head_matches_get_length_type_and_tag(self):
        for encoding in ('identity','gzip'):
            expected=self.client.get(PATH,headers={'Accept-Encoding':encoding})
            head=self.client.head(PATH,headers={'Accept-Encoding':encoding});self.assertEqual(head.status_code,200);self.assertEqual(head.content,b'')
            for name in ('etag','content-length','content-type','content-encoding','accept-ranges','last-modified','vary'):
                self.assertEqual(head.headers.get(name),expected.headers.get(name),name)
            self.headers(head)

    def test_conditional_representations_and_dates(self):
        tags={};dates={}
        for encoding in ('identity','gzip'):
            v=self.client.get(PATH,headers={'Accept-Encoding':encoding});tags[encoding]=v.headers['etag'];dates[encoding]=v.headers['last-modified']
        for encoding,other in [('gzip','identity'),('identity','gzip')]:
            for method in ('GET','HEAD'):
                for tag in (tags[encoding],'W/'+tags[encoding],'"other", '+tags[encoding]):
                    r=self.client.request(method,PATH,headers={'Accept-Encoding':encoding,'If-None-Match':tag});self.assertEqual((r.status_code,r.content,r.headers['etag']),(304,b'',tags[encoding]));self.headers(r)
                r=self.client.request(method,PATH,headers={'Accept-Encoding':encoding,'If-None-Match':tags[other],'If-Modified-Since':dates[encoding]});self.assertEqual(r.status_code,200);self.assertEqual(r.headers['etag'],tags[encoding]);self.headers(r)
                r=self.client.request(method,PATH,headers={'Accept-Encoding':encoding,'If-Modified-Since':dates[encoding]});self.assertEqual((r.status_code,r.content),(304,b''));self.headers(r)
        wildcard=self.client.get(PATH,headers={'Accept-Encoding':'gzip','If-None-Match':'*'});self.assertEqual(wildcard.status_code,304);self.headers(wildcard)

    def test_range_and_if_range_are_identity_when_possible(self):
        data=self.client.get(PATH,headers={'Accept-Encoding':'identity'});z=self.client.get(PATH,headers={'Accept-Encoding':'gzip'})
        partial=self.client.get(PATH,headers={'Accept-Encoding':'gzip','Range':'bytes=10-29'});self.assertEqual(partial.status_code,206);self.assertEqual(partial.content,data.content[10:30]);self.assertEqual(partial.headers['content-range'],f'bytes 10-29/{len(data.content)}');self.assertNotIn('content-encoding',partial.headers);self.headers(partial)
        for validator,code in [(data.headers['etag'],206),(data.headers['last-modified'],206),(z.headers['etag'],200),('W/'+data.headers['etag'],200),('"fresh"',200)]:
            r=self.client.get(PATH,headers={'Accept-Encoding':'gzip','Range':'bytes=0-9','If-Range':validator});self.assertEqual(r.status_code,code);self.assertNotIn('content-encoding',r.headers);self.assertEqual(r.content,data.content[:10] if code==206 else data.content);self.headers(r)
        r=self.client.head(PATH,headers={'Accept-Encoding':'gzip','Range':'bytes=0-9'});self.assertEqual((r.status_code,r.content,r.headers['content-length']),(206,b'','10'));self.assertNotIn('content-encoding',r.headers)
        for value,code in [('bytes=999999999-',416),('items=0-9',400)]:
            r=self.client.get(PATH,headers={'Accept-Encoding':'gzip','Range':value});self.assertEqual(r.status_code,code);self.assertNotIn('content-encoding',r.headers);self.headers(r,vary=False)
        r=self.client.get(PATH,headers={'Accept-Encoding':'gzip,identity;q=0','Range':'bytes=0-9'});self.assertEqual(r.status_code,200);self.assertEqual(r.content,data.content);self.assertEqual(r.headers['content-encoding'],'gzip');self.assertNotIn('content-range',r.headers);self.headers(r)

    def test_nonstatic_and_private_api_are_never_compressed(self):
        cases=[('GET','/',None),('GET','/static/index.html',None),('GET','/static/type/studio-dm/OFL.txt',None),('GET','/api/assessment',None),('GET','/openapi.json',None),('GET','/api/catalog',None),('POST','/api/tasks/line/check',{'choice':1}),('POST','/api/tasks/line/check',{'choice':'synthetic-private-marker'})]
        for method,path,body in cases:
            opts={} if body is None else {'json':body}
            enc=self.client.request(method,path,headers={'Accept-Encoding':'gzip,identity;q=0'},**opts);raw=self.client.request(method,path,headers={'Accept-Encoding':'identity'},**opts)
            self.assertEqual((enc.status_code,enc.content),(raw.status_code,raw.content));self.assertNotIn('content-encoding',enc.headers);self.assertNotIn('vary',enc.headers);self.headers(enc,vary=False)
        self.assertEqual(self.client.get('/static/not-existing.js',headers={'Accept-Encoding':'gzip'}).status_code,404)
        self.assertEqual(self.client.get('/static/%2e%2e/assessment.py',headers={'Accept-Encoding':'gzip'}).status_code,404)

    def test_stale_snapshot_changes_and_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/'change.js';p.write_bytes(b'const old_value=1;\n'*200)
            external=root/'secret.txt';external.write_text('fictional-placeholder');(root/'alias.js').symlink_to(external)
            (root/'ignored.html').write_bytes(b'<p>no</p>'*1000);(root/'large.css').write_bytes(b'x'*(512*1024+1))
            a=FastAPI();mount=PublicStaticFiles(directory=root);a.mount('/static',mount)
            self.assertEqual(set(mount.variants),{str(p)});c=TestClient(a)
            try:
                old=c.get('/static/change.js',headers={'Accept-Encoding':'gzip'});self.assertEqual(old.headers['content-encoding'],'gzip');saved=p.stat()
                p.write_bytes(b'const new_value=2;\n'*200);os.utime(p,ns=(saved.st_atime_ns,saved.st_mtime_ns))
                updated=c.get('/static/change.js',headers={'Accept-Encoding':'gzip','If-None-Match':old.headers['etag']});self.assertNotIn('content-encoding',updated.headers);self.assertEqual(updated.content,p.read_bytes());self.assertEqual(updated.status_code,200)
                no_identity=c.get('/static/change.js',headers={'Accept-Encoding':'gzip,identity;q=0'});self.assertEqual(no_identity.status_code,406);self.assertNotIn('content-encoding',no_identity.headers)
            finally:c.close()
            for i in range(10):(root/f'g{i}.css').write_bytes(b'p { color: black; }\n'*100)
            with patch('static_compression.MAX_ASSETS',2),patch('static_compression.MAX_TOTAL_BYTES',4500):
                snapshot=PublicStaticFiles(directory=root).variants;self.assertLessEqual(len(snapshot),2);self.assertLessEqual(sum(len(x.body) for x in snapshot.values()),4500)
