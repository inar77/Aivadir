"""Actual self-development workspace, plan and board flows. Synthetic local data only.

python tests/overnight_workspace_browser.py --chromium /path/to/chromium --screenshots out
No test hooks or data injection: the archive is captured using the ordinary download button.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from workspace_browser import serve


def run(browser, url, width, output):
    context = browser.new_context(viewport={"width": width, "height": 900 if width==1440 else 844},
                                  locale="pl-PL", timezone_id="Europe/Warsaw", accept_downloads=True)
    page=context.new_page()
    page.set_default_timeout(10000)
    errors, requests, nonlocal_urls = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append((urlsplit(r.url).path, r.post_data_json)) if r.method=="POST" else None)
    page.on("request", lambda r: nonlocal_urls.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on("dialog", lambda dlg: dlg.accept())
    def snap(name):
        page.evaluate("window.scrollTo(0,0)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, name)
        if output:
            page.mouse.move(0,0)
            page.screenshot(path=str(output/f"{width}-{name}.png"),animations="disabled")
    def export(locator):
        with page.expect_download() as downloading:page.locator(locator).click()
        return json.loads(downloading.value.path().read_text())
    def neutral(profile):
        assert profile['topics']==[] and all(x is None for x in profile['skills'].values()), profile
        assert profile['style']==[None]*3 and not profile['onsite'] and profile['minutes']==45
    def home():
        page.get_by_role('link', name='Aivadir, strona główna', exact=True).click()
        expect(page.locator('#field-next')).to_be_visible()
    def choose_task():
        page.locator('#map').click()
        buttons=page.locator('[data-map-choice]')
        expect(buttons.first).to_be_attached()
        ids=buttons.evaluate_all('(bs)=>bs.map(b=>b.dataset.mapChoice)')
        already=page.locator('#plan [id=count]').text_content()
        for id in ids:
            if width<=660:page.locator('#map-choice').select_option(id)
            elif page.locator(f'[data-map-choice="{id}"]').is_visible():page.locator(f'[data-map-choice="{id}"]').click()
            else:page.locator('#map-choice').select_option(id)
            add=page.locator(f'[data-add="{id}"]:visible')
            if add.count() and 'Dodaj' in add.inner_text():
                add.click();expect(page.locator('.plan-card')).to_have_attribute('data-plan-task',id)
                return id
        raise AssertionError(('no new eligible task',ids,already))
    def create(title, status):
        page.locator('#custom-create').click()
        page.locator('#custom-title').fill(title)
        page.locator('#custom-description').fill('Spisz trzy pomiary z próby na zestawie przykładowym.')
        page.locator('#custom-success').fill('Lista zawiera trzy pomiary z jednostkami.')
        page.locator('#custom-skill').select_option('precision')
        page.locator('#custom-task-status').select_option(status)
        page.locator('#custom-save').click()
        expect(page.locator('#custom-inspector-title')).to_have_text(title)
    try:
        # Catalog-first bootstrap: failed entries are recoverable without loading a second page.
        page.route('**/api/catalog',lambda route:route.abort('failed'))
        page.goto(url)
        expect(page.locator('#retry-catalog')).to_be_visible()
        page.unroute('**/api/catalog')
        before=page.evaluate('performance.getEntriesByType("navigation").length')
        page.locator('#retry-catalog').click()
        expect(page.locator('[data-quick="limits"]')).to_be_visible()
        assert page.evaluate('performance.getEntriesByType("navigation").length')==before
        expect(page.locator('#workspace-recommendation #studio-actions button')).to_be_visible()
        expect(page.locator('.field-readout tr')).to_have_count(3)
        assert page.locator('.field-readout td').all_text_contents()==['11,97 mm','12,03 mm','12,04 mm']
        snap('home-first')
        page.get_by_role('button',name='Przykładowy wynik',exact=True).click()
        expect(page.locator('#heading')).to_have_text('Przykładowy wynik')
        assert page.locator('[data-action-save]').count()==0
        # The example did not become the real profile. No consent/prefs synthesized.
        page.locator('#plan').click();archive=export('#export-plan');neutral(archive['profile'])
        page.locator('#import-file').set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(archive).encode()})
        expect(page.locator('#notice')).to_contain_text('Wczytano profil')
        imported=export('#export-plan');assert imported==archive
        page.locator('#map').click()
        free=page.locator('#minutes');free.select_option('30')
        page.locator('#plan').click();first_edit=export('#export-plan')['profile']
        expected={**archive['profile'],'minutes':30};assert first_edit==expected
        # Re-open a clean context to go through first-time editing directly (not from import).
        page.reload(wait_until='networkidle');expect(page.locator('#plan')).to_have_attribute('aria-current','page');home();expect(page.locator('[data-quick="limits"]')).to_be_visible()
        page.locator('#map').click();page.locator('#minutes').select_option('30')
        page.locator('#plan').click();assert export('#export-plan')['profile']==expected
        # Real quick task, real evidence and manual save. Viewing a task never completes it.
        home();page.locator('[data-quick="limits"]').click()
        page.get_by_role('radio',name='C',exact=True).check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        home();expect(page.locator('#field-next [data-assessment="begin"]')).to_be_visible()
        first=choose_task();second=choose_task()
        assert first!=second
        # Use the browser's present day, not the runner's default timezone.
        today=dt.date.fromisoformat(page.evaluate("new Intl.DateTimeFormat('sv-SE').format(new Date())"))
        page.locator('[data-plan-choice="'+first+'"]').click();page.locator('[data-due]').fill((today-dt.timedelta(days=1)).isoformat())
        page.locator('[data-plan-choice="'+second+'"]').click();page.locator('[data-due]').fill(today.isoformat())
        expect(page.locator('[data-plan-period=today]')).to_be_visible()
        page.locator('[data-plan-period=today]').click()
        expect(page.locator('[data-plan-choice]')).to_have_count(1)
        expect(page.locator('.plan-card')).to_have_attribute('data-plan-task',second)
        expect(page.locator('[data-plan-period=today]')).to_be_focused()
        expect(page.locator('.pm-plan-object-figure svg')).to_be_visible()
        snap('plan-today')
        # Date edits keep the selected card, reclassify it, and retain focus.
        page.locator('[data-due]').fill((today+dt.timedelta(days=1)).isoformat())
        expect(page.locator('[data-plan-period=upcoming]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('[data-due]')).to_be_focused()
        assert page.locator('[data-plan-period=today]').count()==0
        before_practice=export('#export-plan')
        assert before_practice['entries'][second]['done'] is False
        page.locator('[data-plan-practice]').click()
        expect(page.locator('#dialog')).to_be_visible()
        page.locator('[data-option]').first.click();page.locator('#submit').click()
        expect(page.locator('#feedback')).not_to_be_empty()
        page.locator('#close').click()
        expect(page.locator('[data-plan-practice]')).to_be_focused()
        sampled=export('#export-plan')
        assert second in sampled['samples'] and sampled['entries']==before_practice['entries']
        assert sampled['history']==before_practice['history']
        page.locator('.pm-history-row > summary').click()
        expect(page.locator('.pm-archive-skill')).to_have_count(5)
        assert page.locator('.pm-archive-track .pm-archive-hit').count()==1
        home()
        expect(page.locator('#field-next [data-field-plan]')).to_have_attribute('data-field-plan',first)
        expect(page.locator('#workspace-plan')).to_have_attribute('data-next-id',first)
        snap('home-with-plan')
        page.locator('#field-next button').click()
        expect(page.locator('.plan-card')).to_have_attribute('data-plan-task',first)
        page.locator('[data-toggle]').click();page.locator('[data-plan-period=all]').click()
        page.locator('[data-plan-choice="'+second+'"]').click();page.locator('[data-toggle]').click()
        # Real custom tasks include Polish text. Local search must not send titles or query.
        page.locator('#custom-tab').click();snap('board-blank')
        create('Montaż łożyska','planned');create('Pomiary stołu','available')
        page.wait_for_load_state('networkidle');calls=len(requests)
        page.locator('#custom-board-search').fill('lozyska')
        expect(page.locator('.custom-task:visible')).to_have_count(1)
        expect(page.locator('#custom-inspector-title')).to_have_text('Montaż łożyska')
        page.locator('#custom-board-filter').select_option('available')
        expect(page.locator('.custom-task:visible')).to_have_count(0)
        expect(page.locator('#custom-inspector-title')).to_have_text('Brak pasujących zadań')
        page.locator('#custom-inspector-show-all').click()
        expect(page.locator('#custom-board-search')).to_be_focused()
        expect(page.locator('.custom-task:visible')).to_have_count(2)
        assert len(requests)==calls,'local task search/filter caused network request'
        snap('own-work')
        home();expect(page.locator('#field-next [data-field-custom]')).to_be_visible()
        page.locator('#field-next button').click()
        expect(page.locator('#custom-inspector-title')).to_have_text('Montaż łożyska')
        expect(page.locator('#custom-inspector-title')).to_be_focused()
        assert not errors,errors
        assert not nonlocal_urls,nonlocal_urls
        assert all('history' not in body for _,body in requests if isinstance(body,dict))
        assert not context.cookies() and page.evaluate('localStorage.length+sessionStorage.length')==0
        print(f'{width}px PASS: bootstrap retry; isolated example, export→restore and first edit; sample→history→plan; real-time deadline groups; real short exercise with manual task completion; contextual home; Polish local-only board search, keyboard focus, and no overflow or JS errors.',flush=True)
    finally:
        context.close()


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--chromium')
    args.add_argument('--screenshots',type=Path)
    args.add_argument('--width',type=int,choices=(390,768,1440),action='append')
    a=args.parse_args()
    if a.screenshots:a.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium or None)
        try:
            for w in a.width or [1440,768,390]:run(browser,url,w,a.screenshots)
        finally:browser.close()
