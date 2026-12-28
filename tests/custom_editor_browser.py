"""First-time own-task editing, real evidence and voluntary board transitions."""
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from workspace_browser import serve

TITLE='Kontrola wyników czujnika'
DESCRIPTION='Porównaj trzy przykładowe odczyty z zakresem referencyjnym.'
SUCCESS='Tabela trzech odczytów z jednostkami i oznaczeniem każdego odchylenia.'

def run(browser,url,width,folder,geometry_only=False):
    height=900 if width>1000 else 844
    ctx=browser.new_context(viewport={'width':width,'height':height},has_touch=width<=390,accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    posts=[];responses=[];errors=[];foreign=[];bad=[];prompts=[];geometries={}
    def request(r):
        if r.method=='POST': posts.append((urlsplit(r.url).path,r.post_data_json))
        if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc:foreign.append(r.url)
    def response(r):
        if r.status>=400:bad.append((r.status,r.url))
        if urlsplit(r.url).path=='/api/custom/match' and r.status==200:responses.append(r)
    page.on('request',request);page.on('response',response);page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:(prompts.append(d.type),d.accept()))
    l=page.locator
    def click(selector):
        if width<=390:l(selector).tap()
        else:l(selector).click()
    def match():
        expect(l('#custom-match-status')).to_contain_text('Dopasowanie aktualne')
        return responses[-1].json()
    def capture(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if folder:page.screenshot(path=str(folder/f'{width}-{name}.png'),animations='disabled')
        if l('#custom-dialog').is_visible():
            geometries[name]=page.evaluate("""()=>{
                const f=document.querySelector('.custom-form-fields'),d=document.querySelector('#custom-dialog');
                const r=f.getBoundingClientRect();
                return {bodyHeight:f.clientHeight,scrollHeight:f.scrollHeight,scrollTop:f.scrollTop,
                   bodyWidth:f.clientWidth,scrollWidth:f.scrollWidth,dialogWidth:d.clientWidth,
                   requiredFullyVisible:[...f.querySelectorAll('[required]')].filter(e=>e.checkVisibility()).map(e=>[e.id,e.getBoundingClientRect().bottom<=r.bottom&&e.getBoundingClientRect().top>=r.top])}
            }""")
            assert geometries[name]['scrollWidth']<=geometries[name]['bodyWidth']+1,(width,name,geometries[name])
    def home():
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        expect(l('#workspace-dashboard')).to_be_visible()
    def archive(button):
        with page.expect_download() as downloading:click(button)
        return json.loads(downloading.value.path().read_text())
    def board_snapshot():return archive('#custom-export')
    def disclosure(selector):
        summary=l(selector+'>summary')
        if l(selector).get_attribute('open') is None:
            if width>390:summary.focus();page.keyboard.press('Enter')
            else:summary.tap()
        expect(l(selector)).to_have_attribute('open','')
    try:
        page.goto(url);expect(l('#field-next')).to_be_visible()
        click('[data-workspace-custom=""]');expect(l('#custom-title')).to_be_focused()
        capture('editor')
        # Opening a neutral form and the optional examples do not create or alter data.
        if geometry_only:
            l('#custom-title').fill(TITLE);l('#custom-description').fill(DESCRIPTION);l('#custom-success').fill(SUCCESS)
            l('#custom-skill').select_option('precision')
            if l('.custom-editor-additional').count():disclosure('.custom-editor-additional')
            l('#custom-secondary-1').select_option('diagnosis');l('#custom-minutes').fill('45')
            l('#custom-task-status').select_option('planned');capture('editor-filled')
            click('#custom-save');match()
            if folder:(folder/f'{width}-board-v1.json').write_text(json.dumps(board_snapshot(),ensure_ascii=False,indent=2))
            return
        for selector in ('#custom-title','#custom-description','#custom-success','#custom-skill'):
            expect(l(selector)).to_have_value('')
        assert l('#custom-skill').get_attribute('required')==''
        if width==1440:assert geometries['editor']['scrollHeight']<=geometries['editor']['bodyHeight']+1
        if width<=390:
            expect(l('.custom-editor-additional')).not_to_have_attribute('open','')
            assert geometries['editor']['scrollHeight']<850
            assert dict(geometries['editor']['requiredFullyVisible'])['custom-skill']
            for selector in ('#custom-title','#custom-description','#custom-success','#custom-skill','#custom-minutes','#custom-task-status',
                             '#custom-sector','.custom-editor-onsite','.custom-editor-example>summary','.custom-editor-additional>summary','#custom-save','#custom-cancel','#custom-close'):
                assert l(selector).evaluate('(n)=>n.getBoundingClientRect().height>=44'),(width,selector,l(selector).bounding_box())
        # A purely opened new form isn't unsaved work and doesn't trigger beforeunload.
        disclosure('.custom-editor-example');expect(l('.custom-editor-example .custom-editor-example-line').last).to_contain_text('3 wyniki')
        capture('example');n=len(prompts)
        page.reload(wait_until='domcontentloaded');expect(l('#custom-create')).to_be_visible()
        assert len(prompts)==n
        click('#custom-create');expect(l('#custom-title')).to_be_focused()
        if width>=768:
            for next_field in ['#custom-description','#custom-success','.custom-editor-example>summary','#custom-skill']:
                page.keyboard.press('Tab');expect(l(next_field)).to_be_focused()
        start=len(posts)
        l('#custom-title').fill(TITLE);l('#custom-description').fill(DESCRIPTION);l('#custom-success').fill(SUCCESS)
        click('#custom-save')
        expect(l('#custom-skill')).to_be_focused();expect(l('#custom-form-error')).to_contain_text('Wybierz główną')
        assert len(posts)==start and l('.custom-task').count()==0
        capture('choose-skill')
        l('#custom-skill').select_option('precision')
        l('#custom-title').fill('   ');click('#custom-save')
        expect(l('#custom-title')).to_be_focused();expect(l('#custom-title')).to_have_attribute('aria-invalid','true')
        expect(l('#custom-form-error')).to_contain_text('Wpisz tytuł')
        assert len(posts)==start and l('.custom-task').count()==0
        l('#custom-title').fill(TITLE)
        l('#custom-minutes').fill('45')
        l('#custom-sector').select_option('energy')
        l('#custom-task-status').select_option('available')
        disclosure('.custom-editor-additional')
        if width<=390:
            for control in l('.custom-editor-additional :is(select,button)').all():
                assert control.evaluate('(n)=>n.getBoundingClientRect().height>=44'),(width,'optional tap target')
        l('#custom-secondary-1').select_option('diagnosis')
        expect(l('#custom-secondary-2 option[value=diagnosis]')).to_be_disabled()
        expect(l('#custom-secondary-2 option[value=precision]')).to_be_disabled()
        click('[data-custom-topic=data]');expect(l('#custom-extra-count')).to_have_text('2')
        l('#custom-editor-conditions').scroll_into_view_if_needed();capture('editor-filled')
        click('#custom-save');expect(l('#custom-dialog')).to_be_hidden()
        report=match()
        assert report['matches'][0]['category']=='explore' and report['matches'][0]['status']=='available'
        assert report['matches'][0]['skills'][0]['attempted']==0
        expect(l('#custom-inspector-title')).to_have_text(TITLE)
        expect(l('.cwi-objective')).to_contain_text(DESCRIPTION);expect(l('.cwi-objective')).to_contain_text(SUCCESS)
        task_id=l('.custom-task').get_attribute('data-custom-id')
        l('#custom-inspector').scroll_into_view_if_needed();capture('empty-evidence')
        # Voluntary status changes do not become assessment results.
        click('#custom-inspector-next');match()
        expect(l('.custom-task')).to_have_attribute('data-status','planned')
        home();expect(l('#workspace-own')).to_have_attribute('data-planned','1')
        expect(l('#field-next')).to_contain_text(TITLE);expect(l('#workspace-plan')).to_have_attribute('data-total','0')
        capture('home-planned')
        # Real correct answer in the app, no injected profile/history.
        click('[data-studio-skill=precision]');click('[data-studio-start=precision]')
        # Domain route starts with self-description; skipping doesn't count as observed proof.
        if not l('#assessment input[name=answer][value="2"]').is_visible():raise AssertionError('Expected ordinary assessment form')
        click('[data-assessment=skip]')
        expect(l('#assessment [data-focus]')).to_be_visible()
        page.get_by_role('radio',name='C',exact=True).check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        click('#custom-tab');report=match()
        row=next(m for m in report['matches'] if m['id']==task_id)
        evidence=next(s for s in row['skills'] if s['id']=='precision')
        assert evidence['attempted']==1 and evidence['correct']==1 and row['category']!='strength',row
        expect(l('[data-inspector-skill=precision]')).to_have_attribute('data-correct','1')
        l('#custom-inspector').scroll_into_view_if_needed();capture('real-evidence')
        click('#custom-inspector-options-toggle');click('#custom-inspector-edit')
        expect(l('#custom-title')).to_have_value(TITLE)
        expect(l('#custom-skill')).to_have_value('precision')
        expect(l('#custom-secondary-1')).to_have_value('diagnosis')
        expect(l('#custom-task-status')).to_have_value('planned')
        expect(l('[data-custom-topic=data]')).to_have_attribute('aria-pressed','true')
        expect(l('#custom-extra-count')).to_have_text('2')
        l('#custom-minutes').fill('30');click('#custom-save');match()
        # Edit preserves identifiers, local content and status.
        board=board_snapshot();item=board['tasks'][0]
        assert item==dict(id=task_id,title=TITLE,description=DESCRIPTION,success=SUCCESS,skill_id='precision',
            secondary_skill_ids=['diagnosis'],sector='energy',minutes=30,onsite=False,topics=['data'],status='planned'),item
        click('#custom-copy-confirm')
        click('#custom-inspector-next');match()
        expect(l('.custom-task')).to_have_attribute('data-status','done')
        home();expect(l('#workspace-own')).to_have_attribute('data-done','1')
        expect(l('#workspace-history')).to_have_attribute('data-count','1')
        expect(l('#workspace-history')).to_have_attribute('data-correct','1')
        expect(l('#workspace-plan')).to_have_attribute('data-total','0')
        capture('home-done')
        click('#custom-tab');match();expect(l('#custom-copy-note')).to_contain_text('Zmiany bez kopii')
        # Strict parser remains local, does not transmit malformed input.
        prev=len(posts)
        page.locator('#custom-import-file').set_input_files({'name':'duplicate.json','mimeType':'application/json','buffer':b'{"version":1,"version":1,"tasks":[]}'})
        expect(l('#custom-operation-status')).to_contain_text('powtórzone pole')
        assert len(posts)==prev and l('.custom-task').count()==1
        # The match payload never sends free-form data, including after edit/done.
        custom_posts=[body for path,body in posts if path=='/api/custom/match']
        assert len(custom_posts)>=4
        for body in custom_posts:
            assert set(body)=={'profile','answers','board','bank_version','method_version'}
            assert body['board']['version']=='custom.requirements.v1'
            for task in body['board']['tasks']:
                assert set(task)=={'id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'}
            assert all(value not in json.dumps(body,ensure_ascii=False) for value in (TITLE,DESCRIPTION,SUCCESS))
        # Old schema v1 file, exported by an earlier release, must load and
        # retain its chosen competence; cancelling either way preserves state.
        legacy=json.loads((Path(__file__).parent/'fixtures/custom-editor-board-v1.json').read_text())
        l('#custom-import-file').set_input_files({'name':'legacy-v1.json','mimeType':'application/json','buffer':json.dumps(legacy).encode()})
        expect(l('#custom-operation-status')).to_contain_text('Wczytano tablicę')
        match()
        assert board_snapshot()==legacy
        click('#custom-inspector-options-toggle');click('#custom-inspector-edit')
        expect(l('#custom-skill')).to_have_value('precision')
        expect(l('#custom-secondary-1')).to_have_value('diagnosis')
        expect(l('#custom-task-status')).to_have_value('planned')
        l('#custom-minutes').fill('88')
        click('#custom-cancel');expect(l('#custom-dialog')).to_be_hidden()
        expect(l('#custom-inspector-edit')).to_be_focused()
        click('#custom-inspector-edit');expect(l('#custom-minutes')).to_have_value('45')
        l('#custom-title').fill('Nie zapisywać');page.keyboard.press('Escape')
        expect(l('#custom-dialog')).to_be_hidden();expect(l('#custom-inspector-edit')).to_be_focused()
        assert board_snapshot()==legacy
        click('#custom-inspector-edit');l('#custom-minutes').fill('25');click('#custom-save');match()
        restored=board_snapshot();assert restored['tasks'][0]=={**legacy['tasks'][0],'minutes':25}
        capture('legacy-edit')
        assert not errors and not bad and not foreign,(errors,bad,foreign)
        assert not ctx.cookies() and page.evaluate('localStorage.length+sessionStorage.length===0')
        print(f'{width}: editor {geometries["editor"]["scrollHeight"]}/{geometries["editor"]["bodyHeight"]}, choice required, example unfilled, real evidence, voluntary status, local backup/privacy PASS',flush=True)
    finally:
        if folder:(folder/f'{width}-geometry.json').write_text(json.dumps(geometries,ensure_ascii=False,indent=2))
        ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,default=Path(__file__).resolve().parents[1]);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path);parser.add_argument('--width',type=int,action='append');parser.add_argument('--geometry-only',action='store_true');args=parser.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in args.width or (390,1440):run(browser,url,width,args.screenshots,args.geometry_only)
        finally:browser.close()
