"""Both opt-in tools on one real Mój plan screen, including keyboard navigation.
python tests/plan_tools_browser.py --chromium /tmp/chromium [--screenshots DIRECTORY]
"""
from argparse import ArgumentParser
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from browser_flow import local_server
from progress_browser import record, EARLIER,LATER,public_import,public_export,pick,send,select_skill
from study_week_browser import DAYS,set_day,submit

def check_layout(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    for s in ('[data-study-week]','[data-progress]'):
        n=page.locator(s)
        if n.is_visible():assert n.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1')

def screenshot(page,path,width,stage,element=None):
    check_layout(page)
    if path:
        target=page.locator(element) if element else page
        target.screenshot(path=str(path/f'{width}-plan-{stage}.png'))

def contrast(browser,base,shots):
    # Browser emulation of Windows forced colors: the week must not become
    # a white-on-white plot even if there is literally only one exercise.
    c=browser.new_context(viewport={'width':768,'height':900},locale='pl-PL',forced_colors='active')
    try:
        p=c.new_page();p.goto(base,wait_until='networkidle');p.locator('#plan').click()
        data=public_export(p);data['entries']={'line':{'done':False,'due':None,'duty':False}}
        data['history']['attempts']=[record(1,EARLIER),record(2,LATER)]
        public_import(p,data)
        p.locator('[data-week-open]').click();p.locator('[data-week-task=line]').check();p.locator('[data-week-continue]').click()
        p.locator('[data-week-start]').fill(DAYS[0]);p.locator('[data-week-start]').press('Tab');set_day(p,DAYS[0],60);submit(p)
        pick(p,0,1);send(p)
        colors=p.evaluate('''() => {
          const color=name=>{const el=document.createElement('span');el.style.cssText='forced-color-adjust:none;color:'+name;document.body.append(el);const val=getComputedStyle(el).color;el.remove();return val;};
          const c=sel=>getComputedStyle(document.querySelector(sel)).backgroundColor;
          return {canvas:color('Canvas'),ink:color('CanvasText'),highlight:color('Highlight'),
            week:c('.sw-used'),free:getComputedStyle(document.querySelector('.sw-capacity')).backgroundImage,
            stem:c('.pg-stem'),point:c('.pg-series[data-record=B] .pg-point')};
        }''')
        assert colors['week']==colors['point']==colors['highlight']!=colors['canvas'],colors
        assert colors['stem']==colors['ink']!=colors['canvas'] and colors['free']!='none',colors
        screenshot(p,shots,768,'kontrast-tydzien','[data-study-week]');screenshot(p,shots,768,'kontrast-postep','[data-progress]')
        print('OK 768 forced colors: serie i zakres czasu odróżnialne w systemowej palecie przy realnym wyniku.',flush=True)
    finally:c.close()

def run(browser,base,width,shots):
    c=browser.new_context(viewport={'width':width,'height':900},locale='pl-PL',accept_downloads=True)
    p=c.new_page();p.set_default_timeout(6500)
    week,progress,errors,external=[],[],[],[]
    def observe(r):
        loc=urlsplit(r.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:external.append(r.url)
        if r.method=='POST' and loc.path in ('/api/learning-progress','/api/study-week'):
            (week if loc.path.endswith('study-week') else progress).append(r.post_data_json)
    p.on('request',observe);p.on('pageerror',lambda e: errors.append(str(e)))
    try:
        p.goto(base,wait_until='networkidle');p.locator('#plan').click()
        expect(p.locator('[data-plan-jumps]')).to_have_count(0)
        data=public_export(p)
        data['entries']={key:{'done':False,'due':None,'duty':False} for key in ('line','guide','stock','bench','quality','solar')}
        empty_score=[(4,0)]*5
        data['history']['attempts']=[record(i,rows) for i,rows in enumerate([EARLIER,LATER,empty_score,empty_score,EARLIER,LATER,EARLIER,LATER],1)]
        public_import(p,data);source=public_export(p);assert not week and not progress
        p.evaluate('window.scrollTo(0,0)')
        group=p.locator('[data-plan-jumps]')
        assert group.is_visible() and group.bounding_box()['y']+group.bounding_box()['height']<600
        print(f'{width}: skróty do tygodnia i historii na wysokości {round(group.bounding_box()["y"])} px',flush=True)
        screenshot(p,shots,width,'start')
        p.locator('[data-week-jump=week]').focus();p.keyboard.press('Enter')
        expect(p.locator('[data-week-open]')).to_be_focused();assert not week
        p.keyboard.press('Enter')
        p.locator('[data-week-task=guide]').check();p.locator('[data-week-task=bench]').check()
        p.locator('[data-week-continue]').press('Enter')
        p.locator('[data-week-start]').fill(DAYS[0]);p.locator('[data-week-start]').press('Tab')
        first=p.locator(f'[data-week-day="{DAYS[0]}"]');last=p.locator(f'[data-week-day="{DAYS[-1]}"]')
        first.focus();p.keyboard.press('End');expect(last).to_be_focused()
        p.keyboard.press('ArrowRight');expect(first).to_be_focused()
        p.keyboard.press('Tab');expect(p.locator('[data-week-include]')).to_be_focused()
        p.keyboard.press('Space');p.locator('[data-week-preset="45"]').press('Enter')
        set_day(p,DAYS[1],0)
        submit(p);assert len(week)==1
        expect(p.locator('[data-week-scheduled=guide]')).to_be_visible()
        zero=p.locator(f'[data-week-result-day="{DAYS[1]}"]')
        expect(zero).to_contain_text('0 min');expect(zero).not_to_contain_text('0 / 0')
        empty=p.locator(f'[data-week-result-day="{DAYS[2]}"]');expect(empty).to_contain_text('Brak wpisu')
        one=p.locator(f'[data-week-result-day="{DAYS[0]}"]')
        one.focus();p.keyboard.press('ArrowDown');expect(zero).to_be_focused();expect(p.locator('[data-week-detail]')).to_contain_text('zerowy budżet')
        p.keyboard.press('ArrowDown');expect(empty).to_be_focused();expect(p.locator('[data-week-detail]')).to_contain_text('nie podano czasu')
        p.keyboard.press('Home');expect(one).to_be_focused();assert len(week)==1
        p.locator('[data-week-alternative]').click()
        expect(p.locator('[data-week-submit]')).to_be_disabled()
        expect(p.locator('[data-week-start]')).to_have_count(0)
        p.locator('[data-week-return-a]').click()
        expect(p.locator('[data-week-scheduled=guide]')).to_be_visible()
        assert len(week)==1 and public_export(p)==source
        p.locator('[data-week-alternative]').click()
        set_day(p,DAYS[0],45,True)
        submit(p)
        assert len(week)==2 and week[0]['entries']==week[1]['entries']
        assert week[0]['days']==[{'date':DAYS[0],'minutes':45,'onsite':False},{'date':DAYS[1],'minutes':0,'onsite':False}]
        assert week[1]['days'][0]=={'date':DAYS[0],'minutes':45,'onsite':True}
        expect(p.locator('[data-week-scheduled=bench]')).to_be_visible()
        box=p.locator('[data-week-comparison]')
        expect(box.locator('tbody tr:nth-child(1) td').first).to_have_text('1')
        expect(box.locator('tbody tr:nth-child(2) td').first).to_have_text('1')
        box.locator('summary').click()
        expect(box.locator('[data-week-shift]')).to_have_count(2)
        expect(box.locator('[data-week-shift=bench]+dd')).to_contain_text('A: Brak wskazanego stanowiska')
        expect(box.locator('[data-week-shift=guide]+dd')).to_contain_text('B: Pozostały czas nie wystarcza')
        screenshot(p,shots,width,'porownanie-budzetow','[data-study-week]')
        p.locator('[data-week-change]').click();set_day(p,DAYS[0],90,True);submit(p)
        expect(box.locator('tbody tr:nth-child(1) td').first).to_have_text('1')
        expect(box.locator('tbody tr:nth-child(2) td').first).to_have_text('2')
        p.locator('[data-week-only-b]').click();expect(box).to_have_count(0)
        assert len(week)==3 and public_export(p)==source
        p.locator('[data-week-jump=history]').press('Enter')
        expect(p.locator('#history-title')).to_be_focused();assert not progress
        pick(p,0,1);send(p)
        if p.locator('[data-progress-mobile]').is_visible():
            select_skill(p,'handover')
        else:
            diagnosis=p.locator('[data-progress-skill=diagnosis]');diagnosis.focus()
            p.keyboard.press('End');expect(p.locator('[data-progress-skill=systems]')).to_be_focused()
            p.keyboard.press('ArrowUp');expect(p.locator('[data-progress-skill=handover]')).to_be_focused()
        expect(p.locator('[data-progress-unanswered]')).to_be_visible()
        expect(p.locator('[data-progress-detail] .pg-axis')).to_have_count(0)
        screenshot(p,shots,width,'brak-odpowiedzi','[data-progress]')
        pick(p,2,3);send(p)
        # Both *fully answered* with 0 correct: unlike no answers, a score of
        # zero is a valid observation and belongs on the paired diagram.
        expect(p.locator('[data-progress-detail] .pg-value')).to_have_text(['0','0'])
        expect(p.locator('[data-progress-unanswered]')).to_have_count(0)
        assert len(week)==3 and len(progress)==2 and public_export(p)==source
        assert p.evaluate('localStorage.length+sessionStorage.length')==0 and not c.cookies()
        assert not errors and not external,(errors,external)
        print(f'OK {width}: klawiatura, grafiki braku/zera, dwa własne budżety, brak zmian w pliku i brak dodatkowej sieci.',flush=True)
    finally:c.close()

if __name__=='__main__':
    a=ArgumentParser(description=__doc__);a.add_argument('--chromium');a.add_argument('--screenshots',type=Path);a.add_argument('--width',type=int,nargs='+',default=[320,390,768,1440,1920]);opt=a.parse_args()
    if opt.screenshots:opt.screenshots.mkdir(parents=True,exist_ok=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=opt.chromium or None)
        try:
            for w in opt.width:run(browser,base,w,opt.screenshots)
            contrast(browser,base,opt.screenshots)
        finally:browser.close()
