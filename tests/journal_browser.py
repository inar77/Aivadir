"""Private portable journals in the actual UI. Only synthetic file downloads and imports."""
from argparse import ArgumentParser
from copy import deepcopy
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from browser_flow import local_server

UUID='00000000-0000-4000-8000-000000000001'
OTHER='retired_meter'
PATH='/api/plan/restore-v3'
def contains(obj,key):
    if isinstance(obj,dict):return key in obj or any(contains(v,key) for v in obj.values())
    if isinstance(obj,list):return any(contains(v,key) for v in obj)
    return obj==key
def exported(p):
    with p.expect_download() as downloaded:p.locator('#export-plan').click()
    return json.loads(Path(downloaded.value.path()).read_text())
def select_file(p,j):
    p.locator('#import-file').set_input_files({'name':'plan.json','mimeType':'application/json','buffer':json.dumps(j,ensure_ascii=False).encode()})
def until_post(p,fn):
    with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==PATH) as rr:fn()
    return rr.value
def perform(p,j):
    old=p.locator('#history-section').element_handle()
    assert until_post(p,lambda:select_file(p,j)).ok
    p.wait_for_function('previous => !previous.isConnected',arg=old);old.dispose()
    expect(p.locator('#notice')).to_contain_text('Wczytano')
def ambiguous_files_are_local(p,active,dialogs):
    """The real file chooser must reject ambiguity before consent or even an API read."""
    original=json.dumps(active,ensure_ascii=False,separators=(',',':'))
    replacements=(
        ('"version":3',r'"version":1,"ver\u0073ion":3'),
        ('"done":false',r'"do\u006ee":true,"done":false'),
    )
    network=[]
    def record(req):
        if req.url.startswith(('http://','https://')):network.append((req.method,urlsplit(req.url).path))
    def choose(text):
        with p.expect_file_chooser() as picker:p.get_by_role('button',name='Wczytaj plik',exact=True).click()
        picker.value.set_files({'name':'moj-plan.json','mimeType':'application/json','buffer':text.encode()})
    p.on('request',record)
    try:
        for old,new in replacements:
            p.wait_for_load_state('networkidle');start=len(network);prior_answers=len(dialogs)
            assert old in original
            choose(original.replace(old,new,1))
            expect(p.locator('#notice')).to_contain_text('Plik zawiera powtórzone pole.')
            expect(p.locator('#history-section')).to_have_attribute('aria-busy','false')
            assert len(dialogs)==prior_answers and network[start:]==[],(len(dialogs),network[start:])
            assert exported(p)==active
            previous=p.locator('#history-section').element_handle()
            assert until_post(p,lambda:choose(original)).ok
            p.wait_for_function('previous => !previous.isConnected',arg=previous);previous.dispose()
            expect(p.locator('#notice')).to_contain_text('Wczytano')
            assert len(dialogs)==prior_answers+1 and exported(p)==active
    finally:p.remove_listener('request',record)

def wait_hold(p,held):
    until=time.monotonic()+6
    while not held and time.monotonic()<until:p.wait_for_timeout(15)
    assert held,'serwer nie otrzymał wstrzymanego żądania'
def count(done):return {'id':'precision','label':'Prywatna etykieta testowa','attempted':1,'correct':done,'total':4}
def snapshot(n,correct=1,**versions):
    return {'attempt_id':UUID[:-1]+str(n),'saved_at':f'2026-01-0{n}T10:00:00.000Z','bank_version':'work-samples.v2','method_version':'evidence.v2','skills':[count(correct)],**versions}
def draft(bank,method,answers=None,pointer=None):
    return {'encoding':'choice-index.v1','bank_version':bank,'method_version':method,'answers':answers if answers is not None else {'behavior':{},'samples':{'limits':2}},'saved_snapshot_id':pointer}


