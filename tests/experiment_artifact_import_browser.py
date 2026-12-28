"""Portable JSON result entry. Local only until a distinct, explicit server check."""
import argparse,hashlib,json,time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect,Error
from workspace_browser import serve

def run(browser,base,width,folder):
    context=browser.new_context(viewport={'width':width,'height':900 if width>1000 else 844},has_touch=width<=390,accept_downloads=True,locale='pl-PL')
    page=context.new_page();page.set_default_timeout(12000)
    l=page.locator;posts=[];errors=[];foreign=[];bad=[]
    page.on('request',lambda r:posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    page.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(base).netloc else None)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
    def artifact(project,values):
        return {'version':'experiments.v1','project_id':project,'values':values}
    def raw(project,values):return json.dumps(artifact(project,values),ensure_ascii=False)
    def snapshot(card):
        return card.locator('[data-experiment-value]').evaluate_all("""nodes=>nodes.map(n=>[
            n.dataset.experimentValue,n.value,n.disabled,
            !!document.querySelector('[data-experiment-null="'+n.dataset.experimentValue+'"]')?.checked
        ])""")
    def check_posts():return [(p,b) for p,b in posts if p.startswith('/api/experiments/') and p.endswith('/check')]
    def tap(locator):
        if width<=390:locator.tap()
        else:locator.click()
    def shot(name,element=None):
        if element:element.scroll_into_view_if_needed()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if folder:page.screenshot(path=str(folder/f'{width}-{name}.png'),animations='disabled')
    def export_plan():
        l('#plan').click()
        with page.expect_download() as downloaded:l('#export-plan').click()
        return json.loads(downloaded.value.path().read_text())
    def enter():
        l('#lab').click();page.get_by_role('button',name='Projekty',exact=True).click()
        expect(l('[data-experiment-id]')).to_be_visible()
    def project(project,area):
        card=l(f'[data-experiment-id={project}]')
        if not card.count():
            button=l(f'[data-experiment-item={project}]:visible')
            if not button.count():tap(l(f'[data-experiment-browse={area}]:visible'))
            tap(button);expect(card).to_be_visible()
        details=card.locator('[data-experiment-check]')
        if details.get_attribute('open') is None:tap(details.locator(':scope > summary'))
        return card
    def open_import(card):
        panel=card.locator('[data-experiment-artifact-panel]')
        if not panel.is_visible():
            tap(card.locator('[data-experiment-artifact-open]'));expect(card.locator('[data-experiment-artifact-text]')).to_be_focused()
        expect(panel).to_be_visible()
        return panel
    def validate_text(card,xml):
        panel=open_import(card)
        area=panel.locator('[data-experiment-artifact-text]');area.fill(xml)
        tap(panel.locator('[data-experiment-artifact-validate]'))
        return panel
    def import_file(card,name,contents):
        panel=open_import(card)
        panel.locator('[data-experiment-artifact-file]').set_input_files({'name':name,'mimeType':'application/json','buffer':contents})
        return panel
    def apply(card,panel):
        before=len(posts);tap(panel.locator('[data-experiment-artifact-apply]'))
        expect(panel).to_be_hidden()
        expect(card.locator('.xp-check-status')).to_contain_text('Import nie wysłał danych')
        assert len(posts)==before,posts[before:]
    def check(card,key,values):
        before=len(check_posts())
        with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==f'/api/experiments/{key}/check') as got:
            tap(card.locator('[data-experiment-submit]'))
        result=got.value;assert result.status==200
        assert result.request.post_data_json=={'version':'experiments.v1','values':values}
        assert len(check_posts())==before+1
        expect(card.locator('[data-experiment-results] h3')).to_be_visible()
        return result.json()
    def source(card,key):
        details=card.locator('.xp-source-tools')
        if details.get_attribute('open') is None:tap(details.locator('summary'))
        with page.expect_download() as downloaded:tap(card.locator('[data-experiment-source-download]'))
        document=json.loads(downloaded.value.path().read_text());assert document['project_id']==key
        tap(details.locator('summary'));return document
    def reject(card,panel,contains,prior,posts_before):
        expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text(contains)
        expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text('Bieżące pola pozostają bez zmian')
        expect(panel.locator('[data-experiment-artifact-apply]')).to_be_hidden()
        assert snapshot(card)==prior
        assert len(posts)==posts_before
    try:
        # Seed genuine personal state and verify that the local artifact import
        # never enters the personal plan or history.
        page.goto(base);expect(l('#field-next')).to_be_visible()
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru',exact=True).click()
        page.get_by_role('radio',name='C',exact=True).check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        expect(l('[data-action-save]')).to_be_disabled()
        baseline=export_plan();enter()
        card=project('clean-table','diagnosis')
        card.locator('[data-experiment-value=r01-status]').select_option('v0')
        card.locator('[data-experiment-value=total-mg]').fill('17')
        prior=snapshot(card)
        check(card,'clean-table',{'r01-status':'accepted','total-mg':17})
        old_result=card.locator('[data-experiment-results]').inner_text()
        posts_before=len(posts)
        panel=open_import(card)
        # Discover the exact empty wrapper and public field identifiers without
        # prefilled answers. The guide exposes allowed types, not answer keys.
        tap(panel.locator('.xp-artifact-guide summary'))
        assert json.loads(panel.locator('.xp-artifact-guide pre').inner_text())==artifact('clean-table',{})
        expect(panel.locator('.xp-artifact-keys')).to_contain_text('accepted-count')
        assert 'expected' not in panel.locator('.xp-artifact-guide').inner_text()
        assert len(posts)==posts_before and snapshot(card)==prior
        area=panel.locator('[data-experiment-artifact-text]');area.focus();area.press('Enter')
        assert len(posts)==posts_before and snapshot(card)==prior
        if width<=390:
            for node in panel.locator('button:visible,summary:visible,textarea:visible').all():
                assert node.evaluate('(n)=>n.getBoundingClientRect().height>=44')
        shot('template',panel.locator('.xp-artifact-guide summary'))
        tap(panel.locator('.xp-artifact-guide summary'))
        # Every invalid input must leave even a previously verified draft/result
        # completely intact and cause zero HTTP. Escaped duplicate names are
        # not allowed to overwrite another answer.
        good=raw('clean-table',{'r01-status':'invalid','total-mg':0})
        invalid=[
            ('{','Nieprawidłowy JSON'),
            (raw('workflow-trace',{'r01-status':'invalid'}),'Inny projekt'),
            (json.dumps({**artifact('clean-table',{}),'version':'experiments.v0'}),'Inny projekt'),
            (json.dumps({'version':'experiments.v1','project_id':'clean-table','sources':[]}),'wyłącznie pól'),
            (json.dumps({**artifact('clean-table',{}),'profile':{}}),'wyłącznie pól'),
            (json.dumps(artifact('clean-table',[])),'obiektem JSON'),
            (raw('clean-table',{'r01-status':'accepted','unknown':'x'}),'nieznane pole'),
            (raw('clean-table',{'__proto__':'x'}),'nieznane pole'),
            (raw('clean-table',{'total-mg':'0'}),'Nieprawidłowy typ'),
            (raw('clean-table',{'total-mg':False}),'Nieprawidłowy typ'),
            (raw('clean-table',{'total-mg':None}),'Nieprawidłowy typ'),
            (raw('clean-table',{'total-mg':1.25}),'Nieprawidłowy typ'),
            (raw('clean-table',{'total-mg':1000001}),'Nieprawidłowy typ'),
            (raw('clean-table',{'r01-status':'ACCEPTED'}),'Nieprawidłowy typ'),
            ('{"version":"experiments.v1","version":"experiments.v1","project_id":"clean-table","values":{}}','powtórzone pole'),
            (r'{"version":"experiments.v1","project_id":"clean-table","values":{"r01-status":"accepted","\u007201-status":"invalid"}}','powtórzone pole'),
            (raw('clean-table',{'x'+str(i):0 for i in range(33)}),'32 pola'),
            (' '*17000,'16 KiB'),
        ]
        for malformed,msg in invalid:
            panel=validate_text(card,malformed);reject(card,panel,msg,prior,posts_before)
            expect(panel.locator('[data-experiment-artifact-text]')).to_have_attribute('aria-invalid','true')
            notice=panel.locator('[data-experiment-artifact-status]').inner_text()
            if msg=='Inny projekt':assert 'workflow-trace' not in notice and 'experiments.v0' not in notice
            if msg=='nieznane pole':assert 'unknown' not in notice and '__proto__' not in notice
            assert card.locator('[data-experiment-results]').inner_text()==old_result
        # Unsafe or oversized local files are checked before parsing/loading.
        panel=import_file(card,'too-big.json',b'x'*17000);reject(card,panel,'16 KiB',prior,posts_before)
        panel=import_file(card,'bad-utf8.json',b'{"version":"\xff"}');reject(card,panel,'UTF-8',prior,posts_before)
        # Valid format preview is not permission to change the existing draft.
        panel=validate_text(card,good)
        expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text('Format poprawny: 2 z 11 pól')
        expect(panel.locator('[data-experiment-artifact-apply]')).to_be_focused()
        assert snapshot(card)==prior and len(posts)==posts_before
        shot('preview',panel.locator('[data-experiment-artifact-apply]'))
        tap(panel.locator('[data-experiment-artifact-cancel]'));expect(panel).to_be_hidden()
        expect(card.locator('[data-experiment-artifact-open]')).to_be_focused()
        assert snapshot(card)==prior and len(posts)==posts_before
        # A changed text invalidates the previously validated candidate.
        panel=validate_text(card,good)
        panel.locator('[data-experiment-artifact-text]').fill('{')
        expect(panel.locator('[data-experiment-artifact-apply]')).to_be_hidden()
        assert snapshot(card)==prior
        panel=validate_text(card,good);apply(card,panel)
        expect(card.locator('[data-experiment-value=r01-status]')).to_have_value('v3')
        expect(card.locator('[data-experiment-value=total-mg]')).to_have_value('0')
        expect(card.locator('[data-experiment-value=r02-status]')).to_have_value('')
        expect(card.locator('[data-experiment-results]')).to_be_empty()
        assert len(posts)==posts_before
        check(card,'clean-table',{'r01-status':'invalid','total-mg':0})
        shot('applied-in-form',card.locator('[data-experiment-value=r01-status]'))
        # A real local Python file built from downloaded public UTF-8 data.
        card=project('checksum-manifest','precision')
        sources=source(card,'checksum-manifest')
        result={}
        for name,value,declared in sources['sources'][0]['rows']:
            digest=hashlib.sha256(value.encode('utf-8')).hexdigest()
            result[name+'-sha256']=digest;result[name+'-matches']=digest==declared
        assert len(result)==8 and all(len(v)==64 for k,v in result.items() if k.endswith('-sha256'))
        first='notes-sha256';card.locator(f'[data-experiment-value={first}]').fill('0'*64)
        # Actual first-party check fulfilled by server, but held in browser.
        held=[]
        def hold(route):held.append((route,route.fetch()))
        path='**/api/experiments/checksum-manifest/check'
        page.route(path,hold,times=1);tap(card.locator('[data-experiment-submit]'))
        deadline=time.monotonic()+6
        while not held and time.monotonic()<deadline:page.wait_for_timeout(20)
        assert len(held)==1
        post_count=len(posts)
        # Reject malformed digest including uppercase and too-short. Existing
        # in-flight check and earlier values remain unaffected until Apply.
        before_hash=snapshot(card)
        for digest in ['A'*64,'a'*63,'a'*65,'abc',' '+result[first]]:
            panel=validate_text(card,raw('checksum-manifest',{first:digest}))
            reject(card,panel,'Nieprawidłowy typ',before_hash,post_count)
        panel=import_file(card,'python-result.json',raw('checksum-manifest',result).encode())
        expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text('Wczytano lokalny tekst')
        assert json.loads(panel.locator('[data-experiment-artifact-text]').input_value())==artifact('checksum-manifest',result)
        tap(panel.locator('[data-experiment-artifact-validate]'))
        expect(panel.locator('[data-experiment-artifact-status]')).to_contain_text('Format poprawny: 8 z 8 pól')
        assert snapshot(card)==before_hash and len(posts)==post_count
        apply(card,panel);assert len(posts)==post_count
        route,response=held.pop()
        try:route.fulfill(response=response)
        except Error as e:
            if not any(w in str(e).lower() for w in ('aborted','handled','interception','no resource','canceled','cancelled','closed','invalid')):raise
        finally:response.dispose()
        page.unroute(path);page.wait_for_timeout(100)
        expect(card.locator('[data-experiment-results]')).to_be_empty() # old check discarded
        for key,value in result.items():
            field=card.locator(f'[data-experiment-value={key}]')
            expect(field).to_have_value('v0' if value is True else 'v1' if value is False else value)
        assert all(r['state']=='match' for r in check(card,'checksum-manifest',result)['checks'])
        shot('real-python-result',card.locator('[data-experiment-check-field=notes-sha256]'))
        # Boolean false and integer zero are real values; absence is distinct.
        card=project('minimal-projection','precision');prior=snapshot(card)
        inputs={'record-id-keep':True,'local-note-keep':False,'verified-value':False,'duration-value':0}
        panel=validate_text(card,raw('minimal-projection',inputs));apply(card,panel)
        expect(card.locator('[data-experiment-value=local-note-keep]')).to_have_value('v1')
        expect(card.locator('[data-experiment-value=verified-value]')).to_have_value('v1')
        expect(card.locator('[data-experiment-value=duration-value]')).to_have_value('0')
        expect(card.locator('[data-experiment-value=kind-value]')).to_have_value('')
        check(card,'minimal-projection',inputs)
        bool_prior=snapshot(card);bool_posts=len(posts)
        for malformed in ('false',0,None):
            panel=validate_text(card,raw('minimal-projection',{'verified-value':malformed,'duration-value':17}))
            reject(card,panel,'Nieprawidłowy typ',bool_prior,bool_posts)
        tap(panel.locator('[data-experiment-artifact-cancel]'))
        # Nullable number is represented by explicit checkbox, not zero or
        # a missing field. Unchecking imported null never revives older text.
        card=project('counter-reset','systems')
        card.locator('[data-experiment-value=s2-increment]').fill('99')
        inputs={'s2-increment':None,'s3-increment':0,'observed-total':0}
        panel=validate_text(card,raw('counter-reset',inputs));apply(card,panel)
        expect(card.locator('[data-experiment-null=s2-increment]')).to_be_checked()
        expect(card.locator('[data-experiment-value=s2-increment]')).to_be_disabled()
        expect(card.locator('[data-experiment-value=s3-increment]')).to_have_value('0')
        expect(card.locator('[data-experiment-value=s4-increment]')).to_have_value('')
        check(card,'counter-reset',inputs)
        card.locator('[data-experiment-null=s2-increment]').uncheck()
        expect(card.locator('[data-experiment-value=s2-increment]')).to_have_value('')
        # Nullable token, and distinct omission, in a different project.
        card=project('temporal-join','diagnosis')
        inputs={'o1-revision':None,'o2-revision':'A','unmatched-count':0}
        panel=validate_text(card,raw('temporal-join',inputs));apply(card,panel)
        expect(card.locator('[data-experiment-value=o1-revision]')).to_have_value('null')
        expect(card.locator('[data-experiment-value=o3-revision]')).to_have_value('')
        check(card,'temporal-join',inputs)
        prior=snapshot(card);post_count=len(posts)
        # Explicit empty artifact is legal but still requires confirmation.
        panel=validate_text(card,raw('temporal-join',{}))
        expect(panel.locator('[data-experiment-artifact-apply]')).to_be_visible()
        assert snapshot(card)==prior and len(posts)==post_count
        tap(panel.locator('[data-experiment-artifact-cancel]'))
        assert snapshot(card)==prior
        panel=validate_text(card,raw('temporal-join',{}));apply(card,panel)
        assert all(rawvalue=='' and not disabled and not nullable for _,rawvalue,disabled,nullable in snapshot(card))
        assert len(posts)==post_count
        # A validated import is scoped to the current detail: navigating away
        # discards the candidate, preserves previously applied local fields.
        card=project('minimal-projection','precision');prior=snapshot(card)
        panel=validate_text(card,raw('minimal-projection',{'duration-value':42}))
        expect(panel.locator('[data-experiment-artifact-apply]')).to_be_visible()
        project('workflow-trace','systems')
        card=project('minimal-projection','precision')
        expect(card.locator('[data-experiment-artifact-panel]')).to_be_hidden()
        assert snapshot(card)==prior
        assert export_plan()==baseline
        l('#custom-tab').click();expect(l('.custom-task')).to_have_count(0)
        assert not errors and not bad and not foreign,(errors,bad,foreign)
        assert not context.cookies() and page.evaluate('localStorage.length+sessionStorage.length===0')
        assert all(set(body)=={'version','values'} for path,body in check_posts())
        print(f'{width}: local JSON template, 28 invalid inputs, explicit confirm/cancel, real Python hashes, false/0/null/missing, old check discard, exact personal export and zero auto POST PASS',flush=True)
    finally:context.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path);parser.add_argument('--width',type=int,action='append');args=parser.parse_args()
    if args.screenshots:args.screenshots.mkdir(exist_ok=True,parents=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in args.width or (390,1440):run(browser,url,width,args.screenshots)
        finally:browser.close()
