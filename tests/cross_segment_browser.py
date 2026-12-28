"""Independent cross-view link/evidence/selection regression for the guided segments.
Uses synthetic real UI answers and API responses. No client fixture injection or persistence.
"""
import argparse,json,re,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from workspace_browser import serve


def run_browser(browser,url,w,folder):
    errors=[]; foreign=[]; bad=[]; posts=[]; responses=[]
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},accept_downloads=True,locale='pl-PL')
    p=ctx.new_page();p.set_default_timeout(12000)
    p.on('pageerror',lambda e: errors.append(str(e)));p.on('dialog',lambda dialog:dialog.accept())
    p.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    p.on('response',lambda r:responses.append(r) if r.request.method=='POST' and r.status==200 else None)
    p.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    p.on('request',lambda r:posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    def capture(name):
        p.locator('#heading').click();p.evaluate('scrollTo(0,0)');p.mouse.move(0,0);p.wait_for_timeout(60)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        expect(p.locator('nav button.selected')).to_have_count(1);expect(p.locator('nav button.selected')).to_have_attribute('aria-current','page')
        if folder:p.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=False);p.screenshot(path=str(folder/f'{w}-{name}-full.png'),full_page=True)
    def home():p.get_by_role('link',name='Aivadir, strona główna',exact=True).click();expect(p.locator('#workspace-dashboard')).to_be_visible()
    def tab(id,visible):
        p.locator('#'+id).click();expect(p.locator(visible)).to_be_visible();expect(p.locator('#'+id)).to_have_attribute('aria-current','page')
    def export(button):
        with p.expect_download() as downloaded:button.click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def core():
        p.locator('#plan').click();return export(p.locator('#export-plan'))
    def board():
        p.locator('#custom-tab').click();expect(p.locator('#custom-workspace')).to_be_visible();return export(p.locator('#custom-export'))
    def plan_selection(id):
        expect(p.locator('#myplan .plan-card:visible')).to_have_count(1)
        expect(p.locator('#myplan .plan-card')).to_have_attribute('data-plan-task',id)
        expect(p.locator(f'[data-plan-choice="{id}"]')).to_have_attribute('aria-pressed','true')
        expect(p.locator('[data-plan-choice][aria-pressed=true]')).to_have_count(1)
        expect(p.locator(f'[data-toggle="{id}"]')).to_be_visible()
    def pick_map(id):
        native=p.locator('#map-choice');button=p.locator(f'[data-map-choice="{id}"]')
        if native.is_visible():native.select_option(id);expect(native).to_have_value(id)
        else:button.focus();button.press('Enter');expect(button).to_have_attribute('aria-pressed','true');expect(button).to_be_focused()
        expect(p.locator(f'#results [data-test="{id}"]')).to_be_visible()
    def report_response():
        r=next(r for r in reversed(responses) if urlsplit(r.url).path=='/api/assessment');return r.json()
    def verify_evidence(report):
        all_marks=p.locator('[data-report-skill]');expect(all_marks).to_have_count(len(report['skills']))
        counts=[sum(s['correct'] for s in report['skills']),sum(s['attempted']-s['correct'] for s in report['skills']),sum(s['total']-s['attempted'] for s in report['skills'])]
        expect(p.locator('.assessment-result-counts strong')).to_have_text([str(x) for x in counts]);before=len(posts)
        for s in report['skills']:
            node=p.locator(f'[data-report-skill="{s["id"]}"]');expect(node.locator('.sample-marks i')).to_have_count(s['total']);expect(node.locator('.sample-marks .correct')).to_have_count(s['correct']);expect(node.locator('.sample-marks .reviewed')).to_have_count(s['attempted']-s['correct'])
            node.focus();node.press('Enter');expect(node).to_have_attribute('aria-pressed','true');expect(p.locator('[data-report-skill][aria-pressed=true]')).to_have_count(1)
            detail=p.locator('#report-skill-detail');expect(detail.locator('h4')).to_have_text(s['label']);expect(detail.locator('.report-skill-stats b')).to_have_text([str(s['correct']),str(s['attempted']-s['correct']),str(s['total']-s['attempted'])]);expect(detail.locator(f'[data-track="{s["id"]}"]')).to_be_visible()
            if s['attempted']==0:expect(detail).to_contain_text('Brak odpowiedzi nie oznacza braku umiejętności')
        assert len(posts)==before,'selecting evidence created network mutation'
        if report['review']:
            p.locator('.assessment-review summary').first.click()
            for i,record in enumerate(report['review']):
                row=p.locator('.assessment-review ol > li').nth(i);expect(row).to_contain_text(record['question'])
                explain=row.locator('.assessment-review-explanation summary');explain.click();expect(row).to_contain_text(record['explanation']);expect(row.locator('.assessment-review-explanation p')).to_be_visible();explain.click()
            p.locator('.assessment-review summary').first.click()
    try:
        p.goto(url,wait_until='networkidle');expect(p.locator('#studio-path')).to_have_attribute('data-focus-id',re.compile('.+'))
        # Actual personal evidence, both outcomes, no automatic history.
        p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        bank=ctx.request.get(url+'/api/assessment').json();limits=bank['samples']['limits'];data=p.locator('#assessment .assessment-data table')
        expect(data.locator('thead th')).to_have_text(limits['columns'])
        assert [row.locator('th,td').all_inner_texts() for row in data.locator('tbody tr').all()]==limits['rows']
        expect(p.locator('#assessment .assessment-option-copy')).to_have_text(limits['choices']);expect(p.locator('.assessment-raw-track')).to_have_count(0)
        p.get_by_role('radio',name='C',exact=True).check();p.get_by_role('button',name='Podsumuj teraz').click();expect(p.locator('[data-action-save]')).to_be_visible()
        home();p.locator('[data-studio-skill="diagnosis"]').click();p.locator('[data-studio-start="diagnosis"]').click();p.locator('[data-assessment=skip]').click()
        expect(p.locator('#assessment [data-focus]')).to_contain_text('Od którego etapu zaczniesz obserwację?');p.locator('#assessment input[name=answer][value="1"]').check()
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/assessment' and r.status==200) as r:p.get_by_role('button',name='Podsumuj teraz').click()
        expect(p.locator('[data-action-save]')).to_be_visible();report=r.value.json();assert report['attempted']==2;verify_evidence(report);capture('report-all-evidence-checked')
        # Card selection and viewing review didn't archive or assign.
        original=core();assert len(original['history']['attempts'])==0 and not original['entries'];assert original['assessment_draft']['answers']['samples']['cycle']==1
        # First recommendation added via actual development control, second via map selection.
        tab('development-tab','.development-focus');expect(p.locator('#development-path')).to_have_attribute('data-focus-id',re.compile('.+'))
        first=p.locator('.development-focus').get_attribute('data-direction-id');p.locator(f'[data-development-add="{first}"]:visible').first.click();plan_selection(first)
        initial=core();assert set(initial['entries'])=={first};assert initial['history']==original['history'] and initial['assessment_draft']['answers']==original['assessment_draft']['answers']
        tab('map','#results');expect(p.locator('[data-map-choice]')).not_to_have_count(0)
        visible_ids=p.locator('[data-map-choice]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.mapChoice)');assert first in visible_ids
        second=next(i for i in visible_ids if i!=first);pick_map(second);expect(p.locator(f'#results [data-add="{second}"]')).to_be_visible()
        p.locator(f'#results [data-add="{second}"]').click();plan_selection(second)
        personal=core();assert set(personal['entries'])=={first,second};assert personal['assessment_draft']['answers']==initial['assessment_draft']['answers'] and personal['history']==initial['history']
        # Select first via keyboard, verify complete actual catalogue task and both row states.
        catalogue=ctx.request.get(url+'/api/catalog').json()['tasks']
        for id in (first,second):
            button=p.locator(f'[data-plan-choice="{id}"]');button.focus();button.press('Space');plan_selection(id);expect(button).to_be_focused()
            detail=p.locator('#myplan .plan-card');task=catalogue[id];expect(detail).to_contain_text(task['duty'] if personal['entries'][id].get('duty') else task['title']);expect(detail).to_contain_text(task['next_step']);expect(detail).to_contain_text(task['success'])
        assert core()==personal
        # Overdue first becomes exact next task, while second remains selected before navigating away.
        p.locator(f'[data-plan-choice="{first}"]').click();p.locator(f'[data-due="{first}"]').fill('2001-01-01');p.locator(f'[data-plan-choice="{second}"]').click();plan_selection(second)
        due=core();assert due['entries'][first]['due']=='2001-01-01';assert due['entries'][second]==personal['entries'][second]
        home();expect(p.locator('#workspace-plan')).to_have_attribute('data-next-id',first);p.locator('[data-workspace-plan]').click();plan_selection(first);expect(p.locator('#myplan .plan-card h3')).to_be_focused()
        # Existing task opened from another module must select exact target even though first row already selected.
        tab('map','#results');pick_map(second);p.locator(f'#results [data-add="{second}"]').click();plan_selection(second);assert core()==due
        tab('development-tab','.development-focus');expect(p.locator('#development-path')).to_have_attribute('data-focus-id',re.compile('.+'))
        selector=p.locator(f'[data-development-focus="{first}"]:visible')
        if selector.count():selector.first.click()
        expect(p.locator('.development-focus')).to_have_attribute('data-direction-id',first)
        p.locator(f'[data-development-add="{first}"]:visible').first.click();plan_selection(first);assert core()==due
        # Change selected second, then open existing first recommendation via Pracownia CTA.
        p.locator(f'[data-plan-choice="{second}"]').click();home();expect(p.locator('#studio-path')).to_have_attribute('data-focus-id',re.compile('.+'))
        target=next(s for s in next(r.json() for r in reversed(responses) if urlsplit(r.url).path=='/api/development')['suggestions'] if s['id']==first)
        p.locator(f'[data-studio-skill="{target["skill_id"]}"]').click()
        select=p.locator('#studio-task-select')
        if select.is_visible():select.select_option(first)
        expect(p.locator(f'[data-studio-plan="{first}"]')).to_be_visible();p.locator(f'[data-studio-plan="{first}"]').click();plan_selection(first);assert core()==due
        capture('plan-two-explicit-selected')
        # Completion is an explicit action only; next card and progress update for real.
        p.locator(f'[data-toggle="{first}"]').click();expect(p.locator(f'[data-toggle="{first}"]')).to_have_attribute('aria-pressed','true');updated=core();assert updated['entries'][first]['done'] and not updated['entries'][second]['done']
        assert {k:v for k,v in updated.items() if k!='entries'}=={k:v for k,v in due.items() if k!='entries'}
        home();expect(p.locator('#workspace-plan')).to_have_attribute('data-next-id',second);p.locator('[data-workspace-plan]').click();plan_selection(second)
        # Simulated suggest failure must show genuine unavailable, and a retry real data with no side effect on archived/context data.
        tab('map','#results');path='**/api/suggest';p.route(path,lambda route:route.abort('failed'))
        # Select a different allowed filter (actual user preference change), then restore deliberately.
        prior=p.locator('#sector').input_value();candidate=next(v for v in p.locator('#sector option').evaluate_all('(nodes)=>nodes.map(n=>n.value)') if v!=prior)
        p.locator('#sector').select_option(candidate);expect(p.locator('#pm-retry-suggest')).to_be_visible();expect(p.locator('[data-map-choice]')).to_have_count(0);p.unroute(path);p.locator('#pm-retry-suggest').click()
        p.locator('#sector').select_option(prior);expect(p.locator('[data-map-choice]')).not_to_have_count(0);p.wait_for_timeout(100)
        assert core()==updated,'retry or navigation changed personal data outside explicit temporary filter'
        assert board()['tasks']==[]
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all('history' not in body for _,body in posts if isinstance(body,dict))
        print(f'{w}px: exact report evidence + explanations, 2 plan tasks and cross-view links, explicit completion, real filter retry, no automatic data changes or overflow',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,required=True);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path);parser.add_argument('--width',type=int,action='append',choices=[390,768,1440])
    a=parser.parse_args();folder=a.screenshots
    if folder:folder.mkdir(parents=True,exist_ok=True)
    with serve(a.checkout.resolve()) as url,sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=a.chromium or None)
        try:
            for w in a.width or (1440,768,390):run_browser(b,url,w,folder)
        finally:b.close()
