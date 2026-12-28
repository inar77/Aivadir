"""Ordinary UI on real servers; revision negotiation and crossed deployments."""
from pathlib import Path
import argparse,sys,json
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_casebook import ANSWERS
from test_casebook_edition3 import NEW_EXPECTED


def start(page,url):
    page.goto(url);page.locator('#lab').click();page.locator('[data-cbk-enter]').click()


def choose(page,row,value,note):
    page.locator(f'input[name=cbk-record][value={row}]').check();page.locator('[data-cbk-next]').click()
    page.locator('#cbk-number').fill(str(value));page.locator('#cbk-number').press('Enter')
    if note is not None:page.locator(f'input[name=cbk-decision][value={note}]').check()


def run(browser,url,width,shots):
    ctx=browser.new_context(viewport={'width':width,'height':910 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000);errors=[];http=[];calls=[];foreign=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:http.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)))
    page.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    def shot(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if shots:page.screenshot(path=str(shots/f'{width}-{name}.png'),full_page=True,animations='disabled')
    def select(k,i):
        page.locator(f'[data-cbk-id={k}]').click();expect(page.locator(f'[data-cbk-id={k}]')).to_have_attribute('aria-pressed','true')
        page.locator('[data-cbk-variant]').select_option(str(i));expect(page.locator('[data-cbk-variant]')).to_have_value(str(i));expect(page.locator('.cbk-foot')).to_contain_text('edycja 3')
    def submit():
        page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana');expect(page.locator('.cbk-results .good')).to_have_count(3)
    try:
        start(page,url);expect(page.locator('.cbk-hero h2')).to_be_visible();expect(page.locator('.cbk-foot')).to_contain_text('edycja 3')
        for k,variants in {**ANSWERS,**NEW_EXPECTED}.items():
            for i,(wanted,nums,note) in enumerate(variants):
                select(k,i);expect(page.locator('input[name=cbk-record]:checked')).to_have_count(0)
                if k=='flow':
                    grid=page.locator('.cbk-motion-grid');grid.locator('[data-cbk-moment="3"]').press('Enter');expect(grid.locator('[data-cbk-col="3"].cbk-target-col')).to_have_count(4)
                    if i==2:shot('ruch-z-ostatnim-przekroczeniem')
                if k=='documents' and i==0:
                    group=page.locator('.cbk-file-group[data-cbk-source-row=b]');group.locator('[data-cbk-match=R]').click();expect(group.locator('.cbk-match')).to_have_count(2)
                    expect(page.locator('[data-cbk-next]')).to_be_disabled()
                choose(page,wanted,nums['abc'.index(wanted)],None)
                expect(page.locator('input[name=cbk-decision]:checked')).to_have_count(0)
                if k in NEW_EXPECTED:
                    prompt=ctx.request.get(f'{url}/api/casebook/{k}?variant={i}&edition=3').json()
                    assert page.locator('.cbk-option span').all_inner_texts()==[n['text'] for n in prompt['decisions']]
                    if i in (0,2):shot(f'{k}-wniosek-{i+1}')
                page.locator(f'input[name=cbk-decision][value={note}]').check()
                submit()
                if k in NEW_EXPECTED and i==2:shot(f'{k}-wyjasnienie-{i+1}')
        posted=[(u,body) for method,u,body in calls if method=='POST' and '/api/casebook/' in u]
        expected=[(f'{url}/api/casebook/{k}/check?edition=3',dict(version='casebook.v2',variant=i,row_id=w,value=nums['abc'.index(w)],decision_id=n)) for k,vs in {**ANSWERS,**NEW_EXPECTED}.items() for i,(w,nums,n) in enumerate(vs)]
        assert posted==expected,(posted,expected)
        assert all('edition=3' in u for m,u,_ in calls if '/api/casebook' in u),calls
        # New feedback after a wrong note must return to the exact step,
        # preserve the notebook and preserve v2 across intentional resubmission.
        select('flow',0);page.locator('.cbk-pad summary').click();pad=page.locator('[data-cbk-note=c]');pad.fill('Moje sprawdzenie: stany kolejnych wpisów.')
        choose(page,'c',12,'n1');page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Sprawdź rozumowanie');expect(page.locator('[data-cbk-revise]')).to_have_text('Wróć do wniosku');expect(page.locator('.cbk-explanation ol')).to_be_hidden()
        page.locator('[data-cbk-revise]').click();expect(pad).to_have_value('Moje sprawdzenie: stany kolejnych wpisów.');expect(page.locator('input[name=cbk-decision][value=n1]')).to_be_checked();page.locator('input[name=cbk-decision][value=n2]').check();submit()
        # An actually successful old result for the same ID/variant cannot
        # be painted into a v2 form. It must not be replayed as v1.
        select('weigh',0);choose(page,'b',10,'n2')
        v1=ctx.request.post(url+'/api/casebook/weigh/check',data=dict(version='casebook.v1',variant=0,row_id='b',value=10,decision_id='n2')).json();assert v1['complete']
        wrong=lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(v1))
        page.route('**/api/casebook/weigh/check?edition=3',wrong)
        before=sum(1 for m,u,_ in calls if m=='POST' and '/api/casebook' in u)
        page.locator('[data-cbk-next]').click();expect(page.get_by_role('alert')).to_contain_text('Ta wersja teczki');expect(page.locator('.cbk-result-title')).to_have_count(0)
        assert sum(1 for m,u,_ in calls if m=='POST' and '/api/casebook' in u)==before+1
        page.unroute('**/api/casebook/weigh/check?edition=3',wrong)
        page.get_by_role('button',name='Spróbuj ponownie').click();expect(page.locator('.cbk-foot')).to_contain_text('edycja 3');expect(page.locator('input[name=cbk-record]:checked')).to_have_count(0);expect(page.locator('[data-cbk-note=b]')).to_have_value('')
        # Mixed GET response is also rejected prior to rendering any choice.
        page.locator('#plan').click();page.locator('#lab').click()
        older=ctx.request.get(url+'/api/casebook/weigh?variant=0').json();old_prompt=lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(older))
        page.route('**/api/casebook/weigh?variant=0&edition=3',old_prompt);page.locator('[data-cbk-enter]').click();expect(page.get_by_role('alert')).to_contain_text('Nie udało się otworzyć teczki');expect(page.locator('input[name=cbk-record]')).to_have_count(0)
        page.unroute('**/api/casebook/weigh?variant=0&edition=3',old_prompt);page.get_by_role('button',name='Spróbuj ponownie').click();expect(page.locator('.cbk-foot')).to_contain_text('edycja 3')
        # All actual page requests held the new contract, including failures.
        assert all('edition=3' in u and b['version']=='casebook.v2' for m,u,b in calls if m=='POST' and '/api/casebook' in u)
        assert not errors and not http and not foreign,(errors,http,foreign)
        print(f'{width}px PASS 15 v2 variants, source tools, new notes, correction, wrong version GET/POST rejected, no replay/downgrade; no unexpected JS/HTTP/network/overflow',flush=True)
    finally:ctx.close()


