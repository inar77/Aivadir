"""Selection remains distinct from keyboard focus under Chromium forced colours."""
from argparse import ArgumentParser
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
from browser_flow import local_server


def check(browser,base,width,forced,out,require_fix=True):
    context=browser.new_context(viewport={'width':width,'height':900 if width>500 else 850},
        forced_colors='active' if forced else 'none',reduced_motion='reduce')
    p=context.new_page();p.set_default_timeout(10000);errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
    mode='forced' if forced else 'normal';data=[]
    def activate(loc):
        loc=loc.first;expect(loc).to_be_visible(timeout=12000);handle=loc.element_handle()
        for i in range(160):
            if p.evaluate('(e)=>document.activeElement===e',handle):
                assert p.evaluate('(e)=>e.matches(":focus-visible")',handle)
                ring=p.evaluate('(e)=>{const s=getComputedStyle(e);return s.outlineStyle!=="none"&&parseFloat(s.outlineWidth)>=1||s.boxShadow!=="none"}',handle)
                assert ring,loc
                handle.dispose();p.keyboard.press('Enter');return
            p.keyboard.press('Tab')
        handle.dispose();raise AssertionError('No native tab reach '+str(loc))
    def verify(group,state):
        loc=p.locator(group)
        selected=p.locator(group+state)
        assert selected.count()==1
        rows=loc.evaluate_all("""ns=>ns.map(n=>{const s=getComputedStyle(n),label=getComputedStyle(n.querySelector("b")||n);return{label:n.innerText.trim(),
                       selected:n.hasAttribute('aria-current')||n.getAttribute('aria-pressed')==='true',
                       line:s.borderBottomStyle,width:parseFloat(s.borderBottomWidth),outline:s.outlineStyle,decoration:label.textDecorationLine,decorationStyle:label.textDecorationStyle}})""")
        if forced and require_fix:
            assert all((r['line']=='double' and r['width']>=3 and r['decoration']=='underline' and r['decorationStyle']=='double') if r['selected'] else r['line']!='double' for r in rows),rows
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        data.append(rows)
    def shot(name,selector):
        if out:
            loc=p.locator(selector);expect(loc).to_be_visible();p.evaluate('document.fonts.ready')
            loc.screenshot(path=str(out/f'{mode}-{width}-{name}.png'),animations='disabled')
    try:
        p.goto(base,wait_until='networkidle')
        expect(p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru')).to_be_visible()
        verify('header nav>button:not(#help)','[aria-current=page]')
        shot('nav','header nav')
        activate(p.locator('#lab'));expect(p.get_by_role('button',name='Teczki robocze')).to_be_visible()
        verify('header nav>button:not(#help)','[aria-current=page]')
        verify('.cbk-mode button','[aria-pressed=true]')
        shot('classic-mode','.cbk-mode')
        activate(p.get_by_role('button',name='Teczki robocze'));expect(p.locator('[data-cbk-id="documents"]')).to_be_visible()
        verify('.cbk-mode button','[aria-pressed=true]');verify('.cbk-rail button','[aria-pressed=true]')
        shot('book-mode','.cbk-mode');shot('book-first','.cbk-rail')
        activate(p.locator('[data-cbk-id="documents"]'))
        expect(p.get_by_role('heading',name='Kontrola załączników')).to_be_visible()
        verify('.cbk-rail button','[aria-pressed=true]');shot('book-other','.cbk-rail')
        assert not errors,errors
        print(f'{width}px {mode}: selection audited, keyboard focus, no overflow',flush=True)
        return data
    finally:context.close()


if __name__=='__main__':
    a=ArgumentParser();a.add_argument('--chromium');a.add_argument('--screenshots',type=Path);a.add_argument('--baseline-observe',action='store_true');args=a.parse_args()
    if args.screenshots:args.screenshots.mkdir(exist_ok=True,parents=True)
    records={}
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for width in (390,720):
                for forced in (False,True):records[f'{width}-{forced}']=check(browser,base,width,forced,args.screenshots,not args.baseline_observe)
        finally:browser.close()
    if args.screenshots:(args.screenshots/'selection.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
