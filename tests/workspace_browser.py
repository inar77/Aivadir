"""Independent QA of populated Aivadir workspaces, synthetic data and real localhost only."""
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


def run_browser(browser,url,w,folder,baseline=False):
    errors=[]; foreign=[]; bad=[]; posts=[]; responses=[]; dialogs=[]
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    def dialog(d):dialogs.append((d.type,d.message));d.accept()
    page.on('dialog',dialog)
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('request',lambda r: posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    page.on('response',lambda r: responses.append(r) if r.request.method=='POST' and r.status==200 else None)
    def capture(name):
        page.evaluate('scrollTo(0,0)');page.mouse.move(0,0);page.wait_for_timeout(100)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        page.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=False,animations='disabled')
        page.screenshot(path=str(folder/f'{w}-{name}-full.png'),full_page=True,animations='disabled')
        if name.startswith('inspector-'):
            page.locator('#custom-inspector').evaluate('(n)=>n.scrollIntoView({block:"start"})');page.wait_for_timeout(80)
            page.screenshot(path=str(folder/f'{w}-{name}-detail.png'),full_page=False,animations='disabled')
    def export(button):
        with page.expect_download() as downloaded:button.click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def core():
        page.locator('#plan').click();return export(page.locator('#export-plan'))
    def board():
        page.locator('#custom-tab').click();expect(page.locator('#custom-workspace')).to_be_visible();return export(page.locator('#custom-export'))
    def action(fn,path='/api/custom/match'):
        with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==path) as response: fn()
        r=response.value;assert r.status==200,r.text();return r.json(),r.request.post_data_json
    def tab(id,visible):
        page.locator('#'+id).click();expect(page.locator(visible)).to_be_visible()
        expect(page.locator('#'+id)).to_have_attribute('aria-current','page')
    def home():
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click();expect(page.locator('#assessment')).to_be_visible()
    def create(title,primary,second='',minutes=25,onsite=False,status='available',sector='all',topic=None):
        page.locator('#custom-create').click();expect(page.locator('#custom-dialog')).to_be_visible()
        page.locator('#custom-title').fill(title);page.locator('#custom-description').fill(f'Przykład szkoleniowy: {title}. Sprawdź trzy obserwacje.')
        page.locator('#custom-success').fill(f'Kryterium: {title}. Zapisz trzy wyniki i jednostki.')
        page.locator('#custom-skill').select_option(primary);page.locator('#custom-secondary-1').select_option(second);page.locator('#custom-minutes').fill(str(minutes));page.locator('#custom-onsite').set_checked(onsite)
        page.locator('#custom-task-status').select_option(status);page.locator('#custom-sector').select_option(sector)
        if topic:page.locator(f'[data-custom-topic="{topic}"]').click()
        data,req=action(page.locator('#custom-save').click);expect(page.locator('#custom-dialog')).to_be_hidden()
        return data,req
    def select_task(id):
        return page.locator(f'.custom-task[data-custom-id="{id}"]')
    def current_report(path):
        r=next(r for r in reversed(responses) if urlsplit(r.url).path==path);return r.json(),r.request.post_data_json
    try:
        page.goto(url,wait_until='networkidle');expect(page.locator('[data-quick="limits"]')).to_be_visible()
        # Prior master and candidate both get the same observed/genuinely saved data.
        if not baseline:verify_home_empty(page,current_report,posts,home)
        capture('home-empty')
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();page.get_by_role('radio',name='C',exact=True).check();page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click();page.locator('[data-assign]:visible').first.click();expect(page.locator('#myplan .plan-card')).to_be_visible()
        personal=core();assert len(personal['entries'])==len(personal['history']['attempts'])==1
        assert sum(v is not None for v in personal['assessment']['samples'].values())==1
        assert sum(s['correct'] for s in personal['history']['attempts'][0]['skills'])==1
        # Independent custom tasks: eligible partial, blocked explore and completed.
        tab('custom-tab','#custom-workspace')
        create('Pomiary kontrolne','precision','planning',25,False,topic='quality')
        create('Próba stanowiskowa','diagnosis',minutes=90,onsite=True,sector='energy')
        report,req=create('Instrukcja zmiany','handover',minutes=20,status='done')
        original=export(page.locator('#custom-export'));assert len(original['tasks'])==3
        assert {x['status'] for x in original['tasks']}=={'available','done'}
        p=next(t for t in original['tasks'] if t['title']=='Pomiary kontrolne');blocked=next(t for t in original['tasks'] if t['title']=='Próba stanowiskowa');done=next(t for t in original['tasks'] if t['status']=='done')
        capture('board-populated')
        if not baseline:verify_inspector(page,original,report,p,blocked,done,capture)
        # Status choice independent of plan and snapshot, and current home counts change exactly.
        report,_=action(lambda:select_task(p['id']).locator('[data-custom-status]').select_option('planned'))
        revised=export(page.locator('#custom-export'));assert next(t for t in revised['tasks'] if t['id']==p['id'])['status']=='planned'
        capture('board-planned')
        home()
        if not baseline:verify_home_populated(page,current_report,personal,revised,report,capture,home)
        capture('home-populated')
        assert core()==personal,'home or inspector mutated core data'
        assert board()==revised,'home or inspector mutated own board'
        if not baseline:check_extra(page,personal,revised,p,blocked,done,home,tab,board,core,action,export,capture,dialogs)
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all(typ=='confirm' for typ,_ in dialogs),dialogs
        for path,body in posts:
            if isinstance(body,dict):assert 'history' not in body,(path,body)
        print(f'{w}px: {"baseline" if baseline else "workspace"} key views and same synthetic populated states; no JS/HTTP errors, overflow, foreign network',flush=True)
    finally:ctx.close()

