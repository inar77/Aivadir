"""A real terminal file → normal file chooser → working answers in the web UI, or legacy detachment."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright
from browser_flow import local_server

ROOT = Path(__file__).resolve().parents[1]


def terminal_file(path, flag, questions):
    sequence = [''] * (8 + len(questions['capabilities']))
    sequence += ['3' if name == 'limits' else '' for name in questions['samples']]
    result = subprocess.run([sys.executable, '-m', 'assess_cli', flag, str(path)], cwd=ROOT, text=True,
                            input='\n'.join([*sequence, '1'])+'\n', capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert 'Wyniki · 1 z 20 prób' in result.stdout
    return json.loads(path.read_bytes())


def check(browser, base, path, source, versioned, width, screenshots):
    ctx = browser.new_context(viewport={'width': width, 'height': 850}, accept_downloads=True)
    p = ctx.new_page(); p.set_default_timeout(10000); errors=[]; foreign=[]; posts=[]
    p.on('pageerror', lambda e: errors.append(str(e)))
    def record(req):
        if req.url.startswith('http') and urlsplit(req.url).netloc!=urlsplit(base).netloc: foreign.append(req.url)
        if req.method=='POST': posts.append((urlsplit(req.url).path,req.post_data_json))
    p.on('request',record)
    try:
        p.goto(base,wait_until='networkidle');expect(p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru')).to_be_visible()
        p.get_by_role('button',name='Mój plan').click()
        previous=p.locator('#history-section').element_handle()
        with p.expect_file_chooser() as picker:p.get_by_role('button',name='Wczytaj plik',exact=True).click()
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/plan/restore-v3') as restored:
            picker.value.set_files(path)
        assert restored.value.ok; p.wait_for_function('previous => !previous.isConnected',arg=previous);previous.dispose()
        expect(p.locator('#notice')).to_contain_text('Wczytano')
        card=p.locator('#myplan [data-plan-task="quality"]');expect(card).to_be_visible()
        body=restored.value.request.post_data_json
        assert not ({'history','detached_drafts','saved_snapshot_id','assessment'}&body.keys())
        assert (body['assessment_draft'] is not None)==versioned
        if versioned:
            assert body['assessment_draft']['answers']==source['assessment_draft']['answers']
            assert restored.value.json()['draft_status']=='ready'
        else:
            expect(p.locator('#notice')).to_contain_text('Nie wznowiono');expect(p.get_by_text('Niewznowione szkice (1)',exact=True)).to_be_visible()
        with p.expect_download() as downloaded:p.get_by_role('button',name='Pobierz plik',exact=True).click()
        output=json.loads(Path(downloaded.value.path()).read_bytes());assert output['entries']==source['entries']
        assert output['history']=={'version':1,'attempts':[],'active_attempt_id':None}
        if versioned:
            assert output==source
        else:
            assert output['assessment_draft'] is None
            detached=output['detached_drafts'];assert len(detached)==1 and detached[0]['answers']==source['assessment']
            assert detached[0]['bank_version'] is None and detached[0]['method_version'] is None
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/development') as direction:
            p.locator('#development-tab').click()
        d=direction.value.json();expect(p.locator('#development-result-title')).to_be_visible()
        assert d['attempted']==(1 if versioned else 0)
        if versioned:
            assert d['focus_id']=='quality'; expect(p.locator('#development-result-title')).to_have_text('Kontrola jakości partii')
            row=next(x for x in d['suggestions'] if x['id']=='quality');assert (row['correct'],row['attempted'],row['total'],row['category'])==(1,1,4,'develop')
        else:
            assert all(x['category']=='explore' for x in d['suggestions'])
        # Enter the concrete exercise behind this task, through the visible direction map.
        if d['focus_id']!='quality':
            p.locator('[data-development-focus="quality"]').click()
            expect(p.locator('#development-result-title')).to_have_text('Kontrola jakości partii')
        p.locator('[data-direction-sample="limits"]').click()
        answer=p.get_by_role('radio',name='C',exact=True)
        if versioned:expect(answer).to_be_checked()
        else:expect(answer).not_to_be_checked()
        if screenshots:
            screenshots.mkdir(parents=True,exist_ok=True);p.screenshot(path=str(screenshots/f'{width}-cli-v{3 if versioned else 1}.png'),animations='disabled')
        if versioned:
            with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/assessment') as actual:
                p.get_by_role('button',name='Podsumuj teraz').click()
            assert actual.value.ok
            row=next(x for x in actual.value.json()['skills'] if x['id']=='precision');assert (row['correct'],row['attempted'],row['total'])==(1,1,4)
        else:
            for endpoint,request in posts:
                if endpoint in {'/api/plan/restore-v3','/api/assessment','/api/development'}:
                    assert 'limits' not in json.dumps(request),('legacy choices were not meant to be transferred',endpoint)
        assert not errors and not foreign
        return {'width':width,'format':source['version'],'restored_plan':True,'resumable':versioned,'history_entries':0,'external_requests':0,'js_errors':0}
    finally:ctx.close()


if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path);args=parser.parse_args()
    evidence=[]
    with local_server() as base,tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
        with urlopen(base+'/api/assessment',timeout=5) as response: bank=json.load(response)
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for flag,versioned in [('--save',False),('--save-v3',True)]:
                file=Path(tmp)/('cli-v3.json' if versioned else 'cli-v1.json');source=terminal_file(file,flag,bank)
                for width in (390,768,1440):
                    event=check(browser,base,file,source,versioned,width,args.screenshots);evidence.append(event);print('PASS',event,flush=True)
        finally:browser.close()
    if args.screenshots:(args.screenshots/'cli-imports.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
