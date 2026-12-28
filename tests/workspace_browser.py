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
from urllib.parse import urlsplit, parse_qs
from urllib.error import URLError
from playwright.sync_api import sync_playwright,expect

def live_answers(journal):
    # This runner deliberately also compares a pinned v2 application before the redesign.
    if journal['version'] == 2:
        return journal['assessment']
    assert journal['version']==3 and journal['assessment_draft'] is not None
    return journal['assessment_draft']['answers']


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
    geometries={}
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
        geometries[name]=page.evaluate(r'''()=>{
            const selectors=['nav','#heading','.work-intro','#workspace-dashboard','.workspace-cell','.atlas','.atlas-row','#studio-detail','[data-studio-skill]','#studio-path','.studio-path-step','#workspace-plan','#workspace-own','#workspace-history','.custom-board-summary','.custom-board-file','.custom-board','.custom-inspector','.custom-task'];
            const result={viewport:{w:innerWidth,h:innerHeight}};
            for(const s of selectors)result[s]=[...document.querySelectorAll(s)].filter(n=>n.getClientRects().length&&n.checkVisibility({checkVisibilityCSS:true})).map(n=>{const r=n.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.top+scrollY),w:Math.round(r.width),h:Math.round(r.height),in_view:r.top>=0&&r.bottom<=innerHeight+1}});
            return result;
        }''')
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
        page.locator('#custom-skill').select_option(primary)
        if page.locator('.custom-editor-additional').count() and page.locator('.custom-editor-additional').get_attribute('open') is None: page.locator('.custom-editor-additional>summary').click()
        page.locator('#custom-secondary-1').select_option(second);page.locator('#custom-minutes').fill(str(minutes));page.locator('#custom-onsite').set_checked(onsite)
        page.locator('#custom-task-status').select_option(status);page.locator('#custom-sector').select_option(sector)
        if topic:page.locator(f'[data-custom-topic="{topic}"]').click()
        data,req=action(page.locator('#custom-save').click);expect(page.locator('#custom-dialog')).to_be_hidden()
        return data,req
    def select_task(id):
        return page.locator(f'.custom-task[data-custom-id="{id}"]')
    def current_report(path,focus=None):
        r=next(r for r in reversed(responses) if urlsplit(r.url).path==path and (path!='/api/development' or parse_qs(urlsplit(r.url).query).get('focus_id',[None])[0]==focus));return r.json(),r.request.post_data_json
    try:
        page.goto(url,wait_until='networkidle');expect(page.locator('[data-quick="limits"]')).to_be_visible()
        # Prior master and candidate both get the same observed/genuinely saved data.
        if not baseline:verify_home_empty(page,current_report,posts,home)
        capture('home-empty')
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();page.get_by_role('radio',name='C',exact=True).check();page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click();page.locator('[data-assign]:visible').first.click();expect(page.locator('#myplan .plan-card')).to_be_visible()
        personal=core();assert personal['version']==(2 if baseline else 3);assert len(personal['entries'])==len(personal['history']['attempts'])==1
        assert sum(v is not None for v in live_answers(personal)['samples'].values())==1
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
        row=select_task(p['id']);menu=row.locator('.custom-row-operations');
        if menu.count() and not menu.evaluate('(n)=>n.open'):menu.locator('summary').first.click()
        report,_=action(lambda:row.locator('[data-custom-status]').select_option('planned'))
        revised=export(page.locator('#custom-export'));assert next(t for t in revised['tasks'] if t['id']==p['id'])['status']=='planned'
        capture('board-planned')
        home()
        if not baseline:verify_home_populated(page,current_report,personal,revised,report,capture,home)
        capture('home-populated')
        assert core()==personal,'home or inspector mutated core data'
        assert board()==revised,'home or inspector mutated own board'
        if not baseline:check_extra(page,personal,revised,p,blocked,done,home,tab,board,core,action,export,capture,dialogs,current_report)
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all(typ=='confirm' for typ,_ in dialogs),dialogs
        for path,body in posts:
            if isinstance(body,dict):assert 'history' not in body,(path,body)
        (folder/f'{w}-geometry.json').write_text(json.dumps(geometries,indent=2));print(f'{w}px: {"baseline" if baseline else "studio"} key views and same synthetic populated states; no JS/HTTP errors, overflow, foreign network',flush=True)
    finally:ctx.close()