# Candidate contracts are filled once UI peers report exact selectors.
def check_home(page,current_report,personal=None,board=None):
    import re
    dashboard=page.locator('#workspace-dashboard');expect(dashboard).to_be_visible()
    recommendation=page.locator('#workspace-recommendation');expect(recommendation).to_have_attribute('data-task-id',re.compile('.+'))
    data,req=current_report('/api/development');facet=next(s for s in data['suggestions'] if personal is None or s['id'] not in personal['entries'])
    expect(recommendation).to_have_attribute('data-task-id',facet['id']);expect(recommendation).to_have_attribute('data-category',facet['category'])
    expect(recommendation).to_contain_text(facet['title']);expect(recommendation).to_contain_text(facet['action']);expect(recommendation).to_contain_text(facet['category_label']);expect(recommendation.locator('[data-workspace-development]')).to_have_attribute('data-workspace-development',facet['id'])
    assert data['attempted']==(0 if personal is None else sum(v is not None for v in personal['assessment']['samples'].values()))
    if personal is None:
        assert facet['category']=='explore' and not any(v is not None for v in req['profile']['skills'].values())
        assert not any(v is not None for v in req['answers']['samples'].values())
        assert not req['profile']['topics'] and not req['profile']['onsite']
    else:
        assert req['profile']==personal['profile'] and req['answers']==personal['assessment']
    plan=page.locator('#workspace-plan')
    actual_total=len(personal['entries']) if personal else 0
    actual_completed=sum(item['done'] for item in personal['entries'].values()) if personal else 0
    expect(plan).to_have_attribute('data-total',str(actual_total));expect(plan).to_have_attribute('data-completed',str(actual_completed))
    if personal:
        expect(plan.locator('[data-workspace-plan]')).to_be_visible()
        summary,req=current_report('/api/plan/summary')
        assert req['entries']==personal['entries'] and 'history' not in req
        assert summary['total']==actual_total and summary['completed']==actual_completed
        if summary['next_id']:
            expect(plan).to_have_attribute('data-next-id',summary['next_id']);expect(plan.locator('[data-workspace-plan]')).to_have_attribute('data-workspace-plan',summary['next_id'])
            base=page.request.get(page.url+'api/catalog' if page.url.endswith('/') else page.url+'/api/catalog').json()['tasks'][summary['next_id']];entry=personal['entries'][summary['next_id']];expect(plan).to_contain_text(base['duty'] if entry['duty'] else base['title'])
            expect(plan).to_contain_text(str(summary['remaining_minutes'])+' min')
        else:assert not plan.get_attribute('data-next-id')
    statuses=['available','planned','done'];own=page.locator('#workspace-own')
    for status in statuses:expect(own).to_have_attribute('data-'+status,str(sum(t['status']==status for t in (board or {'tasks':[]})['tasks'])))
    history=page.locator('#workspace-history');actual_attempts=len(personal['history']['attempts']) if personal else 0
    expect(history).to_have_attribute('data-count',str(actual_attempts))
    if actual_attempts:
        latest=personal['history']['attempts'][-1];expect(history).to_have_attribute('data-saved-at',latest['saved_at']);expect(history.locator('time')).to_have_attribute('datetime',latest['saved_at'])
        for field in ('attempted','correct','total'):expect(history).to_have_attribute('data-'+field,str(sum(s[field] for s in latest['skills'])))
    else:
        expect(history.locator('time')).to_have_count(0);assert history.get_attribute('data-saved-at') is None
    if board:
        selected=next((t for t in board['tasks'] if t['status']=='planned'),next((t for t in board['tasks'] if t['status']=='available'),None))
        if selected:expect(own).to_contain_text(selected['title']);expect(own.locator('[data-workspace-custom]')).to_have_attribute('data-workspace-custom',selected['id'])
    atlas=page.locator('.atlas-row[data-track]');expect(atlas).to_have_count(5)
    bank=page.request.get(page.url+'api/assessment' if page.url.endswith('/') else page.url+'/api/assessment').json()
    answers=personal['assessment']['samples'] if personal else {}
    for row in atlas.all():
        skill=row.get_attribute('data-track');samples=[k for k,v in bank['samples'].items() if v['skill']==skill]
        expect(row).to_have_attribute('data-answered',str(sum(answers.get(k) is not None for k in samples)))
        expect(row).to_have_attribute('data-total',str(len(samples)))
    return facet

