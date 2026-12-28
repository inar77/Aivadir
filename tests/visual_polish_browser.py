"""Reproducible whole-product visual sweep. Every screen uses the actual UI
and local API with fictional example tasks. No screenshot mockups."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from segments_capture import AUDIT_JS, MEASURE
from workspace_browser import serve

VIEWS=(390,768,1440,1920)
GEOMETRY = """() => {
 const sels=['nav','nav .brand','nav button.selected','#heading','#assessment','#workspace-dashboard',
 '#development-workspace','#career-workspace','#career-compare-panel','#lab-workspace','.cbk-panel',
 '.layout','#profile','#results','#myplan','[data-study-week]','#custom-workspace','#custom-inspector','footer','dialog[open]', '#development-detail','.development-map','.pm-plan-detail','.pm-plan-list','.cbk-rail','.cbk-rail button:first-child','.cbk-rail button:last-child','.custom-field-figure','#custom-inspector-title','#custom-close','#dialog #close'];
 const out={};
 for(const sel of sels){let n=document.querySelector(sel);if(!n||!n.checkVisibility({checkVisibilityCSS:true}))continue;const r=n.getBoundingClientRect(),s=getComputedStyle(n);
 out[sel]={x:Math.round(r.x),y:Math.round(r.top+scrollY),w:Math.round(r.width),h:Math.round(r.height),font:s.fontSize,color:s.color};
 }
 return out;
}"""
def run(browser, url, w, folder, without_polish=False):
    ctx=browser.new_context(viewport={'width':w,'height':1080 if w==1920 else 900 if w==1440 else 844},device_scale_factor=1,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    errors=[];bad=[];foreign=[];report={}
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r:foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    page.on('dialog',lambda dialog:dialog.accept())
    def snap(name,modal=False,detail=None):
        page.evaluate('document.fonts.ready')
        if not modal: page.evaluate('scrollTo(0,0)')
        if detail: page.locator(detail).evaluate('(n)=>n.scrollIntoView({block:"start"})')
        page.mouse.move(0,0)
        expect(page.locator('nav button.selected')).to_have_count(1)
        expect(page.locator('nav button.selected')).to_have_attribute('aria-current','page')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name,'overflow')
        ids=page.evaluate("()=>{const ids=[...document.querySelectorAll('[id]')].map(n=>n.id);return ids.filter((id,i)=>ids.indexOf(id)!==i)}")
        assert not ids,(w,name,ids)
        flags=page.evaluate(AUDIT_JS)
        assert not flags,(w,name,flags)
        report[name]={'geometry':page.evaluate(GEOMETRY),'words':page.evaluate(MEASURE),'contrast_flags':flags,
                      'document_height':page.evaluate('document.documentElement.scrollHeight')}
        path=folder/f'{w}-{name}.png'
        page.screenshot(path=str(path),full_page=False,animations='disabled')
        if page.evaluate('document.documentElement.scrollHeight > innerHeight + 20'):
            page.screenshot(path=str(folder/f'{w}-{name}-full.png'),full_page=True,animations='disabled')
    def tab(key, target):
        page.locator('#'+key).click()
        expect(page.locator(target)).to_be_visible()
    def home():
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        expect(page.locator('#workspace-dashboard')).to_be_visible()
    try:
        page.goto(url,wait_until='networkidle')
        if without_polish:
            # Same real data and app, but only the new optional stylesheet is
            # disabled for the two controlled geometry measurements.
            page.locator('link[href="/static/visual-polish.css"]').evaluate('(node)=>node.disabled=true')
        expect(page.locator('#workspace-dashboard')).to_be_visible();snap('01-home-empty')
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        expect(page.locator('#assessment [data-focus]')).to_be_visible();snap('02-worksheet')
        page.get_by_role('radio',name='C',exact=True).check()
        page.get_by_role('button',name='Podsumuj teraz').click()
        expect(page.locator('[data-action-save]')).to_be_visible();snap('03-report')
        page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        tab('development-tab','.development-focus')
        snap('04-development')
        if w==768 and page.locator('[data-dev-jump-map]').is_visible():
            page.locator('[data-dev-jump-map]').click()
            expect(page.locator('.dm-node[aria-pressed=true]')).to_be_focused()
            page.locator('[data-dev-jump-focus]').click()
            expect(page.locator('#development-result-title')).to_be_focused()
        tab('career-tab','#career-detail');snap('05-career')
        if page.locator('#career-compare-toggle').count():
            page.locator('#career-compare-toggle').click()
            page.locator('#career-compare-0').select_option('quality-control')
            page.locator('#career-compare-1').select_option('energy-monitoring')
            snap('06-career-comparison')
        tab('lab','#lab-workspace')
        # The default selected case is diagnosis-delay. Wait for its data rather
        # than racing the async mobile list creation.
        expect(page.locator('#practice-data-table tbody tr')).to_have_count(3)
        snap('07-lab')
        page.locator('[data-cbk-enter]').click();expect(page.locator('.cbk-hero h2')).to_be_visible()
        snap('08-casebook')
        page.locator('[data-cbk-id="documents"]').click()
        expect(page.locator('[data-cbk-id="documents"]')).to_have_attribute('aria-pressed','true')
        page.locator('[data-cbk-id="weigh"]').click()
        expect(page.locator('[data-cbk-id="weigh"]')).to_have_attribute('aria-pressed','true')
        tab('map','#results');expect(page.locator('.pm-inspector')).to_be_visible()
        mobile=page.locator('#map-choice')
        if mobile.is_visible():mobile.select_option('solar')
        else:page.locator('[data-map-choice="solar"]').click()
        snap('09-map')
        page.locator('#results [data-add="solar"]').click()
        expect(page.locator('#myplan .plan-card')).to_be_visible();snap('10-plan')
        if page.locator('.sw-open').is_visible():
            page.locator('.sw-open').click()
            expect(page.locator('[data-study-week]')).to_be_visible();snap('11-week',detail='[data-study-week]' if w<1440 else None)
        tab('custom-tab','#custom-workspace');snap('12-own-empty')
        page.locator('#custom-create').click();expect(page.locator('#custom-dialog')).to_be_visible();snap('13-own-editor',modal=True)
        page.locator('#custom-close').click();expect(page.locator('#custom-dialog')).to_be_hidden()
        page.locator('#custom-create').click();expect(page.locator('#custom-dialog')).to_be_visible()
        page.locator('#custom-title').fill('Pomiary kontrolne')
        page.locator('#custom-description').fill('Porównaj trzy wymiary z fikcyjnego stanowiska.')
        page.locator('#custom-success').fill('Karta zawiera trzy wymiary i jednostki.')
        page.locator('#custom-skill').select_option('precision')
        if page.locator('.custom-editor-additional').count() and page.locator('.custom-editor-additional').get_attribute('open') is None: page.locator('.custom-editor-additional>summary').click()
        page.locator('#custom-secondary-1').select_option('planning')
        page.locator('#custom-minutes').fill('25')
        page.locator('#custom-save').click()
        expect(page.locator('#custom-dialog')).to_be_hidden()
        page.locator('.custom-task').first.locator('button[data-custom-select]').click() if page.locator('.custom-task').first.locator('button[data-custom-select]').count() else page.locator('[data-custom-select]').first.click()
        expect(page.locator('#custom-inspector-title')).to_have_text('Pomiary kontrolne')
        snap('14-own-populated')
        home();snap('15-home-progress')
        page.locator('#help').click();expect(page.locator('#dialog')).to_be_visible();snap('16-help',modal=True)
        page.locator('#close').click()
        assert not errors and not bad and not foreign,(errors,bad,foreign)
        (folder/f'{w}-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(f'{w}: {len(report)} screens, no overflow/duplicate IDs, unexpected network/JS/HTTP',flush=True)
    finally:ctx.close()
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--chromium')
    parser.add_argument('--without-polish',action='store_true');parser.add_argument('--screenshots',type=Path,required=True);parser.add_argument('--width',type=int,action='append',choices=VIEWS)
    a=parser.parse_args();a.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium or None)
        try:
            for w in a.width or (1440,1920,390,768):run(browser,url,w,a.screenshots,a.without_polish)
        finally:browser.close()