# Candidate contracts are filled once UI peers report exact selectors.
def check_suggestion(page,facet):
    recommendation=page.locator('#workspace-recommendation')
    if facet is None:
        expect(recommendation.locator('[data-workspace-development]')).to_have_attribute('data-workspace-development','');assert not recommendation.get_attribute('data-task-id')
        return
    expect(recommendation).to_have_attribute('data-task-id',facet['id']);expect(recommendation).to_have_attribute('data-category',facet['category'])
    expect(recommendation).to_contain_text(facet['title']);expect(recommendation).to_contain_text(facet['action']);expect(recommendation).to_contain_text(facet['category_label']);expect(recommendation.locator('[data-workspace-development]')).to_have_attribute('data-workspace-development',facet['id'])

def check_task_path(page,facet,current_report,plan_ids,check_fold=False):
    panel=page.locator('#studio-path')
    if facet is None:
        expect(panel.locator('.studio-path-step')).to_have_count(0);expect(page.locator('#studio-path[data-focus-id],#studio-path[data-task-id]')).to_have_count(0)
        expect(page.locator('[data-studio-add]')).to_have_count(0)
        return
    task=facet['id'];expect(panel).to_have_attribute('data-focus-id',task);expect(panel).to_have_attribute('data-task-id',task)
    expect(panel.locator('.studio-path-step')).to_have_count(3)
    base,body=current_report('/api/development')
    if base['focus_id']==task:reference=base
    else:
        reference,focus_body=current_report('/api/development',task);assert focus_body==body
    assert reference['focus_id']==task and len(reference['path'])==3
    assert reference['suggestions']==base['suggestions']
    # Exactly one instruction and success condition visible at a time; tabs reveal actual server steps.
    tabs=panel.locator('[data-studio-stage]');expect(tabs).to_have_count(3)
    expect(panel.locator('ol[role="tablist"]')).to_be_visible()
    stage_panel=page.locator('#studio-stage-panel');controls=panel.locator('#studio-all-stages')
    prev=panel.locator('[data-studio-stage-nav="prev"]');nxt=panel.locator('[data-studio-stage-nav="next"]')
    reference_steps=reference['path']
    def stage(i):
        step=reference_steps[i-1];assert step['number']==i and step['task_id']==task
        tab=tabs.nth(i-1);expect(tab).to_have_attribute('role','tab');expect(tab).to_have_attribute('aria-selected','true');expect(tab).to_have_attribute('tabindex','0')
        expect(tab).to_have_attribute('aria-controls','studio-stage-panel')
        expect(panel.locator('[data-studio-stage][aria-selected=true]')).to_have_count(1)
        for j in range(3):
            if j!=i-1:expect(tabs.nth(j)).to_have_attribute('aria-selected','false');expect(tabs.nth(j)).to_have_attribute('tabindex','-1')
        expect(stage_panel).to_have_attribute('role','tabpanel');expect(stage_panel).to_have_attribute('data-number',str(i));expect(stage_panel).to_have_attribute('data-task-id',task)
        expect(stage_panel).to_have_attribute('aria-labelledby',tab.get_attribute('id'))
        expect(tab).to_contain_text(step['title']);expect(stage_panel.locator('.studio-path-action')).to_have_text(step['action']);expect(stage_panel.locator('.studio-path-success')).to_contain_text(step['success'])
        expect(panel.locator('.studio-path-action:visible')).to_have_count(1);expect(panel.locator('.studio-path-success:visible')).to_have_count(1)
        expect(panel.locator('.studio-path-action:visible')).to_have_text(step['action'])
        if i==1:expect(prev).to_be_disabled()
        else:expect(prev).to_be_enabled()
        if i==3:expect(nxt).to_be_disabled()
        else:expect(nxt).to_be_enabled()
    expect(controls).to_be_visible();expect(controls).not_to_have_attribute('open','')
    stage_no=int(stage_panel.get_attribute('data-number'));stage(stage_no)
    # The navigation must not score, submit, or persist anything on the server.
    new_requests=[]
    def capture_request(req):
        if req.method=='POST' and urlsplit(req.url).path.startswith('/api/'):new_requests.append(req.url)
    page.on('request',capture_request)
    try:
        tabs.first.click();stage(1);nxt.click();stage(2);nxt.click();stage(3);prev.click();stage(2);prev.click();stage(1)
        tabs.first.focus();tabs.first.press('ArrowRight');stage(2);expect(tabs.nth(1)).to_be_focused()
        tabs.nth(1).press('End');stage(3);expect(tabs.nth(2)).to_be_focused()
        tabs.nth(2).press('ArrowLeft');stage(2);tabs.nth(1).press('Home');stage(1)
        tabs.nth(2).focus();tabs.nth(2).press('Enter');stage(3);tabs.first.focus();tabs.first.press('Space');stage(1)
        controls.locator('summary').click();expect(controls).to_have_attribute('open','')
        for i,step in enumerate(reference_steps,1):
            row=controls.locator(f'.studio-full-step[data-number="{i}"]');expect(row).to_be_visible();expect(row).to_contain_text(step['title']);expect(row.locator('.studio-full-action')).to_have_text(step['action']);expect(row.locator('.studio-full-success')).to_contain_text(step['success'])
        controls.locator('summary').click();expect(controls).not_to_have_attribute('open','');stage(1)
        page.wait_for_timeout(40)
    finally:page.remove_listener('request',capture_request)
    assert not new_requests,('server mutation during stage navigation',new_requests)

    if task in plan_ids:
        expect(page.locator(f'[data-studio-plan="{task}"]')).to_be_visible();expect(page.locator(f'[data-studio-add="{task}"]')).to_have_count(0)
    else:
        expect(page.locator(f'[data-studio-add="{task}"]')).to_be_visible();expect(page.locator(f'[data-studio-add="{task}"]')).to_be_enabled()
    if check_fold and page.viewport_size['width']==1440:
        assert stage_panel.evaluate('(n)=>n.getBoundingClientRect().bottom+scrollY<=901'),'active instruction and proof do not fit desktop fold'