def verify_home_empty(page,current_report,posts,home):
    facet=check_home(page,current_report)
    assert not any(path=='/api/plan/summary' for path,_ in posts),'empty plan must not request summary'
    page.locator('#workspace-recommendation [data-workspace-development]').click();expect(page.locator('.development-focus')).to_have_attribute('data-direction-id',facet['id'])
    home();check_home(page,current_report)
    page.locator('#workspace-plan button').click();expect(page.locator('#development-workspace')).to_be_visible();home();check_home(page,current_report)
    page.locator('[data-workspace-custom]').click();expect(page.locator('#custom-workspace')).to_be_visible();expect(page.locator('#custom-dialog')).to_be_visible();expect(page.locator('#custom-title')).to_be_focused();page.locator('#custom-cancel').click();home();check_home(page,current_report)

def verify_home_populated(page,current_report,personal,board,report,capture,home):
    facet=check_home(page,current_report,personal,board);capture('home-personal-ready')
    page.locator('#workspace-recommendation [data-workspace-development]').click();expect(page.locator('.development-focus')).to_have_attribute('data-direction-id',facet['id'])
    home();check_home(page,current_report,personal,board)
    page.locator('[data-workspace-plan]').click();expect(page.locator('#myplan .plan-card')).to_be_visible();expect(page.locator('#myplan')).to_be_visible();expect(page.locator('#myplan .plan-card h3').first).to_be_focused()
    home();check_home(page,current_report,personal,board)
    page.locator('[data-workspace-history]').click();expect(page.locator('#history-section')).to_be_visible();expect(page.locator('#history-title')).to_be_focused()
    home();check_home(page,current_report,personal,board)
    selected=next(t for t in board['tasks'] if t['status']=='planned')
    page.locator('[data-workspace-custom]').click();expect(page.locator('#custom-workspace')).to_be_visible()
    expect(page.locator('#custom-inspector')).to_have_attribute('data-inspector-id',selected['id']);expect(page.locator('#custom-inspector-title')).to_be_focused()
    home();check_home(page,current_report,personal,board)

def inspect_current(page,task,match):
    panel=page.locator('#custom-inspector');expect(panel).to_be_visible();expect(panel).to_have_attribute('data-inspector-id',task['id'])
    expect(page.locator('#custom-inspector-title')).to_have_text(task['title'])
    assert panel.evaluate('n=>{let a=n.getBoundingClientRect(),b=document.querySelector(".custom-board").getBoundingClientRect();return Math.min(a.right,b.right)-Math.max(a.left,b.left)<=1||Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)<=1}'),'board/inspector visually overlap'
    expect(panel).to_contain_text(task['description']);expect(panel).to_contain_text(task['success'])
    expect(panel).to_contain_text(str(task['minutes'])+' min');expect(page.locator('#custom-inspector-status')).to_have_value(task['status'])
    expect(panel).to_contain_text(match['reason'])
    for reason in match['blockers']:expect(panel).to_contain_text(reason)
    for skill in match['skills']:
        evidence=panel.locator(f'.cwi-evidence[data-inspector-skill="{skill["id"]}"]')
        expect(evidence).to_have_attribute('data-correct',str(skill['correct']));expect(evidence).to_have_attribute('data-attempted',str(skill['attempted']));expect(evidence).to_have_attribute('data-total',str(skill['total']))
        wrong=skill['attempted']-skill['correct'];missing=skill['total']-skill['attempted']
        expect(evidence.locator('.cwi-gauge')).to_have_attribute('aria-label',f'Poprawne {skill["correct"]}, do powtórki {wrong}, bez odpowiedzi {missing}')
        proportions={kind:n for kind,n in [('good',skill['correct']),('repeat',wrong),('missing',missing)] if n}
        expect(evidence.locator('.cwi-gauge i')).to_have_count(len(proportions))
        for kind,n in proportions.items():
            value=evidence.locator('.cwi-'+kind).evaluate('(n)=>Number(n.style.flexGrow)');assert value==n,(kind,value,n)
        expect(evidence).to_contain_text(skill['label'])
    # Native pressed state is explicit, never dependent on color only.
    expect(page.locator('[data-custom-select][aria-pressed=true]')).to_have_count(1)
    expect(page.locator(f'[data-custom-select="{task["id"]}"]')).to_have_attribute('aria-pressed','true');expect(page.locator(f'[data-custom-select="{task["id"]}"] .custom-select-arrow')).to_have_text('✓')