def run(browser,base,width,shots=None):
    ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(6000);errors=[];posts=[];dialogs=[];foreign=[];decline=[False]
    p.on('pageerror',lambda e: errors.append(str(e)))
    def consent(d):
        dialogs.append(d.message)
        (d.dismiss if decline[0] else d.accept)()
    p.on('dialog',consent)
    def receive(r):
        if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(base).netloc:foreign.append(r.url)
        if r.method=='POST':posts.append((urlsplit(r.url).path,r.post_data_json))
    p.on('request',receive)
    try:
        p.goto(base,wait_until='networkidle');expect(p.locator('[data-quick="limits"]')).to_be_visible();p.locator('#plan').click()
        zero=exported(p);assert zero['version']==3 and zero['assessment_draft'] is None and zero['detached_drafts']==[]
        simple={k:deepcopy(zero[k]) for k in ('profile','entries','samples')};simple['entries']={'quality':{'done':False,'due':'2027-01-04'}}
        archived=[snapshot(1),snapshot(2,0)]
        legacy={'version':2,**simple,'history':{'version':1,'active_attempt_id':UUID,'attempts':archived},'assessment':{'behavior':{'precision':None},'samples':{OTHER:2,'limits':0}}}
        before=len(posts);perform(p,legacy);expect(p.locator('#notice')).to_contain_text('Nie wznowiono')
        f=exported(p);assert f['history']['attempts']==archived and f['history']['active_attempt_id'] is None and f['assessment_draft'] is None
        assert f['detached_drafts']==[draft(None,None,legacy['assessment'],UUID)]
        assert f['entries']['quality']['due']=='2027-01-04'
        if shots:
            shots.mkdir(exist_ok=True,parents=True);p.get_by_text('Niewznowione szkice (1)',exact=True).click()
            p.get_by_text('Niewznowione szkice (1)',exact=True).scroll_into_view_if_needed()
            p.screenshot(path=str(shots/f"{width}-plik-przywrocony.png"),animations='disabled')

        for _,payload in posts[before:]:assert not any(contains(payload,x) for x in ('limits',OTHER,'detached_drafts','history','saved_snapshot_id',UUID,'Prywatna etykieta testowa'))
        p.locator('#career-tab').click();expect(p.locator('#career-detail')).to_be_visible()
        assert next(payload for path,payload in reversed(posts) if path=='/api/career-exploration')['answers']=={'behavior':{},'samples':{}}
        p.locator('#plan').click();perform(p,f);assert exported(p)==f # an already detached record cannot reactivate
        for v in (1,2):
            empty={**simple,'version':v,'assessment':{'behavior':{},'samples':{}}}
            if v==2:empty['history']=deepcopy(zero['history'])
            perform(p,empty);assert exported(p)['detached_drafts']==[] and 'Nie wznowiono' not in p.locator('#notice').inner_text()
        # A legacy item with a real current-looking key stays inactive even with current-looking history metadata.
        v1={**simple,'version':1,'assessment':{'samples':{'limits':2}}};perform(p,v1);assert exported(p)['detached_drafts'][0]['answers']['samples']=={'limits':2}
        current=deepcopy(zero);current.update(entries=simple['entries'],assessment_draft=draft('work-samples.v2','evidence.v2',pointer=UUID));current['history']={'version':1,'attempts':archived,'active_attempt_id':UUID}
        perform(p,current)
        active=exported(p);assert active['assessment_draft']==current['assessment_draft'] and active['history']==current['history']
        ambiguous_files_are_local(p,active,dialogs)
        p.locator('#career-tab').click();expect(p.locator('#career-detail')).to_be_visible()
        assert next(payload for path,payload in reversed(posts) if path=='/api/career-exploration')['answers']['samples']=={'limits':2}
        # Simulated deployment conflict from the scoring endpoint: no retagging or loss.
        p.locator('#assessment-tab').click();p.route('**/api/assessment',lambda r:r.fulfill(status=409,content_type='application/json',body=json.dumps({'code':'assessment_revision_mismatch','detail':'rewizja'})) if r.request.method=='POST' else r.continue_(),times=1)
        p.get_by_role('button',name='Mój wynik',exact=True).click()
        expect(p.locator('#notice')).to_contain_text('Zestaw prób się zmienił')
        p.locator('#plan').click();assert exported(p)==active
        # Existing active snapshot & current answers are untouched on a rejected or cancelled import.
        p.locator('#plan').click();decline[0]=True;before=len(posts);nd=len(dialogs)
        with p.expect_event('dialog'):select_file(p,legacy)
        assert len(dialogs)==nd+1 and not [data for path,data in posts[before:] if path==PATH];assert exported(p)==active;decline[0]=False
        changes=deepcopy(current);changes['assessment_draft']['bank_version']='future-bank';perform(p,changes)
        inactive=exported(p);assert inactive['assessment_draft'] is None and inactive['detached_drafts'][0]['bank_version']=='future-bank'
        full=deepcopy(changes);full['detached_drafts']=[draft(None,None,{'behavior':{},'samples':{f'archived_{n}':None}}) for n in range(4)]
        before=len(posts);select_file(p,full);expect(p.locator('#notice')).to_contain_text('cztery');assert not [e for e in posts[before:] if e[0]==PATH] and exported(p)==inactive
        # A confirmed slow import locks only the previous history; rejection makes comparison usable again.
        p.locator('[data-progress-open]').click();p.locator('[data-progress-before]').select_option(index=1);p.locator('[data-progress-after]').select_option(index=1)
        submit=p.locator('[data-progress-submit]');expect(submit).to_be_enabled();submit.scroll_into_view_if_needed();target=submit.bounding_box()
        held=[];pattern='**'+PATH;p.route(pattern,lambda route:held.append(route))
        select_file(p,current);expect(p.locator('#history-section')).to_have_attribute('aria-busy','true')
        wait_hold(p,held)
        assert p.locator('#history-section').evaluate('n=>n.inert')
        # A regular pointer press on the stale, previously enabled submit cannot trigger a comparison.
        p.mouse.click(target['x']+8,target['y']+8);p.wait_for_timeout(60)
        assert not [entry for entry in posts if entry[0]=='/api/learning-progress']
        assert not p.locator('#myplan').evaluate('n=>n.inert') and p.locator('#export-plan').is_enabled()
        p.locator('#map').click();p.locator('#plan').click();expect(p.locator('#history-section')).to_have_attribute('aria-busy','true')
        held.pop().fulfill(status=503,content_type='application/json',body='{}')
        expect(p.locator('#notice')).to_contain_text('Bieżące dane są bez zmian');expect(p.locator('#history-section')).to_have_attribute('aria-busy','false')
        p.get_by_role('button',name='Porównaj zapisy').click();expect(p.locator('[data-progress-before]')).to_be_visible();assert exported(p)==inactive
        # Replacing a different file during a request must retain work updated after the confirmation.
        select_file(p,current);expect(p.locator('#history-section')).to_have_attribute('aria-busy','true')
        wait_hold(p,held)
        p.locator('[data-toggle="quality"]').click();held.pop().continue_();expect(p.locator('#notice')).to_contain_text('Dane w karcie zmieniły')
        after_edit=exported(p);assert after_edit['entries']['quality']['done'] and after_edit['assessment_draft'] is None and after_edit['history']==inactive['history']
        if width==390:
            select_file(p,current);expect(p.locator('#history-section')).to_have_attribute('aria-busy','true');wait_hold(p,held)
            expect(p.locator('#notice')).to_contain_text('nie odpowiedział na czas',timeout=20000)
            expect(p.locator('#history-section')).to_have_attribute('aria-busy','false');assert exported(p)==after_edit
            try:held.pop().continue_()
            except Exception:pass
            # A second chosen file cancels the first; late packets from file A must not overwrite B.
            select_file(p,current);expect(p.locator('#history-section')).to_have_attribute('aria-busy','true');wait_hold(p,held)
            prior=held.pop();select_file(p,legacy);wait_hold(p,held);held.pop().continue_()
            expect(p.locator('#notice')).to_contain_text('Nie wznowiono')
            try:prior.continue_()
            except Exception:pass
            assert exported(p)['detached_drafts']==f['detached_drafts']
        # Actual reset aborts snapshot application; releasing a late HTTP response must not restore anything.
        select_file(p,current);expect(p.locator('#history-section')).to_have_attribute('aria-busy','true')
        wait_hold(p,held)
        p.locator('#clear').click()
        try:held.pop().continue_()
        except Exception:pass  # Chromium may abort the intercepted request itself.
        p.unroute(pattern);p.locator('#plan').click();expect(p.locator('#history-section')).to_have_attribute('aria-busy','false')
        assert exported(p)==zero and not [data for path,data in posts if path=='/api/learning-progress']
        assert not errors and not foreign and not ctx.cookies() and not p.evaluate('localStorage.length+sessionStorage.length')
        print(f'{width}px PASS: private v1/v2/current/retired, atomic cancel/error/edits/reset, no stale comparisons',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    a=ArgumentParser();a.add_argument('--chromium',default=None);a.add_argument('--screenshots',type=Path);a.add_argument('--width',nargs='*',type=int,default=[390,768,1440]);args=a.parse_args()
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for width in args.width:run(browser,base,width,args.screenshots)
        finally:browser.close()