def check_studio_selection(page,report,selected):
    expect(page.locator('#studio-detail')).to_have_attribute('data-skill-id',selected)
    expect(page.locator('[data-studio-skill][aria-pressed=true]')).to_have_count(1)
    expect(page.locator(f'[data-studio-skill="{selected}"]')).to_have_attribute('aria-pressed','true');expect(page.locator('[data-studio-node].selected')).to_have_count(1);expect(page.locator(f'[data-studio-node="{selected}"]')).to_have_class(__import__('re').compile('selected'))
    expect(page.locator(f'[data-studio-start="{selected}"]')).to_be_visible()
    for skill in report['skills']:
        node=page.locator(f'[data-studio-skill="{skill["id"]}"]');expect(node).to_be_visible()
        for field in ('attempted','total','correct','support'):
            expect(node).to_have_attribute('data-'+('answered' if field=='attempted' else field),str(skill[field]))
        expect(node.locator('.studio-marks i')).to_have_count(skill['total']);expect(node.locator('.studio-marks .right')).to_have_count(skill['correct']);expect(node.locator('.studio-marks .review')).to_have_count(skill['attempted']-skill['correct']);expect(node.locator('.studio-marks .waiting')).to_have_count(skill['total']-skill['attempted'])
        if skill['id']==selected:
            evidence=page.locator('#studio-evidence');expect(evidence).to_be_visible()
            for field in ('attempted','total','correct','support'):
                expect(evidence).to_have_attribute('data-'+('answered' if field=='attempted' else field),str(skill[field]))
    if page.viewport_size['width']==1440:
        # Measured real task surface occupies first fold; not merely marketing art.
        assert page.locator('#workspace-dashboard').evaluate('n=>n.getBoundingClientRect().top+scrollY<=200')
        assert page.locator('[data-studio-skill]').evaluate_all('(nodes)=>nodes.length===5&&nodes.every(n=>{const r=n.getBoundingClientRect();return r.top+scrollY>=0&&r.bottom+scrollY<=901})'),'not all five evidence nodes in desktop first fold'

