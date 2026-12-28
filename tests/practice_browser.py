"""Local E2E of laboratory (optional Playwright). Run from checkout: python tests/practice_browser.py."""
from contextlib import contextmanager
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from urllib.parse import urlsplit
from urllib.error import URLError
from playwright.sync_api import sync_playwright, expect


@contextmanager
def serve(root):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    with subprocess.Popen([sys.executable,'-B','-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=root) as process:
        try:
            for _ in range(100):
                if process.poll() is not None: raise RuntimeError('server exited')
                try:
                    with urlopen(f'{url}/api/health',timeout=1) as r:
                        if r.status==200: break
                except (URLError,TimeoutError): time.sleep(.1)
            else: raise RuntimeError('server unavailable')
            yield url
        finally: process.terminate()


def run_browser(browser,url,w,folder):
    errors=[]; foreign=[]; bad=[]; posts=[]
    context=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},accept_downloads=True,locale='pl-PL')
    page=context.new_page();page.set_default_timeout(12000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('request',lambda r: posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    def layout(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        if folder and (w==1440 or name in ('intro','homepage','feedback')):
            page.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=True)
    def export():
        page.locator('#plan').click()
        with page.expect_download() as downloaded: page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def open_lab():
        page.locator('#lab').click();expect(page.locator('#lab-workspace')).to_be_visible();expect(page.locator('#practice-focus')).to_be_visible()
    def select_exercise(item):
        select=page.locator('#practice-select')
        if select.is_visible(): select.select_option(item['id'])
        else: page.locator(f'[data-practice-id="{item["id"]}"]').click()
        expect(page.locator('#practice-focus')).to_have_text(item['title'])
    def select_variant(i):
        page.locator('#practice-variant').select_option(str(i));expect(page.locator('#practice-variant')).to_have_value(str(i))
    diagram_skills={'diagnosis','precision','planning','systems','handover'}
    def data_view(item,body,choice=None,capture=False):
        table=page.locator('#practice-data-table')
        if item['skill'] not in diagram_skills:
            assert page.locator('[data-practice-view]').count()==0
            return
        diagram=page.locator('#practice-data-diagram')
        to_diagram=page.locator('[data-practice-view="diagram"]')
        to_table=page.locator('[data-practice-view="table"]')
        if capture:
            expect(diagram).to_be_visible();expect(table).to_be_hidden() # default on newly loaded variant
        to_table.click();expect(table).to_be_visible();expect(diagram).to_be_hidden()
        rows=table.locator('tbody tr')
        assert [r.locator('td').all_text_contents() for r in rows.all()]==body['rows']
        to_diagram.click();expect(diagram).to_be_visible();expect(table).to_be_hidden()
        expect(to_diagram).to_have_attribute('aria-pressed','true')
        expect(to_table).to_have_attribute('aria-pressed','false')
        if choice is not None: expect(choice).to_be_checked()
        # Visible source labels/units and numbers are an aid, not the answer key.
        text=diagram.inner_text()
        assert len(text.strip())>10,(item['id'],body['variant'])
        if item['skill']=='handover':
            cards=diagram.locator('.handover-record')
            assert [r.locator('[data-field]').all_text_contents() for r in cards.all()]==body['rows']
        else:
            names=diagram.locator('.source-row-name b').all_text_contents()
            assert names==[row[0] for row in body['rows']],(names,body['rows'])
        if item['skill']=='planning':
            clock=lambda t:int(t[:2])*60+int(t[3:])
            ranges=[(clock(row[1]),clock(row[2])) for row in body['rows']]
            lo=min(a for a,b in ranges);hi=max(b for a,b in ranges)
            visual=diagram.locator('.time-track i').evaluate_all('(nodes)=>nodes.map(n=>[parseFloat(n.style.left),parseFloat(n.style.width)])')
            for (start,stop),(left,width) in zip(ranges,visual,strict=True):
                assert abs(left-(start-lo)/(hi-lo)*100)<.01
                assert abs(width-(stop-start)/(hi-lo)*100)<.01
            assert all(row[1] in text and row[2] in text for row in body['rows'])
        elif item['skill']!='handover':
            indexes={'diagnosis':[1,2,3],'precision':[2,3],'systems':[1,2]}[item['skill']]
            values=[int(row[i]) for row in body['rows'] for i in indexes];maximum=max(1,*values)
            assert diagram.locator('.source-track b').all_text_contents()==list(map(str,values))
            widths=diagram.locator('.source-bar').evaluate_all('(nodes)=>nodes.map(n=>parseFloat(n.style.width))')
            for value,width in zip(values,widths,strict=True): assert abs(width-100*value/maximum)<.01
            if item['skill']=='precision': assert all(row[1] in text for row in body['rows'])
        if capture: layout('diagram-'+item['skill'])
        to_table.click();expect(table).to_be_visible();expect(diagram).to_be_hidden()
        if choice is not None: expect(choice).to_be_checked()
        expect(to_table).to_have_attribute('aria-pressed','true')
    def answer(item,i,wrong=False):
        link=f'{url}/api/practice/{item["id"]}'
        body=context.request.get(link,params={'variant':i}).json()
        # Reference the public teaching feedback via a separate request API (not page state or mocked data).
        reference=context.request.post(link+'/check',data={'variant':i,'choice':0,'version':body['version']}).json()
        correct=reference['correct_choice'];choice=(correct+1)%len(body['choices']) if wrong else correct
        # Wait until this challenge's content has actually loaded before interacting.
        expect(page.get_by_text(body['question'],exact=True)).to_be_visible()
        full=page.locator('details.lab-full-context')
        if full.count():
            expect(full.locator('p')).to_be_hidden()
            full.locator('summary').click();expect(full.locator('p')).to_be_visible()
            expect(full.locator('p')).to_have_text(body['scenario'])
            full.locator('summary').click();expect(full.locator('p')).to_be_hidden()
        else:
            expect(page.locator('.practice-context > p')).to_have_text(body['scenario'])
        choice_input=page.locator(f'input[name=practice-choice][value="{choice}"]')
        expect(choice_input).to_be_visible();choice_input.check()
        data_view(item,body,choice_input,capture=i==0 and wrong)
        page.locator('#practice-check').click()
        expect(page.locator('#practice-feedback')).to_contain_text(reference['explanation'])
        expect(page.locator('#practice-feedback')).to_contain_text('Wróć do rozwiązania' if wrong else 'Trafna odpowiedź')
        expect(choice_input).to_be_disabled()  # selected answer frozen until deliberate retry/variant
        if item['skill'] in diagram_skills:
            data_view(item,body,choice_input)
            expect(page.locator('#practice-feedback')).to_contain_text(reference['explanation'])
            expect(choice_input).to_be_disabled()
        sent=posts[-1];assert sent[0]==f'/api/practice/{item["id"]}/check' and sent[1]=={'variant':i,'choice':choice,'version':body['version']},sent
        if wrong: assert correct!=choice
        return body,reference
    try:
        page.goto(url+'/?practice-edition=1',wait_until='networkidle')
        expect(page.locator('[data-assessment=begin]:visible')).to_be_visible()
        layout('homepage')
        # Start with a real nonempty plan and saved personal history. Lab must leave it untouched.
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        page.get_by_role('radio',name='C',exact=True).check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        page.locator('[data-assign]:visible').first.click()
        baseline=export();assert len(baseline['entries'])==len(baseline['history']['attempts'])==1
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        expect(page.locator('#count')).to_have_text('1')
        # Dedicated entry link from illustrated Pracownia and its navigation counterpart.
        page.locator('[data-open-lab]:visible').first.click()
        expect(page.locator('#lab-workspace')).to_be_visible()
        expect(page.locator('#practice-focus')).to_be_visible()
        layout('intro')
        bank=context.request.get(url+'/api/practice').json();assert len(bank['exercises'])==5
        first_lab_post=len(posts)
        for index,item in enumerate(bank['exercises']):
            select_exercise(item);select_variant(0)
            details=context.request.get(url+'/api/practice/'+item['id'],params={'variant':0}).json()
            expect(page.get_by_text(details['question'],exact=True)).to_be_visible()
            layout('challenge-'+item['skill'])
            answer(item,0,wrong=True)
            if index==0:
                layout('feedback-wrong')
                page.locator('#practice-repeat').click()
                expect(page.locator('#practice-check')).to_be_disabled()
                expect(page.locator('#practice-feedback')).to_be_empty()
                answer(item,0,wrong=False)
            select_variant(1)
            answer(item,1,wrong=False)
            if index==0: layout('feedback')
            page.locator('[data-practice-next]').click()
            expect(page.locator('#practice-variant')).to_have_value(str(item['variants']-1))
            details=context.request.get(url+'/api/practice/'+item['id'],params={'variant':item['variants']-1}).json()
            expect(page.get_by_text(details['question'],exact=True)).to_be_visible()
            assert page.locator('#practice-check').is_disabled(), 'stale choice'
            answer(item,item['variants']-1,wrong=False)
            page.locator('[data-practice-prev]').click()
            expect(page.locator('#practice-variant')).to_have_value(str(item['variants']-2))
        assert all(path.startswith('/api/practice/') for path,_ in posts[first_lab_post:]),posts[first_lab_post:]
        # Normal navigation and logo stay in RAM.
        assert export()==baseline,'practice changed personal plan/history'
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        expect(page.locator('#count')).to_have_text('1')
        open_lab();assert not context.cookies()
        # Fault injection targets only LOCAL temporary application: fail the next GET,
        # ensure module retains a retry action, and allow the same real endpoint to recover.
        first=bank['exercises'][0];last=bank['exercises'][-1]
        if first['id']==last['id']: raise AssertionError('distinct practice modules required')
        select_exercise(last)
        last_details=context.request.get(url+'/api/practice/'+last['id'],params={'variant':0}).json()
        select_variant(0);expect(page.get_by_text(last_details['question'],exact=True)).to_be_visible()
        failed=[]
        target=f'**/api/practice/{first["id"]}?*'
        def fail_first(route):
            failed.append(route.request.url);route.abort('failed')
        page.route(target,fail_first)
        select_exercise(first)
        expect(page.locator('#practice-retry')).to_be_visible()
        assert len(failed)==1
        page.unroute(target,fail_first)
        page.locator('#practice-retry').click()
        first_details=context.request.get(url+'/api/practice/'+first['id'],params={'variant':0}).json()
        expect(page.get_by_text(first_details['question'],exact=True)).to_be_visible()
        layout('recovered')
        # A failed check must preserve the radio and expose retry (not clear work).
        check_target=f'**/api/practice/{first["id"]}/check'
        check_failed=[]
        def fail_check(route):
            check_failed.append(route.request.url);route.abort('failed')
        page.route(check_target,fail_check)
        page.locator('input[name=practice-choice]').first.check();page.locator('#practice-check').click()
        expect(page.locator('#practice-retry')).to_be_visible();expect(page.locator('input[name=practice-choice]').first).to_be_checked()
        assert len(check_failed)==1
        page.unroute(check_target,fail_check);page.locator('#practice-retry').click()
        feedback=context.request.post(url+'/api/practice/'+first['id']+'/check',data={'variant':0,'choice':0,'version':bank['version']}).json()
        expect(page.locator('#practice-feedback')).to_contain_text(feedback['explanation'])
        # Route interception pauses a genuine outgoing request. Leave the module,
        # verify plan stays active, then allow its old request to resume if not aborted.
        held=[]
        delayed=f'**/api/practice/{last["id"]}?*'
        def pause_get(route): held.append(route)
        page.route(delayed,pause_get)
        select_exercise(last)
        page.wait_for_timeout(150)
        assert held,'test did not intercept challenge request'
        page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible()
        for route in held:
            try: route.continue_()
            except Exception: pass  # request was cancelled by navigation
        page.unroute(delayed,pause_get)
        page.wait_for_timeout(150);expect(page.locator('#lab-workspace')).to_be_hidden();expect(page.locator('#myplan')).to_be_visible()
        assert export()==baseline,'race changed personal plan/history'
        open_lab()
        expect(page.locator('#lab-workspace')).to_be_visible()
        # External backend updates can invalidate the loaded question bank. Simulate
        # the same documented 422 response only once, then require a fresh GET catalog.
        select_exercise(first);select_variant(0)
        expect(page.get_by_text(first_details['question'],exact=True)).to_be_visible()
        order=[]; stale=[]
        def record_order(request):
            if '/api/practice' in request.url: order.append((request.method,urlsplit(request.url).path))
        page.on('request',record_order)
        def stale_once(route):
            stale.append(route.request.url)
            route.fulfill(status=422,content_type='application/json',body=json.dumps({'detail':[{'loc':['body'],'type':'validation_error','msg':'Nieprawidłowe dane wejściowe.'}]}))
        page.route(check_target,stale_once)
        page.locator('input[name=practice-choice]').first.check();page.locator('#practice-check').click()
        expect(page.locator('#practice-retry')).to_be_visible();page.unroute(check_target,stale_once)
        assert len(stale)==1
        page.locator('#practice-retry').click()
        expect(page.get_by_text(first_details['question'],exact=True)).to_be_visible()
        assert ('GET','/api/practice') in order,order
        expect(page.locator('#practice-check')).to_be_disabled()
        # The global clear must drop personal + practice choice. A deliberate new
        # entry is an empty challenge, not old feedback; the personal export is empty.
        page.locator('input[name=practice-choice]').first.check();page.locator('#practice-check').click()
        expect(page.locator('#practice-feedback')).to_contain_text(feedback['explanation'])
        page.locator('#clear').click()
        open_lab();expect(page.locator('input[name=practice-choice]').first).to_be_visible()
        assert page.locator('input[name=practice-choice]:checked').count()==0
        expect(page.locator('#practice-feedback')).to_be_empty();expect(page.locator('#practice-check')).to_be_disabled()
        reset=export();assert not reset['entries'] and not reset['history']['attempts'] and not reset['samples']
        assert reset['assessment_draft'] is None and not reset['detached_drafts']
        # The single deliberate stale response is expected, all other requests green.
        assert bad==[(422,stale[0])],bad
        assert page.evaluate('localStorage.length + sessionStorage.length')==0
        assert not errors,errors
        assert not foreign,foreign
        assert all('history' not in body for _,body in posts if isinstance(body,dict))
        print(f'{w}px: 5 modules, 3 variants each, chart data/coordinates, wrong/correct feedback, plan+history unchanged, failed GET/POST recovery, stale 422 refresh, delayed navigation and global reset safe, no overflow/error/foreign traffic',flush=True)
        return {'width':w,'requests':len(posts),'errors':errors,'foreign':foreign,'expected_stale_response':bad}
    finally: context.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout',type=Path,default=Path.cwd(),help='Folder repozytorium (domyślnie bieżący).')
    parser.add_argument('--chromium',help='Opcjonalna ścieżka do lokalnego Chromium.')
    parser.add_argument('--screenshots',type=Path,help='Opcjonalny katalog na zrzuty i raport testu.')
    args=parser.parse_args();repo=args.checkout.resolve();folder=args.screenshots.resolve() if args.screenshots else None
    if folder: folder.mkdir(parents=True,exist_ok=True)
    with serve(repo) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try: results=[run_browser(browser,url,w,folder) for w in (390,1440)]
        finally: browser.close()
    if folder: (folder/'summary.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
