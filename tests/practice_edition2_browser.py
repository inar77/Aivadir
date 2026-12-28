"""New short practice through ordinary UI, actual app servers and public sources."""
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,sys,tempfile
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_practice_edition2 import source_solution,EXPECTED_V2


def start(page,url):
    page.goto(url+'/?practice-review=0');page.locator('#lab').click();expect(page.locator('#practice-focus')).to_be_visible()


def select(page,k,i,title=None):
    mobile=page.locator('#practice-select')
    if mobile.is_visible():mobile.select_option(k)
    else:page.locator(f'[data-practice-id="{k}"]').click()
    if title:expect(page.locator('#practice-focus')).to_have_text(title)
    page.locator('#practice-variant').select_option(str(i));expect(page.locator('#practice-variant')).to_have_value(str(i))
    expect(page.locator('#practice-choices')).to_be_visible()


def submit(page,j,want):
    page.locator(f'input[name=practice-choice][value="{j}"]').check();page.locator('#practice-check').click()
    expect(page.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź' if want else 'Wróć do rozwiązania')


def run(browser,url,width,shots):
    ctx=browser.new_context(viewport={'width':width,'height':910 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000);errors=[];http=[];calls=[];foreign=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:http.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));page.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    def shot(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if shots:page.screenshot(path=str(shots/f'{width}-{name}.png'),full_page=True,animations='disabled')
    def export():
        page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible()
        with page.expect_download() as downloaded:page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.json';downloaded.value.save_as(p);return json.loads(p.read_text())
    def assert_source(body):
        diagram=page.locator('#practice-data-diagram');table=page.locator('#practice-data-table');expect(diagram).to_be_visible();expect(table).to_be_hidden()
        # Every raw datum is present in the drawing; compare exact table too.
        text=diagram.inner_text()
        assert all(cell in text for row in body['rows'] for cell in row),(body['id'],body['variant'],text,body['rows'])
        page.locator('[data-practice-view="table"]').click();expect(table).to_be_visible();expect(diagram).to_be_hidden()
        assert [r.locator('td').all_inner_texts() for r in table.locator('tbody tr').all()]==body['rows']
        expect(table.locator('thead th')).to_have_text(body['columns'])
        page.locator('[data-practice-view="diagram"]').click();expect(diagram).to_be_visible()
        assert page.locator('.lab-choice-text').all_inner_texts()==body['choices']
        expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
        expect(page.locator('.practice-local-label')).to_contain_text('Edycja 2 ćwiczeń')
        expect(page.locator('#practice-feedback')).to_be_empty()
        expect(page.locator('#practice-check')).to_be_disabled()
    try:
        page.goto(url+'/?practice-review=0',wait_until='networkidle')
        # Deliberately create a nonempty synthetic user history and plan through
        # the ordinary assessment UI. Short practice must not touch either.
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();page.get_by_role('radio',name='C',exact=True).check();page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click();page.locator('[data-assign]:visible').first.click();baseline=export();assert len(baseline['entries'])==len(baseline['history']['attempts'])==1
        page.locator('#lab').click();expect(page.locator('.practice-local-label')).to_contain_text('Edycja 2 ćwiczeń')
        catalog=ctx.request.get(url+'/api/practice?edition=2').json();assert catalog['version']=='practice-v2';expected=[]
        for item in catalog['exercises']:
            k=item['id']
            for i in range(3):
                select(page,k,i,item['title']);body=ctx.request.get(f'{url}/api/practice/{k}?variant={i}&edition=2').json();a,detail=source_solution(body);assert a==EXPECTED_V2[k][i]
                assert_source(body)
                if i==2 or k=='handover-check' and i==0:shot(f'{k}-{i+1}-bez-wyboru')
                wrong=(a+1)%3;submit(page,wrong,False);expect(page.locator('#practice-feedback')).to_contain_text(body['choices'][a]);expected.append((f'{url}/api/practice/{k}/check?edition=2',dict(version='practice-v2',variant=i,choice=wrong)))
                page.locator('#practice-repeat').click();expect(page.locator('#practice-check')).to_be_disabled();expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
                submit(page,a,True);expected.append((f'{url}/api/practice/{k}/check?edition=2',dict(version='practice-v2',variant=i,choice=a)))
                if i==2 and k in ('diagnosis-delay','handover-check'):shot(f'{k}-wyjasnienie')
        sent=[(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u];assert sent==expected,(sent,expected)
        assert all('edition=2' in u for m,u,_ in calls if '/api/practice' in u),calls
        # Mixed GET: the old prompt for the same family/variant is not safe to
        # render after v2 catalog negotiation. An explicit reload starts empty.
        old=ctx.request.get(url+'/api/practice/diagnosis-delay?variant=2').json();target='**/api/practice/diagnosis-delay?variant=2&edition=2'
        select(page,'diagnosis-delay',0,catalog['exercises'][0]['title'])
        old_prompt=lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(old));page.route(target,old_prompt)
        page.locator('#practice-variant').select_option('2');expect(page.locator('#practice-retry')).to_be_visible();expect(page.locator('input[name=practice-choice]')).to_have_count(0)
        page.unroute(target,old_prompt);page.locator('#practice-retry').click();expect(page.locator('#practice-variant')).to_have_value('2');expect(page.locator('#practice-choices')).to_be_visible()
        expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0);expect(page.locator('.practice-local-label')).to_contain_text('Edycja 2 ćwiczeń')
        # The old response can be a genuine success with the exact same
        # selected option; its version alone is still sufficient to reject it.
        select(page,'diagnosis-delay',0);old_success=ctx.request.post(url+'/api/practice/diagnosis-delay/check',data=dict(version='practice-v1',variant=0,choice=1)).json();assert old_success['correct']
        answer_target='**/api/practice/diagnosis-delay/check?edition=2';old_answer=lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(old_success));page.route(answer_target,old_answer)
        page.locator('input[name=practice-choice][value="1"]').check();before=len([1 for m,u,_ in calls if m=='POST' and '/api/practice/' in u]);page.locator('#practice-check').click();expect(page.locator('#practice-retry')).to_be_visible();expect(page.locator('#practice-check')).to_be_disabled();expect(page.locator('#practice-feedback')).not_to_contain_text('Trafna odpowiedź')
        assert len([1 for m,u,_ in calls if m=='POST' and '/api/practice/' in u])==before+1
        page.unroute(answer_target,old_answer);page.locator('#practice-retry').click();expect(page.locator('#practice-choices')).to_be_visible();expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
        # Ordinary transport failure is distinguishable and preserves the
        # user's choice; retrying only ever uses the same v2 request.
        fail=lambda r:r.abort();page.route(answer_target,fail);page.locator('input[name=practice-choice][value="1"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-retry')).to_be_visible();expect(page.locator('input[name=practice-choice][value="1"]')).to_be_checked();page.unroute(answer_target,fail);page.locator('#practice-retry').click();expect(page.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź')
        # Old pending detail must not overwrite plan while navigating away.
        held=[];hold=lambda r:held.append(r);page.route(target,hold)
        with page.expect_request(lambda r:r.url.endswith('diagnosis-delay?variant=2&edition=2')):page.locator('#practice-variant').select_option('2')
        page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible();assert held
        for r in held:
            try:r.continue_()
            except Exception:pass
        page.unroute(target,hold);expect(page.locator('#lab-workspace')).to_be_hidden()
        assert export()==baseline
        assert all('edition=2' in u and b['version']=='practice-v2' for m,u,b in calls if m=='POST' and '/api/practice/' in u)
        assert not errors and not http and not foreign,(errors,http,foreign)
        print(f'{width}px PASS 15 v2 source views + 30 wrong/correct checks, old mixed GET/POST rejected, network retry preserves v2, late navigation safe, unchanged personal plan and history, no unexpected JS/HTTP/network/overflow',flush=True)
    finally:ctx.close()


def mixed(browser,old,new,oldjs,newjs):
    for url,script,label in ((new,oldjs,'old UI / new server'),(old,newjs,'new UI / old server')):
        ctx=browser.new_context(viewport={'width':1440,'height':900});p=ctx.new_page();p.set_default_timeout(12000);calls=[];errors=[];failed=[]
        p.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));p.on('pageerror',lambda e:errors.append(str(e)));p.on('response',lambda r:failed.append((r.status,r.url)) if r.status>=400 else None)
        p.route('**/static/practice.js',lambda r:r.fulfill(content_type='application/javascript',body=script.read_text()))
        try:
            start(p,url);select(p,'diagnosis-delay',2);expect(p.locator('#practice-choices')).to_be_visible()
            # Different source/answer between editions, v1's key remains C.
            submit(p,2,True)
            posted=[(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u]
            assert posted==[(url+'/api/practice/diagnosis-delay/check',dict(version='practice-v1',variant=2,choice=2))],posted
            if label.startswith('new'):expect(p.locator('.practice-local-label')).to_contain_text('Starsza edycja ćwiczeń')
            assert not failed and not errors,(failed,errors)
            print('PASS '+label+' against real server, original different variant-3 key',flush=True)
        finally:ctx.close()
    # Strict server may reject an unsupported edition rather than ignoring it.
    # With a new *empty* exercise fallback to actual old endpoint is safe.
    ctx=browser.new_context(viewport={'width':1440,'height':900});p=ctx.new_page();p.set_default_timeout(12000);calls=[]
    p.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)))
    p.route('**/api/practice?edition=2',lambda r:r.fulfill(status=422,content_type='application/json',body='{}'))
    try:
        start(p,new);select(p,'diagnosis-delay',2);submit(p,2,True);expect(p.locator('.practice-local-label')).to_contain_text('Starsza edycja ćwiczeń')
        assert ('GET',new+'/api/practice?edition=2',None) in calls and ('GET',new+'/api/practice',None) in calls
        assert [(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u]==[(new+'/api/practice/diagnosis-delay/check',dict(version='practice-v1',variant=2,choice=2))]
        print('PASS strict v1 fallback: initial unsupported edition, actual default v1 endpoints, blank start only',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',help='Własna ścieżka; domyślnie Chromium zainstalowany przez Playwright.');ap.add_argument('--shots',type=Path);ap.add_argument('--baseline',type=Path);args=ap.parse_args()
    if args.shots:args.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w in (390,768,1440):run(browser,url,w,args.shots)
            if args.baseline:
                with serve(args.baseline.resolve()) as old:mixed(browser,old,url,args.baseline/'static/practice.js',Path(__file__).resolve().parents[1]/'static/practice.js')
        finally:browser.close()