def traverse_studio(page,current_report,personal,home,capture):
    data,req=current_report('/api/development');a,req_a=current_report('/api/assessment');assert req==req_a
    plan_ids=set(personal['entries']) if personal else set()
    for skill in a['skills']:
        key=skill['id'];node=page.locator(f'[data-studio-skill="{key}"]');node.focus();node.press('Enter')
        check_studio_selection(page,a,key)
        options=[s for s in data['suggestions'] if s['skill_id']==key];facet=next((s for s in options if s['id'] not in plan_ids),None) or (options[0] if options else None)
        check_suggestion(page,facet);check_task_path(page,facet,current_report,plan_ids)
        if key=='precision':capture('studio-selected-precision')
    # Same domain alternate task is a real server-selected focus, not a local recombination.
    multi=next((key for key in [s['id'] for s in a['skills']] if len([s for s in data['suggestions'] if s['skill_id']==key])>1),None)
    assert multi is not None,'synthetic neutral profile should expose multiple exercises in a skill'
    page.locator(f'[data-studio-skill="{multi}"]').click();options=[s for s in data['suggestions'] if s['skill_id']==multi]
    current=next((s for s in options if s['id'] not in plan_ids),None) or options[0]
    alternate=next(s for s in options if s['id']!=current['id'])
    check_suggestion(page,current);check_task_path(page,current,current_report,plan_ids)
    page.locator('[data-studio-stage="3"]').click();expect(page.locator('#studio-stage-panel')).to_have_attribute('data-number','3')
    page.locator('#studio-task-select').select_option(alternate['id']);check_suggestion(page,alternate);expect(page.locator('#studio-stage-panel')).to_have_attribute('data-number','1');check_task_path(page,alternate,current_report,plan_ids);capture('guided-alternate-task')
    # A specific domain's recommendation link must open exactly its task path.
    selected=next(s for s in data['suggestions'] if s['skill_id']!='precision')
    page.locator(f'[data-studio-skill="{selected["skill_id"]}"]').click()
    options=[s for s in data['suggestions'] if s['skill_id']==selected['skill_id']];facet=next((s for s in options if s['id'] not in plan_ids),None) or options[0]
    page.locator('#workspace-recommendation [data-workspace-development]').click();expect(page.locator('.development-focus')).to_have_attribute('data-direction-id',facet['id'])
    expect(page.locator('#development-path .development-step')).to_have_count(3)
    home()

def check_home(page,current_report,personal=None,board=None):
    import re
    dashboard=page.locator('#workspace-dashboard');expect(dashboard).to_be_visible()
    recommendation=page.locator('#workspace-recommendation');expect(recommendation).to_have_attribute('data-task-id',re.compile('.+'))
    data,req=current_report('/api/development');plan_ids=set(personal['entries']) if personal else set()
    observed=[s for s in data['suggestions'] if s['category'] in ('strength','develop')]
    facet=next((s for s in observed if s['id'] not in plan_ids),None) or next(iter(observed),None) or next((s for s in data['suggestions'] if s['id'] not in plan_ids),None) or next(iter(data['suggestions']),None)
    assert facet is not None
    check_suggestion(page,facet);check_task_path(page,facet,current_report,plan_ids,check_fold=True)
    # Genuine evidence from server for all five domains, including filtered-out suggestions.
    expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(5)
    a,req_a=current_report('/api/assessment');assert req_a==req
    assert a['attempted']==data['attempted']==(0 if personal is None else sum(v is not None for v in live_answers(personal)['samples'].values()))
    check_studio_selection(page,a,facet['skill_id'])
    if facet['id'] in plan_ids:expect(recommendation).to_contain_text('W Twoim planie',ignore_case=True)
    if personal is None:
        assert facet['category']=='explore' and not any(v is not None for v in req['profile']['skills'].values())
        assert not any(v is not None for v in req['answers']['samples'].values())
        assert not req['profile']['topics'] and not req['profile']['onsite']
    else:
        assert req['profile']==personal['profile'] and req['answers']==live_answers(personal)
    plan=page.locator('#workspace-plan')
    actual_total=len(personal['entries']) if personal else 0
    actual_completed=sum(item['done'] for item in personal['entries'].values()) if personal else 0
    expect(plan).to_have_attribute('data-total',str(actual_total));expect(plan).to_have_attribute('data-completed',str(actual_completed))
    if personal:
        expect(plan.locator('[data-workspace-plan]')).to_be_visible()
        summary,req=current_report('/api/plan/summary')
        assert req['entries']==personal['entries'] and set(req)=={'entries'}
        assert summary['total']==actual_total and summary['completed']==actual_completed
        if summary['next_id']:
            expect(plan).to_have_attribute('data-next-id',summary['next_id']);expect(plan.locator('[data-workspace-plan]')).to_have_attribute('data-workspace-plan',summary['next_id'])
            base=page.request.get(urlsplit(page.url)._replace(path='/api/catalog',query='',fragment='').geturl()).json()['tasks'][summary['next_id']];entry=personal['entries'][summary['next_id']];expect(plan).to_contain_text(base['duty'] if entry['duty'] else base['title'])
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
    bank=page.request.get(urlsplit(page.url)._replace(path='/api/assessment',query='',fragment='').geturl()).json()
    answers=live_answers(personal)['samples'] if personal else {}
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
    page.locator('[data-studio-skill="precision"]').click();page.locator('[data-studio-start="precision"]').click();expect(page.locator('.question-work')).to_be_visible();expect(page.locator('#workspace-dashboard')).to_have_count(0)
    expect(page.locator('.assessment-progress')).to_contain_text('Wybrany obszar');home();check_home(page,current_report)