def crossed(browser,old,new,oldpath,newpath):
    for url,script,side in ((new,oldpath,'old UI / new server'),(old,newpath,'new UI / old server')):
        ctx=browser.new_context(viewport={'width':1440,'height':900});p=ctx.new_page();p.set_default_timeout(12000);calls=[];bad=[];errors=[]
        p.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));p.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None);p.on('pageerror',lambda e:errors.append(str(e)))
        p.route('**/static/casebook.js',lambda r:r.fulfill(content_type='application/javascript',body=script.read_text()))
        try:
            start(p,url);expect(p.locator('.cbk-hero h2')).to_be_visible()
            p.locator('[data-cbk-id=flow]').click();expect(p.locator('[data-cbk-id=flow]')).to_have_attribute('aria-pressed','true')
            choose(p,'c',12,'n1');p.locator('[data-cbk-next]').click();expect(p.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana')
            check=[(u,b) for m,u,b in calls if m=='POST' and '/api/casebook/' in u]
            assert check==[(url+'/api/casebook/flow/check',dict(version='casebook.v1',variant=0,row_id='c',value=12,decision_id='n1'))],check
            if side=='new UI / old server':
                assert bad==[(422,url+'/api/casebook?edition=3')],bad
                expect(p.locator('.cbk-foot')).to_contain_text('Starsza edycja teczek.')
            else:assert not bad,bad
            assert not errors,errors
            print(f'PASS {side}, actual v1 endpoint and exact old key',flush=True)
        finally:ctx.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--chromium');ap.add_argument('--shots',type=Path);ap.add_argument('--baseline',type=Path);args=ap.parse_args()
    if args.shots:args.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w in (390,768,1440):run(browser,url,w,args.shots)
            if args.baseline:
                with serve(args.baseline.resolve()) as old:crossed(browser,old,url,args.baseline/'static/casebook.js',Path(__file__).resolve().parents[1]/'static/casebook.js')
        finally:browser.close()
