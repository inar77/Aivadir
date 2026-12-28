"""Browser Back/Forward, real unsaved answers, file import and native history.

No test hooks modify product state. All data and files are synthetic.
"""
from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from browser_flow import local_server
from journal_browser import exported

ROUTES={
    'assessment-tab': ('#pracownia','#assessment'),
    'development-tab':('#kierunek','#development-result-title'),
    'career-tab':('#zawody','#career-detail'),
    'lab':('#laboratorium','#practice-variant'),
    'map':('#mapa','#results'),
    'plan':('#plan','#plan-summary'),
    'custom-tab':('#wlasne','#custom-inspector-title')
}


def length(p):
    return p.evaluate('history.length')


def current(p,tab,ready=True):
    fragment,content=ROUTES[tab]
    expect(p).to_have_url(re.compile(re.escape(fragment)+'$'))
    expect(p.locator('#'+tab)).to_have_attribute('aria-current','page')
    assert p.locator('header nav button[aria-current="page"]').count()==1
    if ready:expect(p.locator(content)).to_be_visible(timeout=12000)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    state=p.evaluate('history.state')
    assert set(state)=={'aivadirSectionPosition'} and isinstance(state['aivadirSectionPosition'],int)
    return state


def active_panel_focus(p,tab):
    expect(p.locator('#'+tab)).to_have_attribute('aria-current','page')
    expect(p.locator('body')).to_be_visible()
    # Existing module entry may asynchronously focus its own first exercise.
    assert p.evaluate("""(tab)=>document.activeElement.id===tab||
        document.activeElement!==document.body&&document.activeElement.closest('main')!==null""",tab)


def run(browser,base,width,shots=None):
    ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);errors=[];external=[];posts=[];dialogs=[];allowed=[True]
    p.on('pageerror',lambda e: errors.append(str(e)))
    def consent(d):
        dialogs.append(d.message)
        (d.accept if allowed[0] else d.dismiss)()
    p.on('dialog',consent)
    def receive(req):
        if req.url.startswith('http') and urlsplit(req.url).netloc!=urlsplit(base).netloc:external.append(req.url)
        if req.method=='POST':posts.append(urlsplit(req.url).path)
    p.on('request',receive)
    try:
        p.goto(base,wait_until='networkidle');current(p,'assessment-tab')
        start=length(p)
        expect(p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru')).to_be_visible()
        p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        p.get_by_role('radio',name='C',exact=True).check()
        assert length(p)==start                  # a question or answer isn't a route
        p.locator('#development-tab').click();current(p,'development-tab')
        assert length(p)==start+1
        p.go_back();current(p,'assessment-tab')
        expect(p.get_by_role('radio',name='C',exact=True)).to_be_checked()
        active_panel_focus(p,'assessment-tab')
        p.go_forward();current(p,'development-tab')
        active_panel_focus(p,'development-tab')
        assert length(p)==start+1
        p.go_back();current(p,'assessment-tab')
        p.get_by_role('button',name='Podsumuj teraz').click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click()
        expect(p.get_by_role('button',name='Zapisano w historii')).to_be_disabled()
        assert length(p)==start+1
        p.locator('#development-tab').click();current(p,'development-tab')
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/plan/summary'):
            p.locator('#development-path').get_by_role('button',name='Dodaj zadanie do planu').click()
        current(p,'plan');snapshot=exported(p)
        assert len(snapshot['history']['attempts'])==1 and snapshot['assessment_draft']['answers']['samples']=={'limits':2}
        assert set(snapshot['entries'])=={'quality'}
        # A same-module update (including repeated main-tab click, own filters,
        # and a date) must not grow the history stack.
        prior=length(p);p.locator('[data-toggle="quality"]').click();p.locator('[data-toggle="quality"]').click()
        p.locator('#plan').click();current(p,'plan')
        assert length(p)==prior and exported(p)==snapshot

        ordered=['assessment-tab','development-tab','career-tab','lab','map','plan','custom-tab']
        for tab in ordered:
            p.locator('#'+tab).click();current(p,tab)
        tail=length(p)
        for tab in reversed(ordered[:-1]):
            p.go_back();current(p,tab);active_panel_focus(p,tab)
        for tab in ordered[1:]:
            p.go_forward();current(p,tab);active_panel_focus(p,tab)
        assert length(p)==tail,(width,length(p),tail)
        assert not any(path in ('/api/plan/restore-v3','/api/learning-progress','/api/study-week','/api/tasks/quality/check') for path in posts)
        # Native accessible skip link must not create #work or lose deep-link state.
        p.locator('.skip-main').focus();p.keyboard.press('Enter')
        expect(p.locator('#work')).to_be_focused();current(p,'custom-tab')
        assert length(p)==tail
        # Back while the unsaved editor is modal requires a genuine choice.
        p.locator('#custom-create').click();expect(p.locator('#custom-dialog')).to_be_visible()
        p.locator('#custom-title').fill('Niezapisany szkic testowy')
        allowed[0]=False;previous=len(dialogs);p.go_back()
        expect(p).to_have_url(re.compile(r'#wlasne$'));expect(p.locator('#custom-dialog')).to_be_visible()
        expect(p.locator('#custom-title')).to_have_value('Niezapisany szkic testowy')
        assert len(dialogs)==previous+1 and length(p)==tail
        # Choosing cancel in the application's editor, then going back, works.
        p.locator('#custom-cancel').click();p.go_back();current(p,'plan')
        assert exported(p)==snapshot and length(p)==tail
        if shots:
            shots.mkdir(exist_ok=True,parents=True);p.locator('#history-section').scroll_into_view_if_needed()
            p.screenshot(path=str(shots/f'{width}-back-to-plan.png'),animations='disabled')
        # Confirmed leaving an editor cancels it through its existing hook.
        p.go_forward();current(p,'custom-tab')
        p.locator('#custom-create').click();p.locator('#custom-title').fill('Drugi nieukończony szkic')
        allowed[0]=True;p.go_back();current(p,'plan');expect(p.locator('#custom-dialog')).not_to_be_visible()
        assert exported(p)==snapshot and length(p)==tail
        # A pending confirmed backup import cannot apply late or reopen Plan.
        held=[]
        def intercept(route):held.append(route)
        p.route('**/api/plan/restore-v3',intercept)
        changed=deepcopy(snapshot);changed['entries']['quality']['done']=True
        with p.expect_file_chooser() as picker:p.get_by_role('button',name='Wczytaj plik',exact=True).click()
        picker.value.set_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(changed).encode()})
        expect(p.locator('#history-section')).to_have_attribute('aria-busy','true')
        until=time.monotonic()+10
        while not held and time.monotonic()<until:p.wait_for_timeout(20)
        assert held
        p.go_back();current(p,'map')
        expect(p.locator('#notice')).to_contain_text('Przerwano wczytywanie')
        try:held[0].continue_()
        except Exception:pass  # expected native abort
        p.unroute('**/api/plan/restore-v3')
        p.go_forward();current(p,'plan')
        assert exported(p)==snapshot and length(p)==tail
        # Deep URL survives reload; personal data never do. All links remain
        # section-only, and browser persistence still contains no personal data.
        p.reload(wait_until='networkidle');current(p,'plan')
        empty=exported(p)
        assert empty['entries']=={} and empty['history']['attempts']==[] and empty['assessment_draft'] is None
        assert length(p)==tail and not ctx.cookies() and not p.evaluate('localStorage.length+sessionStorage.length')
        p.go_back();current(p,'map')
        p.go_forward();current(p,'plan');assert exported(p)==empty
        assert not errors and not external,(errors,external)
        print(f'{width}px PASS: seven real route roundtrips, no extra history entries, retained drafts/snapshots, editor guard, aborted import, clean reload',flush=True)
    finally:ctx.close()


