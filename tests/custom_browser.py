"""Local, real-browser QA for custom-task board. Optional Playwright; synthetic data only."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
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
    errors=[]; foreign=[]; bad=[]; posts=[]; matches=[]
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    dialogs=[]
    def handle_dialog(dialog):dialogs.append((dialog.type,dialog.message));dialog.accept()
    page.on('dialog',handle_dialog)
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('request',lambda r: posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    workspace=page.locator('#custom-workspace')
    def capture(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        if folder:page.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=True)
    def export(button):
        with page.expect_download() as downloaded: button.click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def export_core():
        page.locator('#plan').click();return export(page.locator('#export-plan'))
    def export_board():
        expect(workspace).to_be_visible();return export(page.locator('#custom-export'))
    def action(fn, expect_match=True):
        if not expect_match: fn();return None
        with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/custom/match') as response: fn()
        r=response.value;assert r.status==200,r.text();data=r.json();matches.append((r.request.post_data_json,data));return data
    def tab(expect_match=True):
        data=action(page.locator('#custom-tab').click,expect_match);expect(workspace).to_be_visible();return data
    def row(id): return workspace.locator(f'.custom-task[data-custom-id="{id}"]')
    def options(id):
        menu=row(id).locator('.custom-row-operations')
        if menu.get_attribute('open') is None: menu.locator('summary').first.click()
    def verify(data,board):
        assert data['version']=='custom.v1';assert len(data['matches'])==len(board['tasks'])
        expect(workspace.locator('.custom-task')).to_have_count(len(board['tasks']))
        for status_value in ('available','planned','done'):
            expected=[m['id'] for m in data['matches'] if m['status']==status_value]
            actual=workspace.locator(f'.custom-column-{status_value} .custom-task').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.customId)')
            # Render order is checked after match arrives; pending render is not itself a result.
            if actual!=expected:
                page.wait_for_function('(args)=>Array.from(document.querySelectorAll(args[0])).map(n=>n.dataset.customId).join(",")===args[1]',arg=[f'.custom-column-{status_value} .custom-task',','.join(expected)])
        for task in board['tasks']:
            card=row(task['id']);m=next(m for m in data['matches'] if m['id']==task['id'])
            expect(card).to_be_visible();expect(card).to_have_attribute('data-status',task['status'])
            expect(card).to_contain_text(task['title'])
            expect(card).to_contain_text(task['description'],use_inner_text=False)
            expect(card).to_contain_text(task['success'])
            # UI selectors verified against actual final implementation before this test ships.
            expect(card).to_have_attribute('data-category',m['category'])
            expect(card).to_have_attribute('data-eligible','true' if m['eligible'] else 'false')
            badge=card.locator('.custom-eligible');expect(badge).to_be_visible()
            expect(badge).to_have_text('Zgodne z warunkami' if m['eligible'] else 'Poza warunkami',ignore_case=True)
            assert badge.evaluate('n=>{let b=n.getBoundingClientRect(),c=n.closest(".custom-task").getBoundingClientRect();return b.width>0&&b.height>0&&b.left>=c.left-1&&b.right<=c.right+1&&b.top>=c.top-1&&b.bottom<=c.bottom+1&&!(["fixed","absolute"].includes(getComputedStyle(n).position))}'), 'eligibility badge escapes its respective card'
            expect(card).to_contain_text(m['reason'])
            for block in m['blockers']:expect(card).to_contain_text(block)
            for skill in m['skills']:
                expect(card).to_contain_text(skill['label'])
                ev=card.locator(f'.custom-evidence[data-skill-id="{skill["id"]}"]')
                expect(ev).to_have_attribute('data-correct',str(skill['correct']))
                expect(ev).to_have_attribute('data-attempted',str(skill['attempted']))
                expect(ev).to_have_attribute('data-total',str(skill['total']))
                expect(ev).to_have_attribute('data-support',skill['support'])
                expect(ev.locator('.custom-evidence-dots > i')).to_have_count(skill['total'])
                expect(ev.locator('.custom-evidence-dots > i.good')).to_have_count(skill['correct'])
                expect(ev.locator('.custom-evidence-dots > i.review')).to_have_count(skill['attempted']-skill['correct'])
                expect(ev.locator('.custom-evidence-dots > i.unknown')).to_have_count(skill['total']-skill['attempted'])
        next_item=next((m for m in data['matches'] if m['eligible'] and m['status']=='available'),None)
        expect(workspace.locator('[data-custom-next=true]')).to_have_count(1 if next_item else 0)
        if next_item:
            expect(row(next_item['id']).locator('.custom-next')).to_have_text('Propozycja na teraz')
    def form(title,description,success,primary,second='',sector='all',minutes=25,onsite=False,topic=None):
        expect(page.locator('#custom-dialog')).to_be_visible()
        page.locator('#custom-title').fill(title);page.locator('#custom-description').fill(description);page.locator('#custom-success').fill(success)
        page.locator('#custom-skill').select_option(primary)
        if page.locator('.custom-editor-additional').count() and page.locator('.custom-editor-additional').get_attribute('open') is None: page.locator('.custom-editor-additional>summary').click()
        page.locator('#custom-secondary-1').select_option(second)
        page.locator('#custom-sector').select_option(sector);page.locator('#custom-minutes').fill(str(minutes));page.locator('#custom-onsite').set_checked(onsite)
        if topic:page.locator(f'[data-custom-topic="{topic}"]').click()
    def create(*a,**kw):
        page.locator('#custom-create').click();form(*a,**kw)
        if '<img' not in a[0]:capture('editor')
        data=action(page.locator('#custom-save').click);expect(page.locator('#custom-dialog')).to_be_hidden();return data
    def edit(id,fn):
        options(id);row(id).locator('[data-custom-edit]').click();expect(page.locator('#custom-dialog')).to_be_visible();fn()
        data=action(page.locator('#custom-save').click);expect(page.locator('#custom-dialog')).to_be_hidden();return data
    def status(id,s):
        options(id);return action(lambda:row(id).locator('[data-custom-status]').select_option(s))
    def import_board(board):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'custom-synthetic.json';f.write_text(json.dumps(board),encoding='utf-8')
            with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/custom/restore') as req:
                page.locator('#custom-import-file').set_input_files(f)
            return req.value
    def fill_domain(skill):
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click();page.locator(f'[data-track="{skill}"]').click()
        items=[s for s in SAMPLES.values() if s.skill==skill]
        for _ in range(len(items)+2):
            if page.locator('[data-action-save]:visible').count() or page.get_by_role('heading',name='Co pokazały próby?').is_visible(): break
            header=page.locator('#assessment [data-focus]');expect(header).to_be_visible();question=header.inner_text().strip()
            candidate=next((it for it in items if question==it.question),None)
            if candidate:
                page.locator(f'#assessment input[name=answer][value="{candidate.answer}"]').check();page.locator('[data-assessment=advance]:visible').click()
            elif page.locator('#assessment input[name=answer]:visible').count():page.locator('[data-assessment=skip]:visible').click()
            else:expect(page.locator('[data-action-save]')).to_be_visible();break
        expect(page.locator('[data-action-save]')).to_be_visible()
    try:
        page.goto(url,wait_until='networkidle');expect(page.locator('#custom-tab')).to_be_visible();capture('homepage')
        tab(False);capture('empty-custom')
        # Entering an empty workspace should not use the example person nor create a task.
        markup='<img src=x onerror=alert(1)>'
        data=create(markup,'Przykład syntetyczny: analiza odchyłek.','Tabela obejmuje 12 części.','precision','planning')
        board=export_board();assert set(board)=={'version','tasks'} and len(board['tasks'])==1
        id=board['tasks'][0]['id'];verify(data,board)
        assert data['matches'][0]['category']=='explore' and data['matches'][0]['eligible']
        req=matches[-1][0];assert not any(v is not None for v in req['profile']['skills'].values()),'example profile leaked into custom matching'
        assert not any(v is not None for v in req['answers']['samples'].values())
        assert not page.locator('img[src="x"]').count();capture('literal-title')
        data=edit(id,lambda:page.locator('#custom-title').fill('Pomiary kontrolne – własne ćwiczenie'));verify(data,export_board())
        # New second task has blocked constraint; retaining both tasks independent of eligibility.
        data=create('Próba stanowiskowa','Ułóż opis w syntetycznych warunkach.','Zapis obejmuje dwie obserwacje.','diagnosis',sector='energy',minutes=60,onsite=True,topic='data')
        board=export_board();assert len(board['tasks'])==2
        other=next(t['id'] for t in board['tasks'] if t['id']!=id);verify(data,board)
        other_match=next(m for m in data['matches'] if m['id']==other)
        assert not other_match['eligible'] and 'Wymaga pracy na miejscu' in other_match['blockers'] and 'Za mało dostępnego czasu' in other_match['blockers']
        capture('board-neutral')
        data=status(id,'planned');verify(data,export_board())  # only available task blocked: no next marker
        data=status(id,'available');verify(data,export_board())
        # Profile is explicitly edited in existing direction view, not by opening board.
        page.locator('#development-tab').click()
        if not page.locator('#development-sector').is_visible():page.locator('#development-filter-toggle').click()
        page.locator('#development-sector').select_option('energy');page.locator('#development-minutes').select_option('60');page.locator('#development-onsite').set_checked(True)
        page.locator('[data-development-topic="data"]').click();page.locator('#development-apply').click()
        expect(page.locator('.development-focus')).to_be_visible()
        data=tab();board=export_board();verify(data,board)
        assert all(m['eligible'] for m in data['matches']) and data['matches'][0]['id']==other
        capture('board-preferences')
        assert export_core()['history']['attempts']==[]
        # Observed evidence from actual work samples. History intentionally saved once.
        fill_domain('precision');page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        base=export_core();assert len(base['history']['attempts'])==1 and not base['entries']
        data=tab();board=export_board();verify(data,board)
        first=next(m for m in data['matches'] if m['id']==id)
        assert first['category']=='develop' and first['skills'][0]['support']=='supported' and first['skills'][1]['support']=='missing'
        assert data['matches'][0]['id']==id,'new observed evidence should reorder the eligible tasks'
        capture('board-mixed-evidence')
        # Remove second requirement explicitly: same observed evidence now supports all task requirements.
        data=edit(id,lambda:page.locator('#custom-secondary-1').select_option(''))
        board=export_board();verify(data,board);first=next(m for m in data['matches'] if m['id']==id)
        assert first['category']=='strength' and first['skills'][0]['correct']==first['skills'][0]['total']
        data=edit(id,lambda:page.locator('#custom-title').fill('Kontrola wymiarów – własne ćwiczenie'))
        board=export_board();verify(data,board);assert next(t for t in board['tasks'] if t['id']==id)['title']=='Kontrola wymiarów – własne ćwiczenie'
        capture('board-strength')
        expect(page.locator('#custom-method')).to_be_visible();page.locator('#custom-method summary').click();expect(page.locator('#custom-method-note')).to_be_visible();expect(page.locator('#custom-method-note')).to_have_text(data['note']);page.locator('#custom-method summary').click()
        options(id);row(id).locator('.custom-why summary').press('Enter');expect(row(id).locator('.custom-why p').first).to_be_visible()
        row(id).locator('.custom-task-details summary').click();expect(row(id).locator('.custom-task-details p').nth(1)).to_contain_text('Tabela obejmuje 12 części.');expect(row(id).locator('.custom-task-details p').nth(1)).to_be_visible()
        capture('board-explanation');assert export_board()==board
        initial=deepcopy(board)
        for s in ('planned','done','available','planned'):
            data=status(id,s);board=export_board();verify(data,board);assert len(board['tasks'])==2
            m=next(m for m in data['matches'] if m['id']==id);assert m['status']==s and m['category']=='strength'
            assert {k:v for k,v in next(t for t in board['tasks'] if t['id']==id).items() if k!='status'}=={k:v for k,v in next(t for t in initial['tasks'] if t['id']==id).items() if k!='status'}
        data=status(other,'done');verify(data,export_board()) # no available task
        data=status(other,'available');verify(data,export_board())
        capture('board-planned');assert export_core()==base
        # Failed matching must show a recoverable status, leave the local board intact, and not auto-create a task.
        tab();board=export_board();pattern='**/api/custom/match';failures=[]
        def fail(route):failures.append(route.request.url);route.abort('failed')
        page.route(pattern,fail);page.locator('#custom-refresh').click()
        expect(page.locator('#custom-match-status')).to_contain_text('Nie udało się')
        page.unroute(pattern,fail);assert len(failures)==1 and export_board()==board
        data=action(page.locator('#custom-refresh').click);verify(data,board)
        assert export_core()==base
        # All personal history and built-in plan isolated from board changes.
        tab();board=export_board();literal_board=deepcopy(board)
        literal_task=next(t for t in literal_board['tasks'] if t['id']==id);literal_task.update(title=markup,description=markup,success=markup,minutes=1)
        r=import_board(literal_board);assert r.status==200 and r.request.post_data_json==literal_board
        expect(row(id)).to_contain_text(markup);assert not page.locator('img[src="x"]').count()
        assert export_board()==literal_board;capture('imported-text')
        invalid=deepcopy(literal_board);invalid['tasks'][0]['id']='QA-private-invalid-identifier'
        # Validate mistaken ordinary plan import locally, before exposing history/profile to server.
        for invalid_board in (invalid,base):
            prev=len(posts)
            with tempfile.TemporaryDirectory() as tmp:
                f=Path(tmp)/'wrong.json';f.write_text(json.dumps(invalid_board),encoding='utf-8')
                page.locator('#custom-import-file').set_input_files(f)
                expect(page.locator('#custom-operation-status')).to_contain_text('bez zmian')
                page.wait_for_timeout(100)
            assert len(posts)==prev,'wrong board/ordinary plan was sent to API'
            assert export_board()==literal_board
        assert export_core()==base
        # Reverse mix-up is also local: a board sent to legacy plan import is not a plan.
        prev=len(posts)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'wrong-plan.json';f.write_text(json.dumps(literal_board),encoding='utf-8')
            page.locator('#import-file').set_input_files(f)
            expect(page.locator('#notice')).to_contain_text('To plik własnych zadań');page.wait_for_timeout(100)
        assert not any(path in ('/api/plan/restore','/api/plan/restore-v3') for path,_ in posts[prev:]);assert export_core()==base
        # A stale matching response from before leaving the board must not mutate it or other views.
        held=[]
        def hold(route):held.append(route)
        pattern='**/api/custom/match';page.route(pattern,hold);tab(False)
        page.wait_for_timeout(200);assert held,'expected custom matching on enter'
        page.locator('#plan').click();expect(workspace).to_be_hidden()
        for route in held:
            try:route.continue_()
            except Exception:pass
        page.unroute(pattern,hold);page.wait_for_timeout(200);expect(page.locator('#myplan')).to_be_visible();assert export_core()==base
        # Import being validated must be discarded on leaving workspace, even if server eventually answers.
        tab();pattern='**/api/custom/restore';held=[];page.route(pattern,hold)
        changed_board=deepcopy(literal_board);changed_board['tasks'][0]['title']='NIE importuj po nawigacji'
        before_dialogs=len(dialogs)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'stale.json';f.write_text(json.dumps(changed_board),encoding='utf-8')
            page.locator('#custom-import-file').set_input_files(f);page.wait_for_timeout(200);assert held,'expected restore pending'
            page.locator('#plan').click();expect(workspace).to_be_hidden()
            for route in held:
                try:route.continue_()
                except Exception:pass
            page.unroute(pattern,hold);page.wait_for_timeout(200)
        # The single decision is now made before transmitting free text.
        # Navigation while the HTTP reply is held must not ask again or apply it.
        assert len(dialogs)==before_dialogs+1 and 'Wysłać' in dialogs[-1][1];assert export_core()==base
        tab();assert export_board()==literal_board
        # Delete, then restore exact copy and reenter via logo; no duplicate tasks or global mutation.
        tab();options(other);action(row(other).locator('[data-custom-delete]').click);after_delete=export_board()
        assert {t['id'] for t in after_delete['tasks']}=={id}
        r=import_board(literal_board);assert r.status==200;expect(workspace.locator('.custom-task')).to_have_count(2)
        assert export_board()==literal_board
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click();expect(workspace).to_be_hidden();tab();assert export_board()==literal_board
        assert export_core()==base
        # Independent clear removes board only. Restore before testing global clear.
        tab();page.locator('#custom-clear-board').click();expect(workspace.locator('.custom-task')).to_have_count(0)
        assert export_core()==base
        tab(False);r=import_board(literal_board);assert r.status==200;expect(workspace.locator('.custom-task')).to_have_count(2)
        # Explicit global clear deletes board and old plan/history alike.
        page.locator('#clear').click();page.locator('#custom-tab').click();expect(workspace).to_be_visible()
        expect(workspace.locator('.custom-task')).to_have_count(0)
        assert export_board()=={'version':1,'tasks':[]}
        cleared=export_core();assert not cleared['entries'] and not cleared['history']['attempts'] and cleared['assessment_draft'] is None and not cleared['detached_drafts']
        assert not ctx.cookies() and page.evaluate('localStorage.length + sessionStorage.length')==0
        assert not errors,errors;assert not foreign,foreign;assert all(typ=='confirm' for typ,_ in dialogs),dialogs
        assert not bad,bad
        for path,body in posts:
            if isinstance(body,dict):
                assert 'history' not in body,(path,body)
                if path=='/api/custom/match':
                    assert set(body)=={'profile','answers','board','bank_version','method_version'}
                    assert body['board']['version']=='custom.requirements.v1'
                    assert all(set(task)=={'id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'} for task in body['board']['tasks'])
                    from assessment import BANK_VERSION,METHOD_VERSION
                    assert (body['bank_version'],body['method_version'])==(BANK_VERSION,METHOD_VERSION)
                if path=='/api/custom/restore':assert set(body)=={'version','tasks'}
                if path not in ('/api/custom/match','/api/custom/restore'):assert 'board' not in body and 'tasks' not in body
        print(f'{w}px: created 2 actual tasks → 4/4 precision + missing secondary → remove secondary strength → planned/done/revert → separate board restore literal markup → invalid restore rollback → delete → restore → navigation race → clear; no global history/plan changes, no overflow/errors/foreign requests',flush=True)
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
