"""Local browser QA of actual development suggestions. Optional Playwright, synthetic inputs only."""
import argparse
from contextlib import contextmanager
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
from playwright.sync_api import sync_playwright,expect


@contextmanager
def serve(root):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    with subprocess.Popen([sys.executable,'-B','-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=root) as process:
        try:
            for i in range(100):
                if process.poll() is not None: raise RuntimeError('server exited')
                try:
                    with urlopen(f'{url}/api/health',timeout=1) as r:
                        if r.status==200: break
                except (URLError,TimeoutError):time.sleep(.1)
            else:raise RuntimeError('server unavailable')
            yield url
        finally:process.terminate()


def run_browser(browser,url,w,folder):
    from assessment_catalog import SAMPLES
    errors=[]; foreign=[]; bad=[]; posts=[]
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('request',lambda r: posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    workspace=page.locator('#development-workspace')
    def capture(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        if folder:page.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=True)
    def export():
        page.locator('#plan').click()
        with page.expect_download() as downloaded: page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def development_action(locator):
        with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/development') as request:
            locator.click()
        r=request.value;assert r.status==200,r.text();report=r.json()
        expect(workspace).to_be_visible()
        suggestions=report['suggestions']
        if suggestions:
            expect(workspace.locator('.development-focus')).to_be_visible()
            expect(workspace.locator('#development-path .development-step')).to_have_count(3)
            focus=next(s for s in suggestions if s['id']==report['focus_id'])
            expect(workspace.locator('.development-focus')).to_contain_text(focus['title'])
            expect(workspace.locator('.development-focus')).to_contain_text(focus['category_label'])
            for item in suggestions:
                card=workspace.locator(f'[data-direction-id="{item["id"]}"]')
                expect(card).to_have_attribute('data-category',item['category'])
                expect(card).to_contain_text(item['title'])
            for step in report['path']:
                expect(workspace.locator('#development-path')).to_contain_text(step['title'])
                expect(workspace.locator('#development-path')).to_contain_text(step['action'])
            assert all(step['task_id']==report['focus_id'] for step in report['path'])
        return report,r.request.post_data_json
    def from_home():
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        return development_action(page.locator('[data-open-development]:visible').first)
    def ensure_filter_open():
        if not page.locator('#development-sector').is_visible(): page.locator('#development-filter-toggle').click()
        expect(page.locator('#development-sector')).to_be_visible()
    def apply_filters(sector,minutes,onsite=False):
        ensure_filter_open()
        page.locator('#development-sector').select_option(sector)
        page.locator('#development-minutes').select_option(str(minutes))
        page.locator('#development-onsite').set_checked(onsite)
        return development_action(page.locator('#development-apply'))
    def fill_domain(skill):
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        page.locator(f'[data-track="{skill}"]').click()
        items=[s for s in SAMPLES.values() if s.skill==skill]
        # Resume may start at last unanswered step or start of track. Match the actual visible question.
        for _ in range(len(items)+2):
            if page.locator('[data-action-save]:visible').count() or page.get_by_role('heading',name='Co pokazały próby?').is_visible(): break
            header=page.locator('#assessment [data-focus]');expect(header).to_be_visible();question=header.inner_text().strip()
            candidate=next((it for it in items if question==it.question),None)
            if candidate:
                page.locator(f'#assessment input[name=answer][value="{candidate.answer}"]').check()
                page.locator('[data-assessment=advance]:visible').click()
            elif page.locator('#assessment input[name=answer]:visible').count():
                page.locator('[data-assessment=skip]:visible').click()
            else:
                expect(page.locator('[data-action-save]')).to_be_visible();break
        expect(page.locator('[data-action-save]')).to_be_visible()
    try:
        page.goto(url,wait_until='networkidle')
        expect(page.locator('[data-open-development]:visible').first).to_be_visible();capture('homepage')
        neutral,body=development_action(page.locator('[data-open-development]:visible').first)
        assert neutral['attempted']==0 and neutral['suggestions'] and all(s['category']=='explore' for s in neutral['suggestions'])
        assert not any(v is not None for v in body['answers']['samples'].values())
        assert not any(v is not None for v in body['profile']['skills'].values()),'demonstration profile accidentally used'
        capture('neutral-development')
        # Voluntary self-description on its own does not fabricate a strength.
        ensure_filter_open()
        page.locator('#development-self-report summary').click()
        page.locator('#development-skill-analysis').select_option('3')
        declared,_=development_action(page.locator('#development-apply'))
        assert declared['attempted']==0 and all(s['category']=='explore' for s in declared['suggestions'])
        filtered,_=apply_filters('support',15,False)
        assert [x['id'] for x in filtered['suggestions']]==['stock'],filtered
        capture('filtered-development')
        industry,_=apply_filters('industry',60,False)
        assert {'line','quality'}.issubset({x['id'] for x in industry['suggestions']})
        before_choice=export();assert not before_choice['entries'] and not before_choice['history']['attempts']
        industry,_=from_home();alternate=next(s['id'] for s in industry['suggestions'] if s['id']!=industry['focus_id'])
        chosen,_=development_action(page.locator(f'[data-development-focus="{alternate}"]:visible').first)
        assert chosen['focus_id']==alternate and chosen['suggestions']==industry['suggestions']
        assert chosen['path']!=industry['path']
        capture('alternative-path')
        assert export()==before_choice,'switching direction created an assignment'
        # Fail only the next alternate request in this temporary app; retry must
        # preserve the explicitly selected direction, rather than silently choose default.
        default,_=from_home();alt_id=next(x['id'] for x in default['suggestions'] if x['id']!=default['focus_id'])
        pattern='**/api/development?focus_id='+alt_id;failed=[]
        def fail(route):failed.append(route.request.url);route.abort('failed')
        page.route(pattern,fail)
        page.locator(f'[data-development-focus="{alt_id}"]:visible').first.click()
        expect(page.locator('#development-retry')).to_be_visible();page.unroute(pattern,fail)
        assert len(failed)==1
        retried,_=development_action(page.locator('#development-retry'));assert retried['focus_id']==alt_id
        # Hold a different alternate request and navigate away; an old response must not reopen it or alter plan.
        stale_id=next(x['id'] for x in retried['suggestions'] if x['id']!=retried['focus_id'])
        held=[];pattern='**/api/development?focus_id='+stale_id
        def hold(route):held.append(route)
        page.route(pattern,hold);page.locator(f'[data-development-focus="{stale_id}"]:visible').first.click()
        page.wait_for_timeout(150);assert held
        page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible()
        for route in held:
            try:route.continue_()
            except Exception:pass
        page.unroute(pattern,hold);page.wait_for_timeout(150);expect(workspace).to_be_hidden()
        assert export()==before_choice

        # First correct real work sample yields partial evidence, not an affirmed strength.
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        page.get_by_role('radio',name='C',exact=True).check();page.get_by_role('button',name='Podsumuj teraz').click()
        expect(page.locator('[data-action-save]')).to_be_visible()
        partial,_=development_action(page.locator('[data-open-development]:visible').first)
        quality=next(item for item in partial['suggestions'] if item['id']=='quality')
        assert quality['category']=='develop' and quality['attempted']==quality['correct']==1 and quality['total']==4
        capture('partial-development')

        # Complete all precision cases via visible radio/next controls; evidence now complete.
        fill_domain('precision')
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        base=export();assert len(base['history']['attempts'])==1 and not base['entries']
        result,_=from_home()
        chosen=next(x for x in result['suggestions'] if x['id']=='quality')
        assert chosen['category']=='strength' and chosen['correct']==chosen['total']==chosen['attempted']==4
        assert result['focus_id']=='quality' and result['attempted']==4
        capture('strength-development')
        # Guided path reveals one exact server step at a time; the complete
        # instruction remains available. Local browsing cannot save or refetch.
        posted = len(posts)
        expect(workspace.locator('#development-stage-prev')).to_be_disabled()
        for step,record in zip(result['path'],workspace.locator('#development-path .development-step').all(),strict=True):
            record.locator('[data-development-stage]').click()
            panel=workspace.locator('#development-stage-panel')
            expect(panel).to_have_attribute('data-number',str(step['number']))
            expect(panel).to_have_attribute('data-task-id',step['task_id'])
            expect(panel.locator('.development-stage-action')).to_have_text(step['action'])
            expect(panel.locator('.development-stage-success')).to_have_text(step['success'])
            expect(record.locator('[data-development-stage]')).to_have_attribute('aria-selected','true')
        expect(workspace.locator('#development-stage-next')).to_be_disabled()
        workspace.locator('[data-development-stage="3"]').focus();page.keyboard.press('Home')
        expect(workspace.locator('#development-stage-panel')).to_have_attribute('data-number','1')
        workspace.locator('#development-stage-next').click()
        expect(workspace.locator('#development-stage-panel')).to_have_attribute('data-number','2')
        workspace.locator('#development-stage-prev').click()
        expect(workspace.locator('#development-stage-panel')).to_have_attribute('data-number','1')
        workspace.locator('#development-all-stages summary').click()
        for step,record in zip(result['path'],workspace.locator('#development-all-stages .development-full-step').all(),strict=True):
            expect(record.locator('.development-full-action')).to_have_text(step['action'])
            expect(record.locator('.development-full-success')).to_have_text(step['success'])
            expect(record.locator('.development-full-success')).to_be_visible()
        assert len(posts)==posted,'stage viewing unexpectedly called the API'
        capture('strength-with-success')
        assert export()==base,'preview changed active assessment/plan/history'
        result,_=from_home()
        page.locator('[data-development-add="quality"]:visible').first.click()
        expect(page.locator('#myplan')).to_be_visible();expect(page.locator('#count')).to_have_text('1')
        final=export();assert set(final['entries'])=={'quality'} and final['entries']['quality']['duty'] is True
        assert {k:v for k,v in final.items() if k!='entries'}=={k:v for k,v in base.items() if k!='entries'}
        result,_=from_home()
        page.locator('[data-development-add="quality"]:visible').first.click()
        expect(page.locator('#count')).to_have_text('1');assert export()==final
        capture('plan')
        assert not ctx.cookies() and page.evaluate('localStorage.length + sessionStorage.length')==0
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all('history' not in body for _,body in posts if isinstance(body,dict))
        print(f'{w}px: neutral/self-report→filter→alternate path→1/4 partial→4/4 strength→concrete 3-step path→voluntary plan (idempotent), history unchanged, focused retry and navigation race safe; no overflow/errors/foreign requests',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout',type=Path,default=Path.cwd())
    parser.add_argument('--chromium')
    parser.add_argument('--screenshots',type=Path)
    args=parser.parse_args();repo=args.checkout.resolve();folder=args.screenshots.resolve() if args.screenshots else None
    if folder:folder.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(repo))
    with serve(repo) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in (390,1440):run_browser(browser,url,w,folder)
        finally:browser.close()
