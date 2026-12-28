"""Publiczny E2E: od pustego planu i wyboru zadań do dobrowolnej propozycji tygodnia.
python tests/study_week_browser.py [--chromium ŚCIEŻKA] [--screenshots KATALOG]
"""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from browser_flow import local_server

PATH = '/api/study-week'
DAYS = ['2027-01-0'+str(n) for n in range(4,10)] + ['2027-01-10']


def export(page):
    with page.expect_download() as downloaded:
        page.get_by_role('button',name='Pobierz plik').click()
    return json.loads(Path(downloaded.value.path()).read_text(encoding='utf-8'))


def restore(page,data):
    if page.locator('#history-section').count():
        section=page.locator('#history-section').element_handle()
    else:
        section=None
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/plan/restore-v3'):
        page.locator('#import-file').set_input_files({'name':'moj-plan.json','mimeType':'application/json',
            'buffer':json.dumps(data,ensure_ascii=False).encode('utf-8')})
    if section:
        page.wait_for_function('(old) => !old.isConnected',arg=section)
        section.dispose()
    expect(page.locator('#notice')).to_contain_text('Wczytano')


def capture(page,path,width,stage):
    root=page.locator('[data-study-week]')
    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth+1'), stage
    assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), stage
    if path:
        root.scroll_into_view_if_needed()
        root.screenshot(path=str(path/f'{width}-tydzien-{stage}.png'))


def choose(page,ids):
    page.locator('[data-week-open]').click()
    for key in ids:
        page.locator(f'[data-week-task="{key}"]').check()
    page.locator('[data-week-continue]').click()
    page.locator('[data-week-start]').fill(DAYS[0])
    page.locator('[data-week-start]').press('Tab')


def set_day(page,date,minutes,onsite=False):
    page.locator(f'[data-week-day="{date}"]').click()
    cb=page.locator('[data-week-include]')
    if not cb.is_checked():cb.check()
    page.locator('[data-week-minutes]').fill(str(minutes))
    page.locator('[data-week-onsite]').set_checked(onsite)


def submit(page):
    page.locator('[data-week-submit]').click()
    expect(page.locator('[data-week-result]')).to_be_visible()


