"""Local stdlib starter validates only public source shape; never solves."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'static' / 'project_starter.py'
# No bytecode generated inside the public static directory, even if a developer
# runs tests without -B. The user can freely import their downloaded copy.
S = SimpleNamespace(**runpy.run_path(str(SCRIPT)))


def specimen():
    return {'version': 'experiments.v1', 'project_id': 'typed-synthetic',
            'sources': [{'title': 'Kontrola typów', 'columns': ['a','b','c','d','e','f'],
                         'rows': [[0, False, None, '', 'wiersz\n', '0'], [1, True, 0, '  ', 'a\r\nb', 'false']]}]}


def canonical(value):
    # Python equality treats False == 0; serialized equality also checks types.
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


class ProjectStarterTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.source = self.folder / 'source.json'
        self.destination = self.folder / 'solution.json'
        self.source.write_text(json.dumps(specimen(), ensure_ascii=False), encoding='utf-8')

    def run_starter(self, *args):
        # Execute a downloaded copy outside app checkout, in isolated Python.
        copy = self.folder / 'project_starter.py'
        if not copy.exists():
            copy.write_bytes(SCRIPT.read_bytes())
        return subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', str(copy), *map(str,args)], cwd=self.folder,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', timeout=10)

    def test_exact_typed_read_and_display_no_mutation(self):
        data = S.load_sources(self.source)
        self.assertEqual(canonical(data), canonical(specimen()))
        types = [type(x) for x in data['sources'][0]['rows'][0]]
        self.assertEqual(types, [int,bool,type(None),str,str,str])
        text = S.inspect_sources(data)
        self.assertIn('0 | false | null | "" | "wiersz\\n" | "0"', text)
        self.assertIn('int | bool | null/int | str | str | str', text)
        self.assertIn('"a\\r\\nb"', text)
        self.assertEqual(canonical(data), canonical(specimen()))
        original=self.source.read_bytes()
        out=self.run_starter('inspect',self.source)
        self.assertEqual(out.returncode,0,out.stderr);self.assertEqual(out.stdout.rstrip('\n'),text)
        self.assertEqual(self.source.read_bytes(),original)
        self.assertEqual({p.name for p in self.folder.iterdir()},{'source.json','project_starter.py'})

    def test_exclusive_create_exact_blank_import(self):
        out=self.run_starter('new-solution', self.source, self.destination)
        self.assertEqual(out.returncode,0,out.stderr)
        expected={'version':'experiments.v1','project_id':'typed-synthetic','values':{}}
        self.assertEqual(json.loads(self.destination.read_text('utf-8')),expected)
        self.assertLess(self.destination.stat().st_size,16*1024)
        # A previous student's output, including booleans/null, is not erased.
        self.destination.write_bytes(b'{"version":"experiments.v1","project_id":"typed-synthetic","values":{"a":0,"b":false,"c":null}}\n')
        before=self.destination.read_bytes()
        again=self.run_starter('new-solution',self.source,self.destination)
        self.assertEqual(again.returncode,2);self.assertIn('Nie został nadpisany',again.stderr);self.assertEqual(self.destination.read_bytes(),before)
        before_source=self.source.read_bytes()
        self.assertEqual(self.run_starter('new-solution',self.source,self.source).returncode,2)
        self.assertEqual(self.source.read_bytes(),before_source)
        self.assertEqual(canonical(S.empty_solution(S.load_sources(self.source))),canonical(expected))

    def test_no_overwrite_symlink_when_available(self):
        real=self.folder/'existing.json';real.write_bytes(b"old student's output")
        try: self.destination.symlink_to(real)
        except (OSError,NotImplementedError):self.skipTest('System does not allow symlinks')
        before=real.read_bytes()
        out=self.run_starter('new-solution',self.source,self.destination)
        self.assertEqual(out.returncode,2);self.assertEqual(real.read_bytes(),before);self.assertTrue(self.destination.is_symlink())

    def test_fail_closed_shape_version_ids_and_bounds(self):
        invalid=[]
        def changed(fn):
            x=specimen();fn(x);invalid.append(x)
        changed(lambda x:x.update(version='experiments.v2'))
        changed(lambda x:x.update(project_id='../private'))
        changed(lambda x:x.update(project_id='x'*49))
        changed(lambda x:x.update(expected='must-not-be-read'))
        changed(lambda x:x.pop('sources'))
        changed(lambda x:x.update(sources=[]))
        changed(lambda x:x.update(sources=x['sources']*25))
        changed(lambda x:x['sources'][0].update(columns=['a']*25))
        changed(lambda x:x['sources'][0].update(rows=x['sources'][0]['rows']*101))
        changed(lambda x:x['sources'][0]['rows'][0].pop())
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,2**53))
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,-2**53))
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,1.0))
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,{'not':'cell'}))
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,'a'*4001))
        changed(lambda x:x['sources'][0]['rows'][0].__setitem__(0,'\ud800'))
        changed(lambda x:x['sources'][0].update(title='\n'))
        changed(lambda x:x['sources'][0].update(key='private'))
        for number,record in enumerate(invalid):
            with self.subTest(case=number):
                self.source.write_text(json.dumps(record),encoding='utf-8')
                with self.assertRaises(S.SourceError):S.load_sources(self.source)
                with self.assertRaises(S.SourceError):S.new_solution(self.source,self.destination)
                self.assertFalse(self.destination.exists())
        boundary=specimen();boundary['sources'][0]['rows'][0][0]=2**53-1;boundary['sources'][0]['rows'][0][1]=-(2**53-1);boundary['sources'][0]['rows'][0][3]='a'*4000
        self.assertEqual(canonical(S.validate_sources(boundary)),canonical(boundary))

    def test_duplicate_keys_invalid_json_non_json_and_size(self):
        raw=json.dumps(specimen(),ensure_ascii=False)
        invalid=[raw.replace('"version":', '"version":"experiments.v1","version":',1).encode(),
                 raw.replace('"title":', '"title":"Kontrola typów","title":',1).encode(),
                 raw.replace('"sources":', '"sources":[],"sources":',1).encode(),
                 raw.replace('[0, false', '[NaN, false',1).encode(),
                 raw.replace('[0, false', '[Infinity, false',1).encode(),
                 b'\xff\xfe\xff', b'{"version":',b'['*2000+b']'*2000,
                 b' '* (S.MAX_SOURCE_BYTES+1)]
        for number,payload in enumerate(invalid):
            with self.subTest(case=number):
                self.source.write_bytes(payload)
                with self.assertRaises(S.SourceError):S.load_sources(self.source)
                with self.assertRaises(S.SourceError):S.new_solution(self.source,self.destination)
                self.assertFalse(self.destination.exists())
        # Optional UTF-8 BOM from a local editor; decoded values remain exact.
        self.source.write_bytes(b'\xef\xbb\xbf'+raw.encode())
        self.assertEqual(canonical(S.load_sources(self.source)),canonical(specimen()))

    def test_invalid_cli_errors_do_not_echo_file_or_path(self):
        marker='unrelated-private-synthetic-marker-7852'
        secret=self.folder/(marker+'.json');secret.write_text('{"unrelated":"'+marker+'"}',encoding='utf-8')
        result=self.run_starter('new-solution',secret,self.destination)
        self.assertEqual(result.returncode,2);self.assertNotIn(marker,result.stdout+result.stderr);self.assertFalse(self.destination.exists())
        missing=self.run_starter('inspect',self.folder/'not-there.json');self.assertEqual(missing.returncode,2)
        directory=self.run_starter('inspect',self.folder);self.assertEqual(directory.returncode,2)
