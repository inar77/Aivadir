"""Cross-integration: actual public Project downloads → Python → manual importer.

No answer-key imports. No checking endpoint used. Optional Chromium path for a
local Playwright installation; public source data only, all 15 projects.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from browser_flow import local_server

ROOT=Path(__file__).resolve().parents[1]
STARTER=ROOT/'static'/'project_starter.py'
BASE='/api/experiments'

def canonical(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False)

def reach(page,item):
    locator=page.locator;selector=f'[data-experiment-item="{item["id"]}"]:visible'
    if not locator(selector).count():locator(f'[data-experiment-browse="{item["focus"][0]}"]:visible').click()
    locator(selector).click();card=locator(f'[data-experiment-id="{item["id"]}"]');expect(card).to_be_visible(timeout=9000);return card

def run_local(script,folder,*args):
    return subprocess.run([sys.executable,'-I','-X','utf8','-B',str(script),*map(str,args)], cwd=folder,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8',timeout=15)

def tags(value):
    found=set()
    if value is None:found.add('null')
    elif type(value) is bool:found.add('false' if not value else 'true')
    elif type(value) is int and value==0:found.add('zero_int')
    elif type(value) is str:
        if value=='':found.add('empty_str')
        if '\n' in value:found.add('newline_str')
    return found

def run(browser,url,width,shots):
    context=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    page=context.new_page();page.set_default_timeout(12000)
    posts=[];outside=[];errors=[];static_gets=[]
    def request(r):
        ref=urlsplit(r.url)
        if ref.scheme in ('http','https') and ref.netloc!=urlsplit(url).netloc:outside.append(r.url)
        if r.method=='POST' and ref.path.startswith(BASE):posts.append(r.url)
        if r.method=='GET' and ref.path=='/static/project_starter.py':static_gets.append(r.url)
    page.on('request',request);page.on('pageerror',lambda error:errors.append(str(error)))
    try:
        catalog_request=context.request.get(url+BASE);assert catalog_request.ok;catalog=catalog_request.json();assert len(catalog['items'])==15
        asset=context.request.get(url+'/static/project_starter.py');assert asset.ok and asset.body()==STARTER.read_bytes();assert not context.cookies()
        page.goto(url,wait_until='networkidle');page.locator('#lab').click();expect(page.locator('#practice-variant')).to_be_visible();page.locator('[data-experiments-open]').click();expect(page.locator('[data-experiment-id=clean-table]')).to_be_visible()
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary);script=folder/'project_starter.py';cases=[];special=set()
            for i,item in enumerate(catalog['items']):
                identity=item['id'];card=reach(page,item);raw=context.request.get(url+BASE+'/'+identity);assert raw.ok;detail=raw.json();assert set(detail)=={'version','item','sources','steps','fields','criteria','note'}
                source_expected={'version':detail['version'],'project_id':detail['item']['id'],'sources':detail['sources']}
                tools=card.locator('.xp-source-tools');tools.locator('summary').click();expect(tools.locator('[data-experiment-starter-download]')).to_be_visible()
                if i==0:
                    link=tools.locator('[data-experiment-starter-download]');expect(link).to_have_attribute('download','project_starter.py');expect(link).to_have_attribute('href','/static/project_starter.py')
                    with page.expect_download() as downloaded:link.click()
                    assert downloaded.value.suggested_filename=='project_starter.py' and downloaded.value.url==url+'/static/project_starter.py';downloaded.value.save_as(script);assert script.read_bytes()==STARTER.read_bytes()==asset.body()
                    assert run_local(script,folder,'--help').returncode==0
                with page.expect_download() as downloaded:tools.locator('[data-experiment-source-download]').click()
                assert downloaded.value.suggested_filename=='aivadir-projekt-'+identity+'.json'
                source=folder/downloaded.value.suggested_filename;downloaded.value.save_as(source)
                original=source.read_bytes();actual=json.loads(original);assert canonical(actual)==canonical(source_expected)
                # The actual exported file is passed to the downloaded, standalone script.
                rendered=run_local(script,folder,'inspect',source);assert rendered.returncode==0,(identity,rendered.stderr)
                for table in detail['sources']:
                    assert json.dumps(table['title'],ensure_ascii=False) in rendered.stdout
                    for row in table['rows']:
                        assert ' | '.join(json.dumps(value,ensure_ascii=False) for value in row) in rendered.stdout,(identity,row)
                        for value in row:special.update(tags(value))
                solution=folder/(identity+'-solution.json');created=run_local(script,folder,'new-solution',source,solution)
                assert created.returncode==0,(identity,created.stderr)
                envelope=json.loads(solution.read_bytes());assert canonical(envelope)==canonical({'version':detail['version'],'project_id':identity,'values':{}})
                assert solution.stat().st_size<16*1024 and source.read_bytes()==original
                # The actual output file is imported via the browser's local picker.
                check=card.locator('[data-experiment-check]')
                if check.get_attribute('open') is None:check.locator(':scope > summary').click()
                first=detail['fields'][0];control=card.locator(f'[data-experiment-value="{first["id"]}"]')
                if first['kind'] in ('token','boolean'):control.select_option('v0' if first['kind']=='token' else 'v1')
                elif first['kind']=='integer':control.fill(str(max(first['minimum'] if first['minimum'] is not None else -1000000,min(0,first['maximum'] if first['maximum'] is not None else 1000000))))
                else:control.fill('0'*64)
                prior=control.input_value();assert prior!=''
                card.locator('[data-experiment-artifact-open]').click();panel=card.locator('[data-experiment-artifact-panel]');expect(panel).to_be_visible()
                panel.locator('[data-experiment-artifact-file]').set_input_files(str(solution))
                expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text('Wczytano lokalny tekst')
                assert canonical(json.loads(panel.locator('[data-experiment-artifact-text]').input_value()))==canonical(envelope)
                expect(control).to_have_value(prior);expect(card.locator('[data-experiment-results]')).to_be_empty();assert not posts
                panel.locator('[data-experiment-artifact-validate]').click();expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text(f'Format poprawny: 0 z {len(detail["fields"])} pól')
                expect(control).to_have_value(prior);expect(card.locator('[data-experiment-results]')).to_be_empty();assert not posts
                panel.locator('[data-experiment-artifact-apply]').click();expect(panel).to_be_hidden();expect(card.locator('.xp-check-status')).to_contain_text('Import nie wysłał danych')
                assert all(x.input_value()=='' for x in card.locator('[data-experiment-value]').all());assert card.locator('[data-experiment-null]:checked').count()==0;expect(card.locator('[data-experiment-results]')).to_be_empty();assert not posts
                if i==0:
                    before=solution.read_bytes();again=run_local(script,folder,'new-solution',source,solution);assert again.returncode==2 and solution.read_bytes()==before
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,identity)
                if shots and (i==0 or 'newline_str' in {x for table in detail['sources'] for row in table['rows'] for v in row for x in tags(v)}):
                    # Scope image to the opened existing UI; never synthesize screenshot.
                    tools.screenshot(path=str(shots/f'{width}-{identity}-starter.png'),animations='disabled')
                tools.locator('summary').click()
                cases.append({'id':identity,'tables':len(detail['sources']),'source_bytes':len(original),'empty_solution_bytes':solution.stat().st_size,'real_manual_import':True,'no_result_or_reset_before_confirmation':True})
            assert {'zero_int','false','null','empty_str','newline_str'}<=special,special
            assert not posts and not outside and not errors,(posts,outside,errors)
            # This native browser-managed download is not necessarily a Page request event.
            # Its URL and saved bytes are asserted above, independently of the GET above.
            assert all(value==url+'/static/project_starter.py' for value in static_gets)
            assert not context.cookies() and page.evaluate('localStorage.length+sessionStorage.length')==0
            print(f'{width}px PASS 15 actual public GETs/downloads + 1 exact downloadable starter ({len(asset.body())} bytes); 30 local CLI operations + refusal to overwrite, actual manual import of each blank after prior draft, preview unchanged and explicit confirmation clears, no checks or foreign traffic, all 5 special types preserved',flush=True)
            return {'width':width,'source_special_types':sorted(special),'starter_bytes':len(asset.body()),'cases':cases}
    finally:context.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',help='Własna ścieżka; domyślnie Chromium Playwright.');ap.add_argument('--width',type=int,nargs='+',default=[390,1440]);ap.add_argument('--out',type=Path);ap.add_argument('--shots',type=Path);opts=ap.parse_args()
    if opts.shots:opts.shots.mkdir(parents=True,exist_ok=True)
    if opts.out:opts.out.parent.mkdir(parents=True,exist_ok=True)
    samples=[]
    with local_server() as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=opts.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for width in opts.width:
                sample=run(browser,url,width,opts.shots);samples.append(sample)
                if opts.out:opts.out.write_text(json.dumps(samples,ensure_ascii=False,indent=2),encoding='utf-8')
        finally:browser.close()