def verify_home_populated(page,current_report,personal,board,report,capture,home):
    facet=check_home(page,current_report,personal,board);capture('home-personal-ready');traverse_studio(page,current_report,personal,home,capture);facet=check_home(page,current_report,personal,board)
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
        # New discrete count symbols preserve aggregate outcomes, not fictitious chronology.
        if evidence.locator('.cwi-sample-cell').count():
            expect(evidence.locator('.cwi-sample-cell')).to_have_count(skill['total'])
            for kind,n in [('good',skill['correct']),('repeat',wrong),('missing',missing)]:
                expect(evidence.locator(f'.cwi-sample-cell[data-outcome="{kind}"]')).to_have_count(n)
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
    if page.viewport_size['width']==1440 and page.locator('.custom-row-operations').count():
        assert page.locator('.custom-task').evaluate_all('(nodes)=>nodes.length===3&&nodes.every(n=>n.getBoundingClientRect().bottom+scrollY<=901)'),'compact task list does not fit desktop fold'
        expect(page.locator('.custom-row-operations[open]')).to_have_count(0)
    if page.locator('.custom-row-operations').count():
        menu=page.locator(f'.custom-task[data-custom-id="{p["id"]}"] .custom-row-operations');expect(menu.locator('[data-custom-edit]')).to_be_hidden();menu.locator('summary').first.press('Enter');expect(menu.locator('[data-custom-edit]')).to_be_visible();menu.locator('summary').first.press('Enter');expect(menu.locator('[data-custom-edit]')).to_be_hidden()