def run(browser,base,width,shots):
    c=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    p=c.new_page();p.set_default_timeout(6500)
    errors,requests,other=[],[],[]
    p.on('pageerror',lambda exc:errors.append(str(exc)))
    p.on('dialog',lambda dialog:dialog.accept())
    def observe(req):
        loc=urlsplit(req.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:other.append(req.url)
        if req.method=='POST' and loc.path==PATH:requests.append(req.post_data_json)
    p.on('request',observe)
    try:
        p.goto(base,wait_until='networkidle');p.locator('#plan').click()
        expect(p.locator('[data-study-week]')).to_have_count(0)
        data=export(p)
        # Also obtain a genuine task using the ordinary, illustrated learner journey.
        p.locator('#assessment-tab').click()
        p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click()
        p.get_by_role('radio',name='C',exact=True).check()
        p.get_by_role('button',name='Podsumuj teraz').click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click()
        p.locator('[data-assign]:visible').first.click()
        expect(p.locator('#myplan .plan-card')).to_be_visible()
        genuine=export(p);assert len(genuine['entries'])==len(genuine['history']['attempts'])==1
        real_id=next(iter(genuine['entries']))
        choose(p,[real_id]);set_day(p,DAYS[0],120,True)
        assert not requests
        submit(p);expect(p.locator(f'[data-week-scheduled="{real_id}"]')).to_be_visible()
        assert len(requests)==1 and set(requests[-1])=={'entries','days'} and not requests[-1]['entries'][0]['done']
        assert export(p)==genuine
        p.reload(wait_until='networkidle');p.locator('#plan').click()
        expect(p.locator('[data-study-week]')).to_have_count(0)
        requests.clear()
        # A second, multi-task source plan is entered through the public portable
        # format, never localStorage or private state/interaction hooks.
        data['entries']={'line':{'done':False,'due':'2027-01-05','duty':False},
             'guide':{'done':False,'due':None,'duty':True}, 'bench':{'done':False,'due':None,'duty':False},
             'quality':{'done':True,'due':None,'duty':False}, 'solar':{'done':False,'due':'2027-01-03','duty':False},
             'stock':{'done':False,'due':None,'duty':False}}
        restore(p,data);source=export(p)
        capture(p,shots,width,'start')
        p.locator('[data-week-open]').click()
        expect(p.locator('[data-week-task]:checked')).to_have_count(0)
        expect(p.locator('[data-week-continue]')).to_be_disabled()
        for key in ('line','guide','bench','quality','solar'):p.locator(f'[data-week-task="{key}"]').check()
        capture(p,shots,width,'wybor')
        p.locator('[data-week-continue]').click()
        start=p.locator('[data-week-start]')
        start.fill(DAYS[0]);start.press('Tab')
        expect(p.locator('[data-week-day]')).to_have_count(7)
        expect(p.locator('[data-week-include]')).not_to_be_checked()
        expect(p.locator('[data-week-onsite]')).not_to_be_checked()
        expect(p.locator('[data-week-minutes]')).to_be_disabled()
        expect(p.locator('[data-week-minutes]')).to_have_value('0')
        expect(p.locator('[data-week-submit]')).to_be_disabled()
        set_day(p,DAYS[0],45)
        set_day(p,DAYS[1],30)
        set_day(p,DAYS[2],0)  # real zero, differs from omitted Thursday
        assert not requests
        p.locator(f'[data-week-day="{DAYS[0]}"]').click()
        capture(p,shots,width,'dostepnosc')
        submit(p);assert len(requests)==1
        body=requests[-1]
        assert set(body)=={'entries','days'} and all(set(e)=={'id','done','due','duty'} for e in body['entries'])
        assert {e['id'] for e in body['entries']}=={'line','guide','bench','quality','solar'}
        assert 'stock' not in json.dumps(body) and 'profile' not in body and 'history' not in body
        assert body['days']==[{'date':DAYS[i],'minutes':n,'onsite':False} for i,n in enumerate([45,30,0])]
        expect(p.locator('[data-week-result-day]')).to_have_count(7)
        expect(p.locator('.sw-result-numbers')).to_contain_text('2 / 4')
        expect(p.locator('[data-week-scheduled=guide]')).to_be_visible()  # non-greedy 45+30 packing
        p.locator(f'[data-week-result-day="{DAYS[1]}"]').click()
        expect(p.locator('[data-week-scheduled=line]')).to_be_visible()
        p.locator(f'[data-week-result-day="{DAYS[2]}"]').click()
        expect(p.locator('[data-week-detail]')).to_contain_text('zerowy budżet')
        p.locator(f'[data-week-result-day="{DAYS[3]}"]').click()
        expect(p.locator('[data-week-detail]')).to_contain_text('nie podano czasu')
        p.locator('[data-week-conflict=bench] summary').click()
        expect(p.locator('[data-week-conflict=bench]')).to_contain_text('nie wskazano dostępu')
        p.locator('[data-week-conflict=solar] summary').click()
        expect(p.locator('[data-week-conflict=solar]')).to_contain_text('przed pierwszym')
        p.get_by_text('Już ukończone: 1',exact=False).click()
        expect(p.locator('.sw-completed')).to_contain_text('Kontrola wymiarów')
        p.locator(f'[data-week-result-day="{DAYS[0]}"]').click()
        capture(p,shots,width,'rozklad')
        assert len(requests)==1 and export(p)==source
        # A deliberate onsite declaration fits the practical task; unselected task remains excluded.
        p.locator('[data-week-change]').click()
        set_day(p,DAYS[2],45,True)
        submit(p)
        expect(p.locator('.sw-result-numbers')).to_contain_text('3 / 4')
        p.locator(f'[data-week-result-day="{DAYS[2]}"]').click()
        expect(p.locator('[data-week-scheduled=bench]')).to_be_visible()
        expect(p.locator('[data-week-conflict=bench]')).to_have_count(0)
        # Changing the date window never moves volunteered capacity to another weekday/date.
        p.locator('[data-week-change]').click();start=p.locator('[data-week-start]')
        start.fill('2027-02-01');start.press('Tab')
        expect(p.locator('[data-week-submit]')).to_be_disabled()
        expect(p.locator('[data-week-onsite]')).not_to_be_checked()
        # Explicit zero is allowed, but fractions / >480 / missing number aren't.
        set_day(p,'2027-02-01',0)
        field=p.locator('[data-week-minutes]')
        for bad in ('481','-1','1.5',''):
            field.fill(bad);expect(p.locator('[data-week-submit]')).to_be_disabled()
        field.fill('10');expect(p.locator('[data-week-submit]')).to_be_enabled()
        submit(p)
        expect(p.locator('[data-week-conflict=guide]')).to_contain_text('Potrzebna dłuższa sesja')
        p.locator('[data-week-conflict=guide] summary').click()
        expect(p.locator('[data-week-conflict=guide]')).to_contain_text('brakuje 35 min')
        # Successful retry after conflicting server bodies never manufactures a plotted result.
        p.locator('[data-week-change]').click()
        def bad(r):
            payload=r.fetch().json();payload['summary']['scheduled_minutes']+=1
            r.fulfill(status=200,json=payload)
        p.route('**'+PATH,bad)
        p.locator('[data-week-submit]').click()
        expect(p.locator('[data-study-week] [role=status]')).to_contain_text('Nie udało się potwierdzić')
        expect(p.locator('[data-week-result]')).to_have_count(0)
        p.unroute('**'+PATH,bad)
        submit(p)
        assert len(requests)==5
        # Leaving during a suspended calculation must not consent for the next screen.
        p.locator('[data-week-change]').click()
        held=[];p.route('**'+PATH,lambda route:held.append(route))
        p.locator('[data-week-submit]').click()
        expect(p.locator('[data-study-week] [role=status]')).to_contain_text('Układam')
        p.locator('#assessment-tab').click()
        expect(p.locator('#myplan')).to_be_hidden()
        assert len(held)==1;held[0].fulfill(status=200,json={});p.unroute('**'+PATH)
        p.locator('#plan').click()
        expect(p.locator('[data-week-open]')).to_be_visible()
        expect(p.locator('[data-week-result]')).to_have_count(0)
        assert export(p)==source and len(requests)==6
        # Fully completed and capacity conflict are different from not doing anything.
        choose(p,['line','guide']);set_day(p,DAYS[0],45);submit(p)
        expect(p.locator('[data-week-scheduled=line]')).to_be_visible()
        conflict=p.locator('[data-week-conflict=guide]');conflict.locator('summary').click()
        expect(conflict).to_contain_text('Pozostały czas nie wystarcza')
        expect(conflict).to_contain_text('brakuje 30 min');expect(conflict).to_contain_text('Czas zajmują:')
        p.locator('[data-week-change]').click();set_day(p,DAYS[0],0);submit(p)
        for key in ('line','guide'):
            expect(p.locator(f'[data-week-conflict="{key}"]')).to_contain_text('Brak czasu w wybranych dniach')
        p.locator('[data-week-close]').click()
        choose(p,['quality']);set_day(p,DAYS[0],0);submit(p)
        expect(p.locator('.sw-result-numbers')).to_contain_text('już ukończone')
        expect(p.locator('.sw-result-numbers')).not_to_contain_text('0 / 0')
        expect(p.locator('[data-week-conflict]')).to_have_count(0)
        assert len(requests)==9 and export(p)==source
        # A shared day is actually divided into complete exercises, using their
        # durations rather than decorative tick marks or invented clock times.
        p.locator('[data-week-close]').click()
        choose(p,['line','guide','stock','bench'])
        set_day(p,DAYS[0],95);set_day(p,DAYS[2],60,True);set_day(p,DAYS[4],75);set_day(p,DAYS[6],50)
        submit(p)
        expect(p.locator('.sw-result-numbers')).to_contain_text('4 / 4')
        b=p.locator(f'[data-week-result-day="{DAYS[0]}"]')
        n=p.locator('[data-week-scheduled]').count()
        assert n>=2 and b.locator('.sw-divide').count()==n-1
        assert 'min' in b.get_attribute('title')
        capture(p,shots,width,'sesje')
        assert len(requests)==10 and export(p)==source
        assert p.evaluate('localStorage.length + sessionStorage.length')==0 and not c.cookies()
        assert not errors and not other,(errors,other)
        print(f'OK {width}: rzeczywista próba → własne zadanie → tydzień; pięć przyczyn konfliktu, jawne dane, retry i nienaruszony plan.',flush=True)
    finally:c.close()

if __name__=='__main__':
    a=ArgumentParser(description=__doc__);a.add_argument('--chromium');a.add_argument('--screenshots',type=Path);a.add_argument('--width',nargs='+',type=int,default=[390,768,1440]);args=a.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in args.width:run(browser,base,width,args.screenshots)
        finally:browser.close()
