"""Public UI flow: python tests/casebook_browser.py --chromium /path/to/chrome [--shots directory]."""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_casebook import ANSWERS
from test_casebook_extra import EXTRA


def run(browser,url,width,shots):
    context=browser.new_context(viewport={'width':width,'height':920 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=context.new_page();page.set_default_timeout(10000);errors=[];foreign=[];posted=[];bad=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('request',lambda r: posted.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    def shot(name):
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(width,name)
        if shots: page.screenshot(path=str(shots/f'{width}-{name}.png'),full_page=True,animations='disabled')
    def enter():
        page.locator('#lab').click();page.locator('[data-cbk-enter]').click();expect(page.locator('.cbk-hero h2')).to_be_visible()
    def select_case(cid,i):
        page.locator('[data-cbk-id='+cid+']').click();expect(page.locator('[data-cbk-id='+cid+']')).to_have_attribute('aria-pressed','true')
        if page.locator('[data-cbk-variant]').input_value()!=str(i):page.locator('[data-cbk-variant]').select_option(str(i));expect(page.locator('[data-cbk-variant]')).to_have_value(str(i))
    page.goto(url+'/?casebook-edition=2&practice-edition=1');expect(page.locator('#lab')).to_be_visible();enter();shot('arkusz-wazenia')
    for cid,vs in {**ANSWERS, **EXTRA}.items():
        for i,(wanted,nums,note) in enumerate(vs):
            select_case(cid,i)
            if cid=='flow':
                grid=page.locator('.cbk-motion-grid')
                expect(grid.locator('tbody tr')).to_have_count(3)
                grid.locator('[data-cbk-moment="2"]').click()
                expect(grid.locator('[data-cbk-col="2"].cbk-target-col')).to_have_count(4)
                expect(grid.locator('[data-cbk-moment="2"]')).to_have_attribute('aria-pressed','true')
                if i==0:shot('ruch-arkuszy')
            if cid=='documents':
                expect(page.locator('.cbk-file-group')).to_have_count(3)
                raw=page.get_by_text('Pokaż oryginalne kody',exact=True)
                raw.click();expect(page.locator('.cbk-table-detail .cbk-table')).to_be_visible();expect(page.locator('.cbk-table-detail')).to_contain_text('R = rysunek')
                raw.click();expect(page.locator('.cbk-table-detail .cbk-table')).to_be_hidden()
                if i==0:shot('rejestr-i-dostawa')
            expect(page.locator('[data-cbk-next]')).to_be_disabled();page.locator(f'input[name=cbk-record][value={wanted}]').check();expect(page.locator('.cbk-source .is-chosen').first).to_contain_text({'weigh':['Seria K','Seria M','Seria R'],'schedule':['Sala A','Sala B','Sala C'],'edition':['Atlas','Szkicownik','Katalog'],'flow':['Taca A','Taca B','Taca C'],'documents':['Zeszyt A','Zeszyt B','Zeszyt C']}[cid]['abc'.index(wanted)])
            page.locator('[data-cbk-next]').click();expect(page.locator('#cbk-number')).to_be_focused();expect(page.locator('[data-cbk-next]')).to_be_disabled();page.locator('#cbk-number').fill('nie');expect(page.locator('[data-cbk-next]')).to_be_disabled();page.locator('#cbk-number').fill(str(nums['abc'.index(wanted)]))
            if i==0 and cid=='schedule':
                page.get_by_text('Jak liczyć?',exact=True).click()
                expect(page.locator('.cbk-t-line .cbk-ready')).to_have_count(3)
                expect(page.locator('.cbk-t-line .cbk-cutoff')).to_have_count(3)
                shot('okno-i-obliczenie')
            page.locator('#cbk-number').press('Enter');expect(page.locator('[data-cbk-next]')).to_be_disabled();page.locator(f'input[name=cbk-decision][value={note}]').check();page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana');expect(page.locator('.cbk-results .good')).to_have_count(3)
            if cid=='weigh' and i==0:shot('rozwiazana-teczka')
            if cid=='edition' and i==2:shot('naklad-wynik')
    page.locator('[data-cbk-repeat]').click();expect(page.locator('.cbk-field')).to_be_visible();expect(page.locator('[data-cbk-next]')).to_be_disabled();select_case('schedule',0)
    # The chosen row is wrong. Arithmetic remains correct for that row.
    page.locator('input[name=cbk-record][value=c]').check();page.locator('[data-cbk-next]').click();page.locator('#cbk-number').fill('-5');page.locator('[data-cbk-next]').click();page.locator('input[name=cbk-decision][value=n3]').check();page.locator('[data-cbk-prev]').click();expect(page.locator('#cbk-number')).to_have_value('-5');page.locator('[data-cbk-next]').click();expect(page.locator('input[value=n3]')).to_be_checked();page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-results .review')).to_have_count(1);expect(page.locator('.cbk-results .good')).to_have_count(2);expect(page.locator('.cbk-results .good').first).to_contain_text('Sala C');expect(page.locator('.cbk-compare')).to_have_text('Twój wybór: Sala C');shot('czesciowe-rozwiazanie')
    page.locator('[data-cbk-repeat]').click();expect(page.locator('.cbk-field')).to_be_visible();page.locator('input[name=cbk-record][value=a]').check();page.locator('[data-cbk-next]').click();page.locator('#cbk-number').fill('10');page.locator('[data-cbk-next]').click();page.locator('input[name=cbk-decision][value=n3]').check()
    # A transport error must not clear input, fabricate success or navigate away.
    def fail(route):route.abort()
    page.route('**/api/casebook/*/check',fail);page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-msg')).to_contain_text('Nie otrzymano wyniku');expect(page.locator('input[value=n3]')).to_be_checked();page.unroute('**/api/casebook/*/check',fail);page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana')
    page.locator('[data-cbk-classic]').click();expect(page.locator('#practice-focus')).to_be_visible();expect(page.locator('[data-cbk-enter]')).to_have_attribute('aria-pressed','false');page.locator('#plan').click();expect(page.locator('#count')).to_have_text('0');enter();expect(page.locator('[data-cbk-next]')).to_be_disabled()
    # Distinct fault classes: malformed 200 keeps choices; a stale version
    # requires reloading the same worksheet. A delayed response cannot paint over Plan.
    def prepare():
        page.locator('input[name=cbk-record][value=b]').check()
        page.locator('[data-cbk-next]').click();page.locator('#cbk-number').fill('10')
        page.locator('#cbk-number').press('Enter');page.locator('input[name=cbk-decision][value=n2]').check()
    prepare()
    check_url='**/api/casebook/weigh/check'
    wrong_schema=lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps({'complete': True,'checks':[]}))
    page.route(check_url,wrong_schema);page.locator('[data-cbk-next]').click()
    expect(page.locator('.cbk-msg')).to_contain_text('Nie otrzymano wyniku')
    expect(page.locator('input[value=n2]')).to_be_checked();page.unroute(check_url,wrong_schema)
    def stale(r): r.fulfill(status=422,content_type='application/json',body='{}')
    page.route(check_url,stale);page.locator('[data-cbk-next]').click()
    expect(page.get_by_role('alert')).to_contain_text('Ta wersja teczki');page.unroute(check_url,stale)
    page.get_by_role('button',name='Spróbuj ponownie').click()
    expect(page.locator('.cbk-hero h2')).to_have_text('Odbiór trzech zestawów')
    expect(page.locator('input[name=cbk-record]:checked')).to_have_count(0)
    held=[]
    def hold(r): held.append(r)
    prepare();page.route(check_url,hold)
    with page.expect_request(lambda r:r.url.endswith('/api/casebook/weigh/check')):page.locator('[data-cbk-next]').click()
    page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible()
    assert held
    for route in held:
        try: route.continue_()
        except Exception: pass  # consumer aborted the now irrelevant request
    page.unroute(check_url,hold);expect(page.locator('#lab-workspace')).to_be_hidden()
    # Failure of the separate legacy catalog must not hide the dossier switch.
    page.reload();old='**/api/practice'
    page.route(old,lambda r:r.fulfill(status=503,content_type='application/json',body='{}'))
    page.locator('#lab').click();expect(page.locator('#practice-retry')).to_be_visible()
    page.locator('[data-cbk-enter]').click();expect(page.locator('.cbk-hero h2')).to_have_text('Odbiór trzech zestawów')
    page.unroute(old);page.locator('[data-cbk-classic]').click();expect(page.locator('#practice-focus')).to_be_visible()
    # Serve only the stable three-case edition to a fresh copy of the new UI.
    # Older server versions ignore unknown edition query parameters.
    basic=context.request.get(url+'/api/casebook').json()
    page.route('**/api/casebook?edition=2',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(basic)))
    page.reload();enter();expect(page.locator('[data-cbk-id]')).to_have_count(3);prepare()
    page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana')
    assert not errors and not foreign and [(status,urlsplit(href).path) for status,href in bad]==[(422,'/api/casebook/weigh/check'),(503,'/api/practice')], (errors,foreign,bad)
    assert page.evaluate('sessionStorage.length+localStorage.length')==0
    sent=[b for p,b in posted if p.startswith('/api/casebook/')];assert len(sent)>=11 and all(set(b)=={'row_id','value','variant','version','decision_id'} for b in sent)
    print(f'{width}px: 15 complete dossiers, source traces/comparison, partial credit + negative number, retry, back, return to old lab, malformed/422, stale navigation, failed old catalog isolated; 0 JS/unexpected HTTP/foreign/overflow')
    context.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--chromium');parser.add_argument('--shots',type=Path);parser.add_argument('--widths',default='390,768,1440');args=parser.parse_args()
    if args.shots: args.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url, sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for width in map(int,args.widths.split(',')): run(browser,url,width,args.shots)
        finally: browser.close()