def verify_inspector(page,board,report,p,blocked,done,capture):
    matches={m['id']:m for m in report['matches']}
    for task in (p,blocked,done):
        btn=page.locator(f'[data-custom-select="{task["id"]}"]');btn.focus();btn.press('Enter')
        if page.locator('#custom-workspace').evaluate('n=>n.getBoundingClientRect().width<960'):expect(page.locator('#custom-inspector-title')).to_be_focused()
        else:expect(btn).to_be_focused()
        inspect_current(page,task,matches[task['id']]);capture('inspector-'+task['skill_id'])
        if page.locator('#custom-inspector-back').is_visible():page.locator('#custom-inspector-back').click();expect(btn).to_be_focused()
    control=page.locator('#custom-board-filter')
    for value,expected in [('eligible',{m['id'] for m in report['matches'] if m['eligible']}),('available',{p['id'],blocked['id']}),('done',{done['id']}),('planned',set()),('all',{p['id'],blocked['id'],done['id']})]:
        control.select_option(value)
        seen=set(page.locator('.custom-task:visible').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.customId)'))
        assert seen==expected,(value,seen,expected);expect(page.locator('#custom-filter-count')).to_have_text(f'Widoczne: {len(expected)} z {len(board["tasks"])}')
    page.locator(f'[data-custom-select="{p["id"]}"]').click();inspect_current(page,p,matches[p['id']])
    capture('board-inspector-active')

