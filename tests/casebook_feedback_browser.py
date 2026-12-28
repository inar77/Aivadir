"""Exercise the learning loop through the ordinary UI and actual Python server."""
import argparse
import tempfile
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve


def run(browser,url,width,shots):
    context=browser.new_context(viewport={'width':width,'height':910 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=context.new_page();page.set_default_timeout(12000)
    tracking=[];errors=[];http=[]
    page.on('request',lambda r:tracking.append((r.method,r.url,r.post_data or '')))
    page.on('response',lambda r:http.append((r.status,r.url)) if r.status>=400 else None)
    page.on('pageerror',lambda e:errors.append(str(e)))
    def shot(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if shots:page.screenshot(path=str(shots/f'{width}-{name}.png'),full_page=True,animations='disabled')
    def export():
        page.locator('#plan').click()
        with page.expect_download() as downloaded:page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.json';downloaded.value.save_as(p);return json.loads(p.read_text())
    def enter():
        page.locator('#lab').click();page.locator('[data-cbk-enter]').click();expect(page.locator('.cbk-hero h2')).to_be_visible()
    def chosen(row):return page.locator(f'input[name=cbk-record][value={row}]')
    def decision(n):return page.locator(f'input[name=cbk-decision][value={n}]')
    next_step=page.locator('[data-cbk-next]');revise=page.locator('[data-cbk-revise]')
    number=page.locator('#cbk-number');full=page.locator('.cbk-explanation')
    pad=page.locator('.cbk-pad');note=pad.locator('[data-cbk-note=a]')
    mark='Roboczo: 9:20 + 25 min'
    def submit():
        next_step.click();expect(page.locator('.cbk-result-title')).to_be_visible();expect(page.locator('.cbk-result-title')).to_be_focused()
    def choose(row,amount,n):
        chosen(row).check();next_step.click();number.fill(str(amount));next_step.click();decision(n).check();submit()
    def correct():
        expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana');expect(page.locator('.cbk-results .good')).to_have_count(3)
        expect(revise).to_have_count(0);expect(full).to_have_count(0)
        # Full feedback immediately available for successful result.
        expect(page.locator('.cbk-results li p')).to_have_count(3)
    def partial(browse):
        expect(page.locator('.cbk-result-title')).to_have_text('Sprawdź rozumowanie');expect(revise).to_have_text('Wróć do '+browse)
        expect(full.locator('ol')).to_be_hidden();expect(full.locator('summary')).to_be_visible()
        expect(page.locator('.cbk-return-label')).to_have_count(1)
    def skip_explanation():
        before=len(tracking);revise.press('Enter');expect(page.locator('.cbk-revision')).to_be_visible();assert len(tracking)==before
        expect(full).to_have_attribute('data-cbk-prior','');expect(full.locator('ol')).to_be_hidden()
    try:
        page.goto(url+'/?casebook-edition=2'); baseline=export();enter();page.locator('[data-cbk-id=schedule]').click();expect(page.locator('[data-cbk-id=schedule]')).to_have_attribute('aria-pressed','true')
        pad.locator('summary').click();note.fill(mark)
        # Wrong row, accurate arithmetic for the actual row, and sound sentence.
        choose('c',-5,'n3');partial('wyboru')
        expect(page.locator('.cbk-results .review')).to_have_count(1)
        expect(page.locator('.cbk-results .good').first).to_contain_text('Obliczenie · zgodnie z danymi · Sala C')
        expect(page.locator('.cbk-dependency')).to_contain_text('Po zmianie wyboru przeliczysz go ponownie.')
        expect(page.locator('.cbk-results .cbk-return-point')).to_contain_text('Twój wybór: Sala C')
        expect(page.locator('.cbk-results')).not_to_contain_text('Sala A')
        shot('mapa-poprawy')
        skip_explanation();expect(chosen('c')).to_be_focused();expect(chosen('c')).to_be_checked();expect(note).to_have_value(mark)
        next_step.click();expect(number).to_have_value('-5')
        page.locator('[data-cbk-prev]').click();chosen('a').check();next_step.click();expect(number).to_have_value('');expect(next_step).to_be_disabled()
        full.locator('summary').press('Enter');expect(full.locator('ol')).to_be_visible()
        expect(full).to_contain_text('Obliczenie · Sala C');expect(full.locator('li').first).to_contain_text('Sala A')
        assert not note.input_value()==''
        full.locator('summary').press('Space');expect(full.locator('ol')).to_be_hidden()
        shot('powrot-do-obliczenia')
        number.fill('10');next_step.click();expect(page.locator('input[name=cbk-decision]:checked')).to_have_count(0)
        decision('n3').check()
        # A temporary transport failure while correcting must not clear current
        # answers, earlier explanation, or the user's scratchpad.
        fail=lambda route:route.abort()
        page.route('**/api/casebook/*/check',fail);next_step.click();expect(page.locator('.cbk-msg')).to_contain_text('Nie otrzymano wyniku')
        expect(decision('n3')).to_be_checked();expect(note).to_have_value(mark);expect(full).to_have_attribute('data-cbk-prior','');expect(page.locator('.cbk-result-title')).to_have_count(0)
        page.unroute('**/api/casebook/*/check',fail);submit();correct();expect(note).to_have_value(mark)
        # Correct record + wrong arithmetic + previously correct conclusion.
        page.locator('[data-cbk-repeat]').click();choose('a',12,'n3');partial('obliczenia')
        expect(page.locator('.cbk-results .review')).to_have_count(1)
        # Opening the answer is always optional and does not re-submit.
        before=len(tracking);full.locator('summary').press('Space');expect(full.locator('ol')).to_be_visible();assert len(tracking)==before
        expect(full).to_contain_text('10 min');expect(page.locator('.cbk-results .review')).to_contain_text('12 min')
        shot('pelne-wyjasnienie')
        # After reading it, correction is still available. Keep only the user's old values.
        skip_explanation();expect(number).to_be_focused();expect(number).to_have_value('12')
        number.fill('10');next_step.click();expect(decision('n3')).to_be_checked();submit();correct()
        # Wrong conclusion only; correction goes straight to the old choice.
        page.locator('[data-cbk-repeat]').click();choose('a',10,'n1');partial('wniosku')
        skip_explanation();expect(decision('n1')).to_be_focused();expect(decision('n1')).to_be_checked();expect(next_step).to_be_enabled()
        page.locator('[data-cbk-prev]').click();expect(number).to_have_value('10');next_step.click();expect(decision('n1')).to_be_checked()
        # Deliberately keep an incorrect conclusion once: new feedback replaces
        # old, another correction can still return to the same incomplete step.
        submit();partial('wniosku');skip_explanation();decision('n3').check();submit();correct()
        # After seeing an incomplete result, opening another variant remains possible.
        page.locator('[data-cbk-repeat]').click();choose('a',12,'n1');partial('obliczenia');page.locator('[data-cbk-later]').click()
        expect(page.locator('[data-cbk-variant]')).to_have_value('1');expect(page.locator('.cbk-revision')).to_have_count(0);expect(full).to_have_count(0)
        # No personal or cross-variant history. Repeated equal answers are
        # independent, stateless HTTP requests; no implied personal score.
        after=export();assert after==baseline
        assert page.evaluate('localStorage.length + sessionStorage.length')==0
        expected=[('c',-5,'n3'),('a',10,'n3'),('a',10,'n3'),('a',12,'n3'),('a',10,'n3'),('a',10,'n1'),('a',10,'n1'),('a',10,'n3'),('a',12,'n1')]
        bodies=[json.loads(body) for m,u,body in tracking if m=='POST' and '/api/casebook/' in u]
        assert bodies==[{'version':'casebook.v1','variant':0,'row_id':r,'value':n,'decision_id':d} for r,n,d in expected],bodies
        assert all(mark not in u and mark not in body for _,u,body in tracking)
        assert not http and not errors,(http,errors)
        assert all(urlsplit(url).netloc==urlsplit(u).netloc for _,u,_ in tracking if u.startswith('http'))
        print(f'{width}px PASS all three correction entry points, own values, conditional row dependencies, optional full and previous explanation, repeated correction, skip/repeat, private unchanged plan, exact POST contracts, no unexpected JS/HTTP/network/overflow',flush=True)
    finally:context.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--chromium');parser.add_argument('--shots',type=Path);parser.add_argument('--widths',default='390,768,1440');args=parser.parse_args()
    if args.shots:args.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w in map(int,args.widths.split(',')):run(browser,url,w,args.shots)
        finally:browser.close()
