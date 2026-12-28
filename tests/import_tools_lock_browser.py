"""Public UI regression: already requested plan tools versus a confirmed V3 restore.
Runs local controllers and routes against the real FastAPI app; only the timing
of a genuine HTTP response and the explicitly named failure are injected.
"""
from argparse import ArgumentParser
from collections import Counter
import json,time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import Error as BrowserError,expect,sync_playwright
from browser_flow import local_server
from progress_browser import record,EARLIER,LATER,public_import,public_export,pick,send,select_skill
from study_week_browser import choose,set_day,submit,DAYS

PROGRESS='/api/learning-progress'
WEEK='/api/study-week'
RESTORE='/api/plan/restore-v3'

def until(p,test):
    end=time.monotonic()+7
    while not test() and time.monotonic()<end:p.wait_for_timeout(15)
    assert test(),'Brak właściwego żądania w sieci.'

def deliver(held):
    route,body=held
    try:route.fulfill(status=200,json=body)
    except BrowserError as e:
        # Some browser/protocol versions reject fulfil on a cancelled route.
        if not any(w in str(e) for w in ('aborted','already handled','interception','Invalid Interception')):raise

def file(p,a):
    with p.expect_file_chooser() as picker:p.locator('#import-plan').click()
    picker.value.set_files({'name':'test-przywrocenia.json','mimeType':'application/json','buffer':json.dumps(a).encode()})

