"""Public UI through a real server/browser. No application hooks, mocks or DB fixtures."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote,urlsplit
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve


def run(browser, url, width, folder):
    ctx=browser.new_context(viewport={'width':width,'height':910 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    requests=[];errors=[];failed=[]
    page.on('request',lambda r:requests.append((r.method,r.url,r.post_data or '')))
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('response',lambda r:failed.append((r.status,r.url)) if r.status>=400 else None)
    page.on('dialog',lambda d:d.accept())
    marker='Masa netto:'
    def shot(name):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if folder:page.screenshot(path=str(folder/f'{width}-{name}.png'),full_page=True,animations='disabled')
    def export():
        page.locator('#plan').click()
        with page.expect_download() as downloaded:page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'snapshot.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def enter():
        page.locator('#lab').click();page.locator('[data-cbk-enter]').click()
        expect(page.locator('.cbk-hero h2')).to_be_visible()
    def choose(cid):
        page.locator(f'[data-cbk-id="{cid}"]').click()
        expect(page.locator(f'[data-cbk-id="{cid}"]')).to_have_attribute('aria-pressed','true')
    def pad_open():
        item=page.locator('.cbk-pad')
        if item.get_attribute('open') is None:item.locator('summary').click()
        expect(item.locator('[data-cbk-note="a"]')).to_be_visible()
    def note(i):
        return page.locator(f'[data-cbk-note="{i}"]')
    def none():
        expect(page.locator('input[name=cbk-record]:checked')).to_have_count(0)
        expect(page.locator('[data-cbk-next]')).to_be_disabled()
    try:
        page.goto(url+'/?casebook-edition=2'); baseline=export();enter()
        expect(page.locator('.cbk-source input[name=cbk-record]')).to_have_count(3)
        expect(page.locator('.cbk-editor input[name=cbk-record]')).to_have_count(0)
        none();pad_open()
        after_load=len(requests)
        note('a').fill(marker+' 290 − 49 = 241 g');note('b').fill('340 − 62 = 278 g')
        expect(page.locator('[data-cbk-note-count]')).to_have_text('2 wpisy')
        none()
        # The typed text isn't a saved answer. Closing and reopening the pad
        # keeps your draft in this DOM but still doesn't call a server.
        page.locator('.cbk-pad summary').click();pad_open();expect(note('a')).to_have_value(marker+' 290 − 49 = 241 g')
        # Space and Enter are conventional; pressing a regular table cell also
        # selects that actual row. Selecting text or an inside control is separate.
        page.locator('.cbk-table [data-cbk-source-row=a] td').first.click()
        expect(page.get_by_role('radio',name='Seria K')).to_be_checked()
        rb=page.get_by_role('radio',name='Seria M')
        rb.press('Space');expect(rb).to_be_checked();expect(page.locator('[data-cbk-selection]')).to_contain_text('Seria M')
        rb.press('ArrowDown');expect(page.get_by_role('radio',name='Seria R')).to_be_checked()
        page.get_by_role('radio',name='Seria R').press('ArrowUp');expect(rb).to_be_checked()
        page.get_by_role('radio',name='Seria R').press('Enter')
        expect(page.get_by_role('radio',name='Seria R')).to_be_checked()
        rb.check();shot('wybor-w-arkuszu-i-brudnopis')
        page.locator('[data-cbk-next]').click();expect(page.locator('#cbk-number')).to_have_value('')
        expect(rb).to_be_disabled();page.locator('.cbk-table [data-cbk-source-row=a] td').last.click()
        expect(rb).to_be_checked()
        page.locator('#cbk-number').fill('10');page.locator('#cbk-number').press('Enter')
        expect(page.locator('.cbk-field legend')).to_be_focused()
        expect(note('a')).to_have_value(marker+' 290 − 49 = 241 g')
        # Returning preserves input. Switching the selected record clears only
        # dependent answers, not private math for the other source rows.
        page.locator('[data-cbk-prev]').click();expect(page.locator('#cbk-number')).to_have_value('10');expect(page.locator('#cbk-number')).to_be_focused()
        page.locator('[data-cbk-prev]').click();expect(rb).to_be_focused();page.get_by_role('radio',name='Seria K').check();rb.check()
        page.locator('[data-cbk-next]').click();expect(page.locator('#cbk-number')).to_have_value('')
        expect(note('b')).to_have_value('340 − 62 = 278 g');page.locator('#cbk-number').fill('10')
        page.locator('#cbk-number').press('Enter');page.locator('input[name=cbk-decision][value=n2]').check()
        assert len(requests)==after_load,requests[after_load:]
        page.locator('[data-cbk-next]').click();expect(page.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana')
        expect(note('b')).to_have_value('340 − 62 = 278 g')
        checked=[(u,json.loads(body)) for method,u,body in requests if method=='POST' and '/api/casebook/' in u]
        assert checked==[(url+'/api/casebook/weigh/check',{'version':'casebook.v1','variant':0,'row_id':'b','value':10,'decision_id':'n2'})],checked
        page.locator('[data-cbk-repeat]').click();expect(page.locator('.cbk-field')).to_be_visible();pad_open()
        expect(note('a')).to_have_value('');none()
        # Every graphical family has a working direct source control.
        for family in ('schedule','edition','flow','documents'):
            choose(family);none();name=page.locator('.cbk-source input[name=cbk-record][value=b]')
            name.press('Enter');expect(name).to_be_checked()
            expect(page.locator('[data-cbk-next]')).to_be_enabled()
        # Comparing codes is NOT a submitted choice and does not check the
        # version for the learner. In B both the old and current drawing show.
        page.locator('[data-cbk-variant]').select_option('1');page.locator('[data-cbk-variant]').select_option('0');none()
        group=page.locator('.cbk-file-group[data-cbk-source-row=b]')
        compare=group.locator('[data-cbk-match=R]')
        after_load=len(requests)
        compare.press('Enter');expect(compare).to_have_attribute('aria-pressed','true')
        expect(group.locator('.cbk-match')).to_have_count(2)
        assert [x.inner_text() for x in group.locator('.cbk-match small').all()]==['w2','w3']
        expect(group.locator('[data-cbk-match-status]')).to_contain_text('w2, w3');none()
        expect(page.locator('.cbk-file-group[data-cbk-source-row=a] .cbk-match')).to_have_count(0)
        group.locator('input[value=b]').check();pad_open();note('b').fill('Rysunek: ten sam kod, dwa różne wydania.')
        shot('porownanie-kwitow');compare.press('Space')
        expect(group.locator('.cbk-match')).to_have_count(0);expect(group.locator('[data-cbk-match-status]')).to_be_empty()
        # The raw table remains a keyboard accessible alternative; only a
        # single set of radios exists. A raw row button selects the same record.
        page.get_by_text('Pokaż oryginalne kody',exact=True).click()
        raw=page.locator('.cbk-table [data-cbk-pick=c]');raw.press('Space')
        expect(page.locator('.cbk-file-group input[value=c]')).to_be_checked()
        expect(raw).to_have_attribute('aria-pressed','true')
        expect(page.locator('[data-cbk-selection]')).to_contain_text('Zeszyt C')
        assert len(requests)==after_load,requests[after_load:]
        note('c').fill(marker+' dostawa');page.locator('[data-cbk-variant]').select_option('2')
        expect(page.locator('[data-cbk-variant]')).to_have_value('2');pad_open();expect(note('c')).to_have_value('');none()
        # Normal navigation destroys the draft, even in the hidden old module.
        note('a').fill(marker+' przy wyjściu');after=export();assert after==baseline
        expect(page.locator('#lab-workspace [data-cbk-note]')).to_have_count(0)
        enter();pad_open();expect(note('a')).to_have_value('')
        note('a').fill(marker+' przeładuj');page.reload();enter();pad_open();expect(note('a')).to_have_value('')
        note('c').fill(marker+' wstecz');page.goto('about:blank');page.go_back()
        # Chromium may serve this document via back-forward cache or reload it.
        # Both outcomes must discard private draft text.
        if not page.locator('.cbk-pad').is_visible():enter()
        pad_open();expect(note('c')).to_have_value('')
        assert marker not in json.dumps(after,ensure_ascii=False)
        assert all(marker not in unquote(u) and marker not in p for _,u,p in requests)
        assert all(urlsplit(u).netloc==urlsplit(url).netloc for _,u,_ in requests if u.startswith('http'))
        assert page.evaluate('sessionStorage.length+localStorage.length')==0
        assert not errors and not failed,(errors,failed)
        print(f'{width}px PASS: all 5 source families, direct/keyboard/raw picks, no automatic calculation, selective matching, notes preserved through steps, zero network on edits, no notes in POST/export/storage, reset on repeat/variant/navigation/reload/back, keyboard focus follows step.',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--chromium');args.add_argument('--shots',type=Path);args.add_argument('--widths',default='390,768,1440');opts=args.parse_args()
    if opts.shots:opts.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=opts.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for w in map(int,opts.widths.split(',')):run(browser,url,w,opts.shots)
        finally:browser.close()