def check_extra(page,personal,revised,p,blocked,done,home,tab,board,core,action,export,capture,dialogs,current_report):
    # Editor from inspector retains id and status and preserves evidence after a real match.
    page.locator(f'[data-custom-select="{p["id"]}"]').click()
    if page.locator('#custom-inspector-options-toggle').is_visible() and not page.locator('#custom-inspector-edit').is_visible():page.locator('#custom-inspector-options-toggle').click()
    page.locator('#custom-inspector-edit').click()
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
    delete=page.locator('#custom-inspector-delete');
    if delete.count():
        if page.locator('#custom-inspector-options-toggle').is_visible() and not delete.is_visible():page.locator('#custom-inspector-options-toggle').click()
        action(delete.click)
    else:action(page.locator(f'.custom-task[data-custom-id="{p["id"]}"] [data-custom-delete]').click)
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
    # Delayed development response may select default only until the person chooses a domain.
    # Hold the real response, select a different node, focus its action, then release.
    held=[];path='**/api/development';page.route(path,lambda route:held.append(route));home();page.wait_for_timeout(160);assert held
    page.locator('[data-studio-skill="handover"]').click();expect(page.locator('#studio-detail')).to_have_attribute('data-skill-id','handover')
    start_btn=page.locator('[data-studio-start="handover"]');start_btn.focus()
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/development' and r.status==200) as response:
        for route in held:route.continue_()
    page.unroute(path);report=response.value.json();assert report['suggestions']
    options=[s for s in report['suggestions'] if s['skill_id']=='handover'];check_suggestion(page,options[0] if options else None)
    expect(page.locator('#studio-detail')).to_have_attribute('data-skill-id','handover');expect(start_btn).to_be_focused()
    assert core()==personal and board()==revised
    # New focus-specific path: changing domains while a real previous focus request is held cannot overwrite the selected task.
    home();base,body=current_report('/api/development');plan_ids=set(personal['entries'])
    # Wait for full current base report and real evidence, then pick two non-default focuses from different domains.
    initial=check_home(page,current_report,personal,revised);base,body=current_report('/api/development')
    def chosen(skill):
        rows=[s for s in base['suggestions'] if s['skill_id']==skill]
        return next((s for s in rows if s['id'] not in plan_ids),None) or (rows[0] if rows else None)
    candidates=[chosen(s) for s in ('diagnosis','systems','planning','handover')];candidates=[x for x in candidates if x and x['id']!=base['focus_id']]
    assert len(candidates)>=2
    old,new=candidates[:2];pattern='**/api/development?focus_id='+old['id'];held=[];page.route(pattern,lambda r:held.append(r))
    page.locator(f'[data-studio-skill="{old["skill_id"]}"]').click();page.wait_for_timeout(160);assert held,'expected real focus-specific request'
    page.locator(f'[data-studio-skill="{new["skill_id"]}"]').click();check_suggestion(page,new);check_task_path(page,new,current_report,plan_ids)
    for route in held:
        try:route.continue_()
        except Exception:pass
    page.unroute(pattern);page.wait_for_timeout(160);check_suggestion(page,new);check_task_path(page,new,current_report,plan_ids)
    assert core()==personal and board()==revised
    home();check_home(page,current_report,personal,revised)
    # Failed or incoherent focus must hide the old path and disable add until exact path succeeds.
    pattern='**/api/development?focus_id='+old['id'];page.route(pattern,lambda r:r.abort('failed'))
    page.locator(f'[data-studio-skill="{old["skill_id"]}"]').click();expect(page.locator('#studio-retry-path')).to_be_visible();expect(page.locator('#studio-path .studio-path-step')).to_have_count(0);expect(page.locator('[data-studio-add]')).to_have_count(0)
    page.unroute(pattern)
    action(page.locator('#studio-retry-path').click,'/api/development');check_task_path(page,old,current_report,plan_ids)
    # Select another task with deliberately invalid path matching wrong ID; fail closed.
    pattern='**/api/development?focus_id='+new['id']
    def bad_path(route):
        real=route.fetch();payload=real.json();payload['path'][0]['task_id']=old['id'];route.fulfill(response=real,json=payload)
    page.route(pattern,bad_path);page.locator(f'[data-studio-skill="{new["skill_id"]}"]').click();expect(page.locator('#studio-retry-path')).to_be_visible();expect(page.locator('#studio-path .studio-path-step')).to_have_count(0);page.unroute(pattern)
    action(page.locator('#studio-retry-path').click,'/api/development');check_task_path(page,new,current_report,plan_ids)
    # Explicit add from the validated selected focus is the ONLY action that changes built-in plan.
    assert new['id'] not in personal['entries'];page.locator(f'[data-studio-add="{new["id"]}"]').click()
    added=core();assert set(added['entries'])==plan_ids|{new['id']} and added['entries'][new['id']]['duty'] is True
    assert {k:v for k,v in added.items() if k!='entries'}=={k:v for k,v in personal.items() if k!='entries'}
    assert board()==revised
    home();page.locator(f'[data-studio-skill="{new["skill_id"]}"]').click()
    select=page.locator('#studio-task-select');
    if select.is_visible():select.select_option(new['id'])
    check_suggestion(page,new);check_task_path(page,new,current_report,plan_ids|{new['id']})
    page.locator(f'[data-studio-plan="{new["id"]}"]').click();expect(page.locator(f'[data-toggle="{new["id"]}"]')).to_be_visible();assert core()==added
    page.locator(f'[data-remove="{new["id"]}"]').click();assert core()==personal and board()==revised
    # Impossible grading payload must fail closed even with same bank/version.
    def invalid_result(route):
        real=route.fetch();payload=real.json();payload['skills'][0]['correct']=payload['skills'][0]['attempted']+1
        route.fulfill(response=real,json=payload)
    path='**/api/assessment';page.route(path,invalid_result);home();expect(page.locator('#studio-retry-evidence')).to_be_visible()
    expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(0);page.unroute(path)
    action(page.locator('#studio-retry-evidence').click,'/api/assessment');expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(5)
    # Failure must never turn local answered counts into invented correctness. A later real server report restores all 5 evidence markers.
    path='**/api/assessment';page.route(path,lambda route:route.abort('failed'));home();expect(page.locator('#studio-retry-evidence')).to_be_visible()
    expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(0);assert page.locator('#studio-evidence').get_attribute('data-correct') is None;expect(page.locator('[data-studio-skill="precision"] .studio-marks .answered')).to_have_count(1);expect(page.locator('[data-studio-skill] .studio-marks .right')).to_have_count(0)
    page.unroute(path);report,body=action(page.locator('#studio-retry-evidence').click,'/api/assessment');expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(5)
    active=page.locator('[data-studio-skill][aria-pressed=true]').get_attribute('data-studio-skill');check_studio_selection(page,report,active)
    # Regrading existing same-task evidence after a late response must preserve the viewed stage,
    # not treat choosing stage 3 as completion and not mutate archived scores.
    held=[];path='**/api/assessment';page.route(path,lambda route:held.append(route));home()
    expect(page.locator('#studio-path[data-focus-id]')).to_be_visible();page.wait_for_timeout(120);assert held
    task=page.locator('#studio-path').get_attribute('data-focus-id');page.locator('[data-studio-stage="3"]').click()
    expect(page.locator('#studio-stage-panel')).to_have_attribute('data-number','3')
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/assessment' and r.status==200):
        for route in held:route.continue_()
    page.unroute(path);expect(page.locator('[data-studio-skill][data-correct]')).to_have_count(5)
    expect(page.locator('#studio-path')).to_have_attribute('data-focus-id',task);expect(page.locator('#studio-stage-panel')).to_have_attribute('data-number','3')
    assert core()==personal and board()==revised
    # A late evidence report must not overwrite live quiz.
    held=[];path='**/api/assessment';page.route(path,lambda route:held.append(route));home();page.wait_for_timeout(160);assert held
    page.locator('[data-track="precision"]').click();expect(page.locator('#workspace-dashboard')).to_have_count(0)
    for route in held:
        try:route.continue_()
        except Exception:pass
    page.unroute(path);page.wait_for_timeout(160);expect(page.locator('#workspace-dashboard')).to_have_count(0)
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
            action(lambda:page.locator('#import-file').set_input_files(f),'/api/plan/restore-v3')
        expect(page.locator('#notice')).to_contain_text('Wczytano')
    import_core(narrow);home();expect(page.locator('#workspace-recommendation [data-workspace-development]')).to_have_attribute('data-workspace-development','');assert page.locator('#workspace-recommendation').get_attribute('data-task-id') is None
    expect(page.locator('[data-studio-skill="precision"]')).to_have_attribute('data-correct','1');expect(page.locator('[data-studio-skill="precision"]')).to_have_attribute('data-answered','1');check_task_path(page,None,current_report,set(personal['entries']))
    capture('home-no-recommendation');assert board()==revised
    # Filter leaves a real task in another domain, but selecting precision must not invent a task/path.
    filtered=deepcopy(personal);filtered['profile'].update(sector='support',minutes=15,onsite=False)
    import_core(filtered);home();base=check_home(page,current_report,filtered,revised);assert base['id']=='stock'
    page.locator('[data-studio-skill="precision"]').click();check_suggestion(page,None);check_task_path(page,None,current_report,set(filtered['entries']))
    expect(page.locator('[data-studio-skill="precision"]')).to_have_attribute('data-correct','1');capture('selected-domain-no-match')
    import_core(personal);assert core()==personal and board()==revised
    # Add an actual wrong diagnosis answer in ordinary UI; do not save another history entry.
    home();page.locator('[data-studio-skill="diagnosis"]').click();page.locator('[data-studio-start="diagnosis"]').click()
    page.locator('[data-assessment=skip]').click()
    expect(page.locator('#assessment [data-focus]')).to_contain_text('Od którego etapu zaczniesz obserwację?')
    page.locator('#assessment input[name=answer][value="1"]').check();page.get_by_role('button',name='Podsumuj teraz').click();expect(page.locator('[data-action-save]')).to_be_visible()
    mixed=core();assert mixed['history']==personal['history'] and mixed['entries']==personal['entries'] and live_answers(mixed)['samples']['cycle']==1
    home();expect(page.locator('[data-studio-skill="diagnosis"]')).to_have_attribute('data-correct','0');expect(page.locator('[data-studio-skill="diagnosis"]')).to_have_attribute('data-answered','1');expect(page.locator('[data-studio-skill="diagnosis"]').locator('.studio-marks .review')).to_have_count(1)
    expect(page.locator('[data-studio-skill="precision"]').locator('.studio-marks .right')).to_have_count(1);page.locator('[data-studio-skill="diagnosis"]').click();capture('studio-mixed-real-evidence')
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