def run(browser,base,width,case,proof):
    c=browser.new_context(viewport={'width':width,'height':900},locale='pl-PL',accept_downloads=True)
    p=c.new_page();p.set_default_timeout(6800)
    errors,foreign=[],[];posts=Counter();failures=[];hold={k:[] for k in (PROGRESS,WEEK,RESTORE)};gated={k:True for k in hold}
    decline=[False];dialogs=[]
    def respond(d):
        dialogs.append((d.message,decline[0]));d.dismiss() if decline[0] else d.accept()
    def intercept(route):
        path=urlsplit(route.request.url).path
        if not gated[path]:route.continue_();return
        real=route.fetch();assert real.ok,(real.status,path)
        hold[path].append((route,real.json()));real.dispose()
    def observe(r):
        loc=urlsplit(r.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:foreign.append(r.url)
        if r.method=='POST' and loc.path in hold:posts[loc.path]+=1
    p.on('dialog',respond)
    p.on('request',observe);p.on('requestfailed',lambda r:failures.append((urlsplit(r.url).path,r.failure)))
    p.on('pageerror',lambda e:errors.append(str(e)))
    capture=lambda path:proof/f'{width}-import-{case}-{path}.png'
    try:
        p.goto(base,wait_until='networkidle');p.locator('#plan').click();zero=public_export(p)
        archive=json.loads(json.dumps(zero));archive['entries']={'line':{'done':False,'due':None,'duty':False}}
        archive['history']['attempts']=[record(1,EARLIER),record(2,LATER)]
        public_import(p,archive);start=public_export(p)
        # A is a genuine response. B is individually changed. Both selected
        # records and this B budget must survive a failed/expired import.
        choose(p,['line']);set_day(p,DAYS[0],60);submit(p);p.locator('[data-week-alternative]').click()
        set_day(p,DAYS[0],75);pick(p,0,1)
        if case=='rendered':send(p);submit(p)
        for k in hold:p.route('**'+k,intercept)
        before=posts.copy()
        if case!='rendered':
            p.locator('[data-progress-submit]').click();p.locator('[data-week-submit]').click()
            until(p,lambda:len(hold[PROGRESS])==len(hold[WEEK])==1)
        else:
            expect(p.locator('[data-progress-result]')).to_be_visible()
            expect(p.locator('[data-week-comparison]')).to_be_visible()
        new=json.loads(json.dumps(zero));new['entries']={'guide':{'done':False,'due':None,'duty':False}}
        decline[0]=case=='declined'
        started=time.monotonic();file(p,new)
        if case=='declined':
            until(p,lambda:any(no and 'Zastąpić' in prompt for prompt,no in dialogs))
            decline[0]=False
            for k in (WEEK,PROGRESS):deliver(hold[k][0])
            expect(p.locator('[data-progress-result]')).to_be_visible();expect(p.locator('[data-week-comparison]')).to_be_visible()
            assert not hold[RESTORE] and posts[RESTORE]==before[RESTORE] and public_export(p)==start
        else:
            until(p,lambda:len(hold[RESTORE])==1)
            for sel in ('[data-study-week]','[data-progress]','#history-section'):
                assert p.locator(sel).evaluate('n=>n.inert')
                expect(p.locator(sel)).to_have_attribute('aria-busy','true')
            assert not p.locator('#myplan').evaluate('n=>n.inert') and p.locator('#export-plan').is_enabled()
            if case=='rendered':
                expect(p.locator('[data-progress-result]')).to_be_hidden()
                expect(p.locator('[data-week-result]')).to_be_hidden()
            elif case not in ('reset','success-late'):
                for k in (WEEK,PROGRESS):deliver(hold[k][0])
                # Wait until both genuine network requests have actually been cancelled.
                until(p,lambda:{PROGRESS,WEEK}<=set(k for k,why in failures if why and 'ABORTED' in why))
                expect(p.locator('[data-progress-result]')).to_have_count(0);expect(p.locator('[data-week-result]')).to_have_count(0)
            if proof and case in ('rendered','error'):p.screenshot(path=str(capture('wstrzymanie')),animations='disabled')
            if case in ('success','success-late'):
                deliver(hold[RESTORE][0]);expect(p.locator('#notice')).to_contain_text('Wczytano')
                if case=='success-late':
                    for k in (WEEK,PROGRESS):deliver(hold[k][0])
                expect(p.locator('#history-section .pm-history-row')).to_have_count(0)
                expect(p.locator('[data-progress-result]')).to_have_count(0);expect(p.locator('[data-week-result]')).to_have_count(0)
                assert set(public_export(p)['entries'])=={'guide'}
            elif case=='reset':
                p.locator('#clear').click();p.locator('#plan').click()
                for k in (WEEK,PROGRESS,RESTORE):deliver(hold[k][0])
                expect(p.locator('#history-section')).to_have_attribute('aria-busy','false')
                expect(p.locator('[data-study-week]')).to_have_count(0);assert public_export(p)==zero
            else:
                if case=='timeout':
                    expect(p.locator('#notice')).to_contain_text('nie odpowiedział na czas',timeout=20000)
                    assert time.monotonic()-started>=14.4
                    deliver(hold[RESTORE][0])
                else:
                    hold[RESTORE][0][0].fulfill(status=503,json={'reason':'intencjonalny brak połączenia'})
                    expect(p.locator('#notice')).to_contain_text('Bieżące dane są bez zmian')
                for sel in ('[data-study-week]','[data-progress]','#history-section'):
                    expect(p.locator(sel)).to_have_attribute('aria-busy','false')
                    assert not p.locator(sel).evaluate('n=>n.inert')
                assert public_export(p)==start
                if case=='rendered':
                    expect(p.locator('[data-progress-result]')).to_be_visible();expect(p.locator('[data-week-comparison]')).to_be_visible()
                    assert posts[WEEK]==before[WEEK] and posts[PROGRESS]==before[PROGRESS]
                else:
                    expect(p.locator('[data-progress-before]')).to_have_value('0');expect(p.locator('[data-progress-after]')).to_have_value('1')
                    expect(p.locator('[data-week-minutes]')).to_have_value('75');expect(p.locator('[data-week-include]')).to_be_checked()
                    expect(p.locator('[data-week-submit]')).to_have_text('Porównaj z wariantem A')
                    expect(p.locator('[data-week-submit]')).to_be_enabled();expect(p.locator('[data-progress-submit]')).to_be_enabled()
                    assert posts[WEEK]==before[WEEK]+1 and posts[PROGRESS]==before[PROGRESS]+1
                    if proof and case=='error':p.screenshot(path=str(capture('ponowienie')),animations='disabled')
                    for k in gated:gated[k]=False
                    send(p);submit(p);expect(p.locator('[data-week-comparison]')).to_be_visible()
                    assert posts[WEEK]==before[WEEK]+2 and posts[PROGRESS]==before[PROGRESS]+2 and public_export(p)==start
            if case in ('success','success-late','reset'):
                assert posts[WEEK]==before[WEEK]+1 and posts[PROGRESS]==before[PROGRESS]+1
        assert not errors and not foreign and not p.evaluate('localStorage.length+sessionStorage.length') and not c.cookies()
        print(f'PASS {width}px {case}: dwa narzędzia, świadome wznowienie lub stan docelowy; {time.monotonic()-started:.1f} s.',flush=True)
    finally:c.close()

def ready_and_remount(browser,base,width):
    # A *ready*, not-yet-submitted editor is a separate edge case: ordinary
    # pointer or keyboard focus cannot confirm data for the departing plan.
    c=browser.new_context(viewport={'width':width,'height':900},locale='pl-PL');p=c.new_page();p.on('dialog',lambda d:d.accept())
    posted=[];held=[]
    p.on('request',lambda r:posted.append(urlsplit(r.url).path) if r.method=='POST' else None)
    try:
        p.goto(base);p.locator('#plan').click();a=public_export(p)
        a['entries']={'line':{'done':False,'due':None,'duty':False}}
        a['history']['attempts']=[record(1,EARLIER),record(2,LATER)]
        public_import(p,a);pick(p,0,1);choose(p,['line']);set_day(p,DAYS[0],75)
        p.route('**'+RESTORE,lambda r:held.append(r));file(p,a);until(p,lambda:len(held)==1)
        for sel in ('[data-week-submit]','[data-progress-submit]'):
            n=p.locator(sel);n.evaluate("n=>n.scrollIntoView({block:'center',behavior:'instant'})")
            box=n.bounding_box();p.mouse.click(box['x']+8,box['y']+8)
            assert not n.evaluate("n=>{n.focus();return document.activeElement===n}")
        assert not any(k in posted for k in (WEEK,PROGRESS))
        p.locator('#map').click();p.locator('#plan').click()
        for sel in ('[data-study-week]','[data-progress]'):
            assert p.locator(sel).evaluate('n=>n.inert')
        held[0].fulfill(status=503,json={})
        expect(p.locator('#notice')).to_contain_text('Bieżące dane są bez zmian')
        for sel in ('[data-study-week]','[data-progress]'):
            expect(p.locator(sel)).to_have_attribute('aria-busy','false')
        p.locator('[data-week-open]').click();p.locator('[data-progress-open]').click()
        assert not any(k in posted for k in (WEEK,PROGRESS))
        print(f'PASS {width}px blokada interakcji i ponowne zamontowanie: bez publikacji wyborów z poprzedniego planu.',flush=True)
    finally:c.close()

def select_area(browser,base,width):
    c=browser.new_context(viewport={'width':width,'height':900},locale='pl-PL');p=c.new_page();p.on('dialog',lambda d:d.accept())
    try:
        p.goto(base);p.locator('#plan').click();a=public_export(p);empty=[(0,0)]*5
        some=empty.copy();some[1]=(1,0);newer=some.copy();newer[1]=(3,2)
        elsewhere=empty.copy();elsewhere[4]=(1,0)  # Real archives require at least one attempted item somewhere.
        archived=record(5,elsewhere,bank='retired-bank',method='retired-method')
        archived['skills']=[dict(archived['skills'][-1],id='retired-area')]
        archived2=record(6,elsewhere,bank='retired-bank',method='retired-method');archived2['skills']=archived['skills']
        a['history']['attempts']=[record(1,elsewhere),record(2,elsewhere),record(3,some),record(4,newer),archived,archived2]
        public_import(p,a)
        pick(p,0,1);send(p);expect(p.locator('[data-progress-detail=systems]')).to_be_visible()
        select_skill(p,'diagnosis');expect(p.locator('[data-progress-detail=diagnosis] [data-progress-unanswered]')).to_be_visible()
        assert p.locator('[data-progress-result] [data-progress-skill]').evaluate_all('(xs)=>xs.map(n=>n.dataset.progressSkill)')==['diagnosis','precision','planning','handover','systems']
        pick(p,2,3);send(p);expect(p.locator('[data-progress-detail=precision] .pg-value')).to_have_text(['1','3'])
        select_skill(p,'handover');expect(p.locator('[data-progress-unanswered]')).to_be_visible()
        pick(p,2,3);send(p);expect(p.locator('[data-progress-detail=handover] [data-progress-unanswered]')).to_be_visible()
        pick(p,0,3);send(p);expect(p.locator('[data-progress-detail=precision] .pg-value')).to_have_text(['0','3'])
        pick(p,4,5);send(p);expect(p.locator('[data-progress-detail=diagnosis]')).to_contain_text('Wcześniejszy zestaw')
        expect(p.locator('[data-progress-result] figure')).to_have_count(0)
        print(f'PASS {width}px domyślny obszar: dwa puste odczyty w obszarze, pierwszy realny pomiar bez sortowania, ręczny wybór zachowany dla pary i brak znanych historycznych obszarów.',flush=True)
    finally:c.close()

if __name__=='__main__':
    a=ArgumentParser(description=__doc__);a.add_argument('--chromium');a.add_argument('--evidence',type=Path);a.add_argument('--width',type=int,nargs='+',default=[390,1440]);o=a.parse_args()
    if o.evidence:o.evidence.mkdir(parents=True,exist_ok=True)
    with local_server() as base,sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=o.chromium or None)
        try:
            for w in o.width:
                for case in ('success','success-late','error','reset','declined','rendered')+ (('timeout',) if w==o.width[0] else ()):
                    run(b,base,w,case,o.evidence)
                select_area(b,base,w);ready_and_remount(b,base,w)
        finally:b.close()