def deep_link(browser,base):
    ctx=browser.new_context(viewport={'width':768,'height':900})
    p=ctx.new_page()
    try:
        # Visiting a URL does not restore any user's data, even when it opens
        # a non-home module on a new document.
        p.goto(base+'#kierunek',wait_until='networkidle');current(p,'development-tab')
        start=length(p);p.locator('#plan').click();current(p,'plan')
        p.go_back();current(p,'development-tab');assert length(p)==start+1
        p.goto(base+'#nieznana-sekcja')
        expect(p).to_have_url(re.compile(r'#kierunek$'))
        current(p,'development-tab')
        # Forward (not just Back) respects an editor's unsaved values.
        p.locator('#custom-tab').click();current(p,'custom-tab')
        p.locator('#plan').click();current(p,'plan');tail=length(p)
        p.go_back();current(p,'custom-tab')
        p.locator('#custom-create').click();p.locator('#custom-title').fill('Niezapisany formularz testowy')
        dismissed=[]
        def decline(d):dismissed.append(d.message);d.dismiss()
        p.on('dialog',decline);p.go_forward()
        expect(p).to_have_url(re.compile(r'#wlasne$'));expect(p.locator('#custom-title')).to_have_value('Niezapisany formularz testowy')
        assert len(dismissed)==1 and length(p)==tail
        p.remove_listener('dialog',decline);p.locator('#custom-cancel').click()
        p.go_forward();current(p,'plan');assert length(p)==tail
        print('PASS: direct public module URL; unknown fragment; cancelled Forward keeps unsaved editor and history',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    a=ArgumentParser();a.add_argument('--chromium');a.add_argument('--screenshots',type=Path);args=a.parse_args()
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for width in (390,768,1440):run(browser,base,width,args.screenshots)
            deep_link(browser,base)
        finally:browser.close()
