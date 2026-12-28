"""Browser QA of visual development map and actual API evidence. Synthetic inputs only."""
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
from urllib.parse import urlsplit,parse_qs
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
    def assert_map(report):
        suggestions=report['suggestions'];visual=workspace.locator('.development-map')
        coverage=workspace.locator('.development-coverage')
        expect(coverage).to_have_attribute('aria-label','Wykonane próby, nie punktacja')
        expect(coverage.locator('.development-coverage-number')).to_contain_text(f"{report['attempted']} / {report['total_samples']}")
        width=coverage.locator('.development-coverage-track i').evaluate('(node)=>parseFloat(node.style.width)')
        assert abs(width-100*report['attempted']/report['total_samples'])<.01
        if not suggestions:
            expect(visual).to_have_count(0)
            return
        expect(visual).to_be_visible()
        grouped={}
        for item in suggestions:grouped.setdefault(item['skill_id'],[]).append(item)
        routes=visual.locator('.dm-route');expect(routes).to_have_count(len(grouped))
        assert set(routes.evaluate_all('(nodes)=>nodes.map(n=>n.dataset.mapSkill)'))==set(grouped)
        for skill,items in grouped.items():
            route=visual.locator(f'.dm-route[data-map-skill="{skill}"]');evidence=route.locator('.dm-evidence')
            first=items[0];expected={'correct':first['correct'],'incorrect':first['attempted']-first['correct'],'unattempted':first['total']-first['attempted']}
            expect(route).to_contain_text(first['skill_label'])
            expect(route).to_have_attribute('data-map-category',first['category'])
            label={'strength':'Komplet trafnych prób','develop':'Do rozwoju','explore':'Do poznania'}[first['category']]
            expect(route.locator('.dm-direction-copy small')).to_be_visible();expect(route.locator('.dm-direction-copy small')).to_have_text(label)
            for kind,count in expected.items():
                expect(evidence).to_have_attribute('data-'+kind,str(count))
                fragment=evidence.locator('.dm-fragment--'+kind)
                expect(fragment).to_have_count(1 if count else 0)
                if count: assert float(fragment.evaluate('(node)=>getComputedStyle(node).flexGrow'))==count
            expect(evidence.locator('.dm-chart')).to_have_attribute('aria-label',f"Poprawne: {expected['correct']}; do powtórki: {expected['incorrect']}; bez odpowiedzi: {expected['unattempted']}")
            for css,kind,symbol in [('.dm-counter-good','correct','✓'),('.dm-counter-repeat','incorrect','×'),('.dm-counter-open','unattempted','○')]:
                expect(evidence.locator(css)).to_be_visible();expect(evidence.locator(css)).to_have_text(symbol+str(expected[kind]))
            buttons=route.locator('button[data-map-task-id]');expect(buttons).to_have_count(len(items))
            assert set(buttons.evaluate_all('(nodes)=>nodes.map(n=>n.dataset.mapTaskId)'))=={v['id'] for v in items}
            for item in items:
                node=route.locator(f'button[data-map-task-id="{item["id"]}"]')
                expect(node).to_have_attribute('data-development-focus',item['id'])
                expect(node).to_have_attribute('aria-pressed',str(item['id']==report['focus_id']).lower())
                expect(node).to_contain_text(item['title'])
        expect(visual.locator('button[data-map-task-id][aria-pressed=true]')).to_have_count(1)
        assert report['focus_id']==visual.locator('button[data-map-task-id][aria-pressed=true]').get_attribute('data-map-task-id')
        active_skill=next(item['skill_id'] for item in suggestions if item['id']==report['focus_id'])
        expect(visual.locator('.dm-route--active')).to_have_attribute('data-map-skill',active_skill)
        expect(visual.locator('.dm-branch--active [data-map-task-id]')).to_have_attribute('data-map-task-id',report['focus_id'])
        illustrations=workspace.locator('#development-path .development-step-scene')
        expect(illustrations).to_have_count(3)
        assert len(set(illustrations.evaluate_all('(nodes)=>nodes.map(n=>n.innerHTML)')))==3
    def development_action(locator,key=None,focus_id=None):
        with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/development') as request:
            if key:locator.focus();page.keyboard.press(key)
            else:locator.click()
        r=request.value;assert r.status==200,r.text();report=r.json()
        if focus_id is not None:assert parse_qs(urlsplit(r.url).query).get('focus_id')==[focus_id]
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
        else:expect(workspace.locator('.development-empty')).to_be_visible()
        assert_map(report)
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
        node=workspace.locator(f'button[data-map-task-id="{alternate}"]')
        chosen,_=development_action(node,key='Enter',focus_id=alternate)
        assert chosen['focus_id']==alternate and chosen['suggestions']==industry['suggestions']
        assert chosen['path']!=industry['path']
        expect(page.locator('#development-result-title')).to_be_focused()
        current=next(item for item in chosen['suggestions'] if item['id']==alternate)
        detail=workspace.locator('.development-focus')
        detail.get_by_text('Dlaczego ta propozycja?',exact=True).click()
        expect(detail.get_by_text(current['reason'],exact=True)).to_be_visible()
        expect(detail).to_contain_text(current['success'])
        selected=workspace.locator(f'button[data-map-task-id="{alternate}"]')
        posted=len(posts);selected.focus();page.keyboard.press('Space')
        expect(page.locator('#development-result-title')).to_be_focused();assert len(posts)==posted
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
        # Add a deliberately incorrect *real* diagnosis answer; the graph must
        # distinguish it from skipped items while retaining 4/4 precision evidence.
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        page.locator('[data-track="diagnosis"]').click()
        page.locator('[data-assessment=skip]:visible').click()  # self-description
        sample=next(v for v in SAMPLES.values() if v.skill=='diagnosis')
        expect(page.locator('#assessment [data-focus]')).to_have_text(sample.question)
        page.locator(f'#assessment input[name=answer][value="{(sample.answer+1)%3}"]').check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        expect(page.locator('[data-open-development]:visible')).to_be_visible()
        mixed,_=development_action(page.locator('[data-open-development]:visible').first)
        line=next(v for v in mixed['suggestions'] if v['id']=='line')
        quality=next(v for v in mixed['suggestions'] if v['id']=='quality')
        assert line['category']=='develop' and line['correct']==0 and line['attempted']==1
        assert quality['category']=='strength' and quality['correct']==quality['attempted']==4
        capture('mixed-development')
        snapshot=export();assert snapshot['entries']==final['entries'] and snapshot['history']==final['history']
        # Exercise the actual empty state using a legitimate exported plan whose
        # duration is an allowed one-minute preference, too short for every task.
        snapshot['profile']['minutes']=1
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic-empty-filter.json';f.write_text(json.dumps(snapshot,ensure_ascii=False),encoding='utf-8')
            page.locator('#import-file').set_input_files(f)
            expect(page.locator('#notice')).to_contain_text('Wczytano')
        empty,_=from_home();assert empty['suggestions']==[] and empty['path']==[] and empty['focus_id'] is None
        capture('empty-development');assert export()==snapshot
        assert not ctx.cookies() and page.evaluate('localStorage.length + sessionStorage.length')==0
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all('history' not in body for _,body in posts if isinstance(body,dict))
        print(f'{w}px: map groups and exact markers, neutral→filtered→keyboard alternate→1/4→4/4→wrong+full→empty; 3 steps, one voluntary plan entry and history preserved; safe retry/navigation; no overflow/errors/foreign requests',flush=True)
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
            for w in (390,768,1440):run_browser(browser,url,w,folder)
        finally:browser.close()