def check_extra(page,personal,revised,p,blocked,done,home,tab,board,core,action,export,capture,dialogs):
    # Editor from inspector retains id and status and preserves evidence after a real match.
    page.locator(f'[data-custom-select="{p["id"]}"]').click();page.locator('#custom-inspector-edit').click()
    expect(page.locator('#custom-dialog')).to_be_visible();page.locator('#custom-title').fill('Kontrola wymiarów – po edycji')
    report,_=action(page.locator('#custom-save').click);expect(page.locator('#custom-dialog')).to_be_hidden()
    updated=export(page.locator('#custom-export'));selected=next(t for t in updated['tasks'] if t['id']==p['id'])
    assert selected['title']=='Kontrola wymiarów – po edycji' and selected['status']=='planned'
    inspect_current(page,selected,next(m for m in report['matches'] if m['id']==p['id']))
    # Explicit next action only affects selected task, never history or built-in plan.
    report,_=action(page.locator('#custom-inspector-next').click);doneboard=export(page.locator('#custom-export'))
    selected=next(t for t in doneboard['tasks'] if t['id']==p['id']);assert selected['status']=='done'
    assert [t for t in doneboard['tasks'] if t['id']!=p['id']]==[t for t in updated['tasks'] if t['id']!=p['id']]
    inspect_current(page,selected,next(m for m in report['matches'] if m['id']==p['id']))
    assert core()==personal
    # Stale/failed match: inspector must lose stale evidence while waiting, after failure and on retry.
    tab('custom-tab','#custom-workspace');page.locator(f'[data-custom-select="{p["id"]}"]').click()
    pattern='**/api/custom/match';page.route(pattern,lambda r:r.abort('failed'))
    page.locator('#custom-refresh').click();expect(page.locator('#custom-match-status')).to_contain_text('Nie udało się')
    expect(page.locator('#custom-inspector .cwi-evidence')).to_have_count(0);page.unroute(pattern)
    report,_=action(page.locator('#custom-refresh').click);inspect_current(page,selected,next(m for m in report['matches'] if m['id']==p['id']))
    # Delete current task then restore from JSON, selection may be empty but never stale.
    action(page.locator(f'.custom-task[data-custom-id="{p["id"]}"] [data-custom-delete]').click)
    expect(page.locator(f'.custom-task[data-custom-id="{p["id"]}"]')).to_have_count(0)
    assert page.locator('#custom-inspector').get_attribute('data-inspector-id')!=p['id']
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'board.json';f.write_text(json.dumps(revised),encoding='utf-8')
        action(lambda:page.locator('#custom-import-file').set_input_files(f),'/api/custom/restore')
    expect(page.locator('.custom-task[data-category]')).to_have_count(3);assert export(page.locator('#custom-export'))==revised
    assert core()==personal
    # Delayed home API can never overwrite assessment question/lab after navigation.
    held=[];pattern='**/api/development';page.route(pattern,lambda route:held.append(route));home();page.wait_for_timeout(160);assert held
    page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();expect(page.locator('#workspace-dashboard')).to_have_count(0)
    for route in held:
        try:route.continue_()
        except Exception:pass
    page.unroute(pattern);page.wait_for_timeout(160);expect(page.locator('#workspace-dashboard')).to_have_count(0)
    assert page.locator('#assessment input[name=answer]').count()>0
    home()
    # Failed recommendation retry simply re-evaluates, no side effects on saved records.
    pattern='**/api/development';page.route(pattern,lambda route:route.abort('failed'));home();expect(page.locator('#workspace-retry-development')).to_be_visible();page.unroute(pattern)
    action(page.locator('#workspace-retry-development').click,'/api/development');expect(page.locator('#workspace-recommendation')).to_have_attribute('data-task-id',__import__('re').compile('.+'))
    assert core()==personal and board()==revised
    # Plan/home transition: due date, completed counts and all-done/no-next are actual server summaries.
    task_id=next(iter(personal['entries']))
    page.locator('#plan').click();page.locator(f'[data-due="{task_id}"]').fill('2001-01-01');home()
    plan_slot=page.locator('#workspace-plan');expect(plan_slot).to_contain_text('1 po terminie');expect(plan_slot.locator('time')).to_have_attribute('datetime','2001-01-01')
    page.locator('[data-workspace-plan]').click();page.locator(f'[data-due="{task_id}"]').fill('');page.locator(f'[data-toggle="{task_id}"]').click();home()
    expect(plan_slot).to_have_attribute('data-total','1');expect(plan_slot).to_have_attribute('data-completed','1');expect(plan_slot).to_have_attribute('data-next-id','');expect(plan_slot).to_contain_text('Wszystkie zadania ukończone')
    page.locator('[data-workspace-plan]').click();page.locator(f'[data-toggle="{task_id}"]').click();assert core()==personal
    # Plan summary retry preserves real data, and no fabricated result while unavailable.
    route='**/api/plan/summary?*';page.route(route,lambda r:r.abort('failed'));home();expect(page.locator('#workspace-retry-plan')).to_be_visible();assert not plan_slot.get_attribute('data-next-id');page.unroute(route)
    action(page.locator('#workspace-retry-plan').click,'/api/plan/summary');expect(plan_slot).to_have_attribute('data-next-id',task_id)
    assert core()==personal and board()==revised
    # Legitimate imported very narrow preference leaves no available recommendation; home must say so, not synthesize one.
    narrow=deepcopy(personal);narrow['profile']['minutes']=1
    def import_core(record):
        page.locator('#plan').click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'core.json';f.write_text(json.dumps(record),encoding='utf-8')
            action(lambda:page.locator('#import-file').set_input_files(f),'/api/plan/restore')
        expect(page.locator('#notice')).to_contain_text('Wczytano')
    import_core(narrow);home();expect(page.locator('#workspace-recommendation')).to_contain_text('Brak nowych propozycji');assert page.locator('#workspace-recommendation').get_attribute('data-task-id') is None
    capture('home-no-recommendation');assert board()==revised
    import_core(personal);assert core()==personal and board()==revised
    page.locator('#clear').click();home();expect(page.locator('#workspace-own')).to_have_attribute('data-planned','0');expect(page.locator('#workspace-history')).to_have_attribute('data-count','0');expect(page.locator('#workspace-plan')).to_have_attribute('data-total','0')
    capture('home-reset')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,required=True);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path,required=True);parser.add_argument('--baseline',action='store_true');parser.add_argument('--width',type=int,action='append',choices=[390,768,1440])
    args=parser.parse_args();repo=args.checkout.resolve();folder=args.screenshots.resolve();folder.mkdir(parents=True,exist_ok=True)
    with serve(repo) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in (args.width or (390,768,1440)):run_browser(browser,url,w,folder,args.baseline)
        finally:browser.close()
