"""Data boundaries observed over HTTP from real Chromium UI; synthetic fixtures, no page state injection."""
import argparse, json, re, time
from collections import Counter
from copy import deepcopy
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from playwright.sync_api import sync_playwright, expect
from browser_flow import local_server
from journal_browser import exported, perform, draft
from progress_browser import record, pick, send, EARLIER, LATER

MARK = dict(note='BrudnopisBursztyn601', title='MietaTytul701', desc='OsetOpis702', success='LipaKryterium703',
            replacement='TytulImportuKwarc704', search='SzukanaJodla705', filename='prywatny-plik-koral-4321.json',
            archive='ArchiwalnaTestowaSowa', bank='retired_amber11', method='retired_beryl12',
            raw='prywatne_archiwum_rozliczen', stamp='1998-05-04T10:00:00.000Z')
PROSE={'title','desc','success','replacement'}
META={'id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'}
PIN={'answers','profile','method_version','bank_version'}
PROFILE={'skills','topics','goal','style','sector','minutes','onsite'}
AP, CP, CR, PG, SW, J3 = '/api/assessment','/api/custom/match','/api/custom/restore','/api/learning-progress','/api/study-week','/api/plan/restore-v3'

def keys(o,s): assert isinstance(o,dict) and set(o)==s,(sorted(o) if isinstance(o,dict) else type(o),sorted(s))
def until(p,predicate):
    end=time.monotonic()+5
    while not predicate() and time.monotonic()<end:p.wait_for_timeout(20)
    assert predicate()
def download(b,p):
    with p.expect_download() as e:b.click()
    return json.loads(Path(e.value.path()).read_text())
def select(b,data): b.set_input_files(dict(name=MARK['filename'],mimeType='application/json',buffer=json.dumps(data,ensure_ascii=False).encode()))
def http(p,s,action):
    with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==s) as e:action()
    assert e.value.ok,(s,e.value.status)
    return e.value.request.post_data_json
def shape(o):
    if isinstance(o,dict):return sorted(o)
    if isinstance(o,list):return ('list',len(o))
    return str(type(o).__name__)
class Trace:
    def __init__(self,p,ctx,base):
        self.p=p;self.ctx=ctx;self.host=urlsplit(base).netloc;self.stage='';self.events=[];self.cookies=[];self.foreign=[];self.errors=[];self.ws=[]
        self.dialogs=[];self.answer=True;self.clock=0;self.replies=[];self.stores=[];self.ids=[];self.marks=dict(MARK);self.req_cookie=False;self.response_cookie=False;self.badheaders=[]
        p.on('dialog',self.on_dialog);p.on('request',self.on_request);p.on('response',self.on_response)
        p.on('pageerror',lambda e:self.errors.append(str(e)));p.on('websocket',lambda ws:self.ws.append(ws.url))
    def tick(self):self.clock+=1;return self.clock
    def on_dialog(self,d):
        self.dialogs.append((self.tick(),d.message,self.answer))
        (d.accept if self.answer else d.dismiss)()
    def on_request(self,r):
        u=urlsplit(r.url)
        if u.scheme not in ('http','https'):return
        if u.netloc!=self.host:self.foreign.append(u.netloc)
        body=r.post_data_json if r.method=='POST' else None
        request_headers=r.all_headers()
        if 'cookie' in request_headers:self.req_cookie=True
        self.events.append(dict(order=self.tick(),stage=self.stage,method=r.method,path=u.path,
                  query=sorted(parse_qs(u.query)),url=unquote(r.url),headers=request_headers,body=body))
    def on_response(self,r):
        u=urlsplit(r.url)
        if u.netloc!=self.host or not u.path.startswith('/api/'):return
        h=r.all_headers()
        if 'set-cookie' in h:self.response_cookie=True
        if 'no-store' not in h.get('cache-control','') or h.get('referrer-policy')!='no-referrer':self.badheaders.append((u.path,r.status))
        self.replies.append((u.path,r.status))
    def posted(self,path):return [e for e in self.events if e['path']==path and e['method']=='POST']
    def store(self):
        opts=self.p.evaluate("""async()=>({local:localStorage.length,session:sessionStorage.length,db:(await indexedDB.databases()).length,
            cache:(await caches.keys()).length,sw:(await navigator.serviceWorker.getRegistrations()).length})""")
        assert not self.ctx.cookies() and not any(opts.values()),(self.stage,opts)
        self.stores.append(self.stage)
    def finish(self,dest,width):
        bad=[];records=[]; wire=Counter(); api_reads=Counter()
        for e in self.events:
            s=e['path'];b=e['body']; stage=e['stage']; hdr=json.dumps(e['headers'],ensure_ascii=False)
            hits=[tag for tag,value in self.marks.items() if value in json.dumps(b,ensure_ascii=False)]
            meta_hits=[tag for tag,value in self.marks.items() if value in hdr or value in e['url']]
            if meta_hits or (hits and not (s==CR and set(hits)<=PROSE)):bad.append((s,hits,meta_hits))
            if b is None:
                if s.startswith('/api/'):api_reads[s]+=1
                continue
            if s==CP:
                keys(b,PIN|{'board'});keys(b['board'],{'version','tasks'});assert b['board']['version']=='custom.requirements.v1'
                for t in b['board']['tasks']:keys(t,META)
            elif s==CR:
                keys(b,{'version','tasks'});assert b['version']==1
                for t in b['tasks']:keys(t,META|{'title','description','success'})
            elif s==PG:
                keys(b,{'previous','current'})
                for ss in b.values():
                    keys(ss,{'skills','method_version','bank_version'})
                    for row in ss['skills']:keys(row,{'id','attempted','total','correct'})
            elif s==SW:
                keys(b,{'entries','days'})
                for entry in b['entries']:keys(entry,{'id','done','due','duty'})
                for day in b['days']:keys(day,{'date','minutes','onsite'})
            elif s==J3:
                keys(b,{'profile','samples','entries','assessment_draft','version'})
                if b['assessment_draft'] is not None:keys(b['assessment_draft'],{'encoding','bank_version','method_version','answers'})
            elif s=='/api/plan/summary':keys(b,{'entries'})
            elif s=='/api/suggest':keys(b,PROFILE)
            elif s in (AP,'/api/development','/api/career-exploration'):keys(b,PIN)
            elif s.startswith('/api/tasks/') and s.endswith('/check'):keys(b,{'choice'})
            elif s.startswith('/api/practice/') and s.endswith('/check'):keys(b,{'variant','choice','version'})
            elif s.startswith('/api/casebook/') and s.endswith('/check'):keys(b,{'version','variant','row_id','value','decision_id'})
            else:raise AssertionError(('Unclassified POST',s,shape(b)))
            if 'profile' in b:keys(b['profile'],PROFILE)
            wire[s]+=1;records.append(dict(stage=stage,path=s,body_fields=shape(b),custom_prose_labels=hits,query_keys=e['query']))
        assert not (bad or self.foreign or self.errors or self.ws or self.req_cookie or self.response_cookie or self.badheaders),(bad,self.foreign,self.errors,self.ws,self.req_cookie,self.response_cookie,self.badheaders)
        assert set(wire)>={CP,CR,J3,PG,SW,AP,'/api/plan/summary','/api/suggest','/api/development','/api/career-exploration'}
        assert any(k.startswith('/api/tasks/') for k in wire) and any(k.startswith('/api/practice/') for k in wire) and any(k.startswith('/api/casebook/') for k in wire)
        result=dict(width=width,total_http=len(self.events),GET_API=dict(api_reads),POST_API=dict(wire),posts=records,store_checkpoints=self.stores,
                    external_requests=0,websockets=0,cookies=0,other_storage=0,private_full_board_sends=len(self.posted(CR)),consented_custom_restores=sum('własne zadania z pliku' in t and y for _,t,y in self.dialogs),
                    end_to_end='first-party local Chromium, intentionally injected 503 and delayed first-party reply for rollback')
        if dest:dest.mkdir(parents=True,exist_ok=True);(dest/f'traffic-{width}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        return result

def personal(p,tr):
    l=p.locator;btn=lambda s:p.get_by_role('button',name=s,exact=True)
    tr.stage='Start: bez pomiarów';p.goto(tr.base,wait_until='networkidle');tr.store()
    for tab,path in [('#development-tab','/api/development'),('#career-tab','/api/career-exploration')]:
        body=http(p,path,l(tab).click)
        assert not any(v is not None for v in body['answers']['samples'].values()) and not any(v is not None for v in body['profile']['skills'].values()),path
    tr.stage='Świadomy pomiar, wynik i zadanie';btn('Pracownia').click();btn('Otwórz próbę: kontrola wymiaru').click()
    p.get_by_role('radio',name='C',exact=True).check();body=http(p,AP,btn('Podsumuj teraz').click)
    assert any(v is not None for v in body['answers']['samples'].values())
    btn('Zapisz tę próbę w historii').click();expect(btn('Zapisano w historii')).to_be_disabled()
    add=l('[data-assign]:visible').first;tid=add.get_attribute('data-assign');add.click()
    expect(l(f'.plan-card[data-plan-task="{tid}"]')).to_be_visible()
    saved=exported(p);current=saved['assessment_draft'];s=saved['history']['attempts'][0];assert current and s['attempt_id']
    tr.marks['autogenerated-private-attempt']=s['attempt_id'];assert set(saved['entries'])=={tid}
    tr.store()
    tr.stage='Import v3: świadomy, aktualny szkic i lokalne archiwum'
    old=[record(1,EARLIER,MARK['bank'],MARK['method']),record(2,LATER,MARK['bank'],MARK['method'])]
    old[0]['saved_at']=MARK['stamp'];old[1]['saved_at']='1998-05-05T10:00:00.000Z'
    for k,item in enumerate(old):
        tr.marks['archive-id-'+str(k)]=item['attempt_id'];item['skills'][0]['label']=MARK['archive']
    # Trust *no* user-supplied archived version label: same unknown version maps to one safe alias.
    det=draft(MARK['bank'],MARK['method'],{'behavior':{},'samples':{MARK['raw']:1}},None)
    merged=deepcopy(saved);merged['history']['attempts']=old+[s];merged['detached_drafts']=[det]
    perform(p,merged);round_trip=exported(p);assert round_trip['history']['attempts']==old+[s] and round_trip['detached_drafts']==[det]
    assert tr.posted(J3)[-1]['body']['assessment_draft']['answers']==current['answers']
    tr.stage='Import v3: wygasły szkic, bez przesyłania starych surowych odpowiedzi'
    retired=deepcopy(merged);retired['assessment_draft']=det;retired['detached_drafts']=[];retired['history']['active_attempt_id']=None
    perform(p,retired);assert tr.posted(J3)[-1]['body']['assessment_draft'] is None
    archived_after=exported(p);assert any(x['answers']['samples'].get(MARK['raw'])==1 for x in archived_after['detached_drafts'])
    # Restore a real current sample; profile and raw current answers legitimately leave for that explicit purpose.
    perform(p,merged);tr.store();tr.stage='Dwie wybrane migawki: jawne porównanie'
    assert not tr.posted(PG);pick(p,0,1);assert not tr.posted(PG)
    send(p);assert len(tr.posted(PG))==1
    w=tr.posted(PG)[0]['body'];assert w['previous']['bank_version']=='unrecognized-a' and w['current']['bank_version']=='unrecognized-a',w
    tr.stage='Plan tygodnia: dwa jawne budżety A/B';l('[data-week-jump=week]').click();l('[data-week-open]').click()
    task=l(f'[data-week-task="{tid}"]');info=task.locator('..').inner_text();minutes=int(re.search(r'(\d+) min',info).group(1))
    task.check();l('[data-week-continue]').click();l('[data-week-include]').check()
    l('[data-week-minutes]').fill(str(max(0,minutes-5)))
    if 'stanowisko' in info:l('[data-week-onsite]').check()
    assert not tr.posted(SW);http(p,SW,l('[data-week-submit]').click);expect(l('[data-week-result]')).to_be_visible()
    l('[data-week-alternative]').click();l('[data-week-minutes]').fill(str(minutes));assert len(tr.posted(SW))==1
    http(p,SW,l('[data-week-submit]').click);expect(l('[data-week-comparison]')).to_be_visible()
    assert len(tr.posted(SW))==2 and tr.posted(SW)[0]['body']['entries']==tr.posted(SW)[1]['body']['entries']
    tr.store();return merged

def other_tools(p,tr):
    l=p.locator;tr.stage='Deklaracje z mapy i opcjonalna krótka próba'
    l('#map').click();box=l('#minutes');expect(box).to_be_visible()
    other='60' if box.input_value()!='60' else '45';http(p,'/api/suggest',lambda:box.select_option(other));test=l('[data-test]:visible').first
    test.click();l('[data-option]').first.click();l('#submit').click()
    expect(l('#feedback')).not_to_be_empty()
    p.keyboard.press('Escape')
    tr.stage='Laboratorium: wybór wariantu i pojedyncza odpowiedź'
    l('#lab').click();row=l('input[name=practice-choice]').first;row.check()
    l('#practice-check').click();expect(l('#practice-feedback')).not_to_be_empty()
    tr.stage='Teczka: lokalny brudnopis i trzy jawne odpowiedzi';l('[data-cbk-enter]').click()
    l('.cbk-pad summary').click();l('[data-cbk-note="a"]').fill(MARK['note'])
    l('input[name=cbk-record][value=a]').check();l('[data-cbk-next]').click()
    l('#cbk-number').fill('10');l('[data-cbk-next]').click()
    l('input[name=cbk-decision][value=n1]').check()
    path='/api/casebook/weigh/check';assert not tr.posted(path);http(p,path,l('[data-cbk-next]').click)
    expect(l('.cbk-result-title')).to_be_visible();tr.store()
    tr.stage='Powrót do planu';l('#plan').click()
    assert len(tr.posted(PG))==1 and len(tr.posted(SW))==2

def custom(p,tr):
    l=p.locator;tr.stage='Tablica własnych zadań: utworzenie i filtrowanie'
    l('#custom-tab').click();expect(l('#custom-workspace')).to_be_visible();assert not tr.posted(CP)
    data=lambda:download(l('#custom-export'),p)
    def create(title):
        l('#custom-create').click();l('#custom-title').fill(title)
        l('#custom-description').fill(MARK['desc']);l('#custom-success').fill(MARK['success']);l('#custom-skill').select_option('precision')
        http(p,CP,l('#custom-save').click);expect(l('#custom-dialog')).to_be_hidden()
    create(MARK['title']);previous=data();assert len(previous['tasks'])==1 and previous['tasks'][0]['title']==MARK['title']
    before=len(tr.posted(CP));search=l('#custom-board-search');search.fill(MARK['search']);search.fill('')
    assert len(tr.posted(CP))==before
    l('#plan').click();http(p,CP,l('#custom-tab').click);assert data()==previous and not tr.posted(CR)
    tr.stage='Import tablicy: błąd lokalny i odmowa wysłania'
    incoming=deepcopy(previous);incoming['tasks'][0]['title']=MARK['replacement']
    b=l('#custom-import-file');status=l('#custom-operation-status');dial=len(tr.dialogs);n=len(tr.posted(CR))
    invalid=deepcopy(incoming);invalid['tasks'][0]['minutes']=0;select(b,invalid)
    expect(status).to_contain_text('bez zmian');assert len(tr.posted(CR))==n and len(tr.dialogs)==dial
    tr.answer=False;select(b,incoming);expect(status).to_contain_text('Pliku nie wysłano');tr.answer=True
    assert len(tr.posted(CR))==n and len(tr.dialogs)==dial+1 and data()==previous
    tr.stage='Import tablicy: zgoda, błąd odpowiedzi, poprzedni stan'
    pattern='**'+CR;response_headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'}
    p.route(pattern,lambda r:r.fulfill(status=503,headers=response_headers,json={}),times=1)
    d=len(tr.dialogs)
    with p.expect_response(lambda r:urlsplit(r.url).path==CR and r.status==503):select(b,incoming)
    expect(status).to_contain_text('bez zmian')
    assert len(tr.posted(CR))==n+1 and len(tr.dialogs)==d+1 and tr.dialogs[-1][0]<tr.posted(CR)[-1]['order'] and data()==previous
    tr.stage='Import tablicy: świadome zatwierdzenie pliku na własnym API'
    with p.expect_response(lambda r:urlsplit(r.url).path==CP and r.ok):
        v=http(p,CR,lambda:select(b,incoming));assert v==incoming
    expect(status).to_contain_text('Wczytano');assert data()==incoming and tr.dialogs[-1][0]<tr.posted(CR)[-1]['order']
    tr.stage='Opóźniona odpowiedź nie nadpisuje nowszej edycji'
    held=[]
    def hold(route):
        reply=route.fetch();held.append((route,reply))
    p.route(pattern,hold)
    select(b,previous);until(p,lambda:len(held)==1)
    assert tr.dialogs[-1][0]<tr.posted(CR)[-1]['order']
    # File was already explicitly sent, but a later confirmed edit remains authoritative.
    l('#custom-create').click();l('#custom-title').fill('Niezapisany jeszcze szkic użytkownika')
    route,reply=held.pop()
    try:route.fulfill(response=reply)
    except Exception as exc:
        # Chromium may cancel the aborted route rather than accepting its late response.
        if not any(w in str(exc).lower() for w in ['already','closed','invalid','canceled','cancelled','no resource']):raise
    p.unroute(pattern,hold);p.wait_for_timeout(100)
    expect(l('#custom-title')).to_have_value('Niezapisany jeszcze szkic użytkownika')
    l('#custom-description').fill(MARK['desc']);l('#custom-success').fill(MARK['success']);l('#custom-skill').select_option('precision')
    http(p,CP,l('#custom-save').click);expect(l('#custom-dialog')).to_be_hidden()
    my_edit=data();assert len(my_edit['tasks'])==2 and my_edit['tasks'][0]['title']==MARK['replacement']
    assert len(tr.posted(CR))==n+3
    # Export journals do not accidentally serialize custom text or a Teczka note.
    tr.stage='Pobranie osobnego dziennika';l('#plan').click();journal=json.dumps(exported(p),ensure_ascii=False)
    assert not any(MARK[k] in journal for k in PROSE|{'note','search'})
    tr.store()
    # An empty board must ask as well. This is a new tab run, with zero rehydration.
    tr.stage='Po odświeżeniu: osobna zgoda nawet przy pustej tablicy'
    p.reload(wait_until='networkidle');n_before=len(tr.posted(CP));l('#custom-tab').click();expect(l('#custom-workspace')).to_be_visible();assert len(tr.posted(CP))==n_before
    assert len(data()['tasks'])==0;d=len(tr.dialogs);n=len(tr.posted(CR));tr.answer=False
    select(l('#custom-import-file'),incoming);expect(l('#custom-operation-status')).to_contain_text('Pliku nie wysłano');tr.answer=True
    assert len(tr.dialogs)==d+1 and len(tr.posted(CR))==n and len(data()['tasks'])==0
    tr.store()

def exercise(browser,base,width,dest):
    ctx=browser.new_context(viewport={'width':width,'height':900 if width>800 else 844},accept_downloads=True,locale='pl-PL')
    p=ctx.new_page();p.set_default_timeout(7000);tr=Trace(p,ctx,base);tr.base=base
    try:
        personal(p,tr);other_tools(p,tr);custom(p,tr);result=tr.finish(dest,width)
        print(f'{width}px: {result["total_http"]} requests; {len(result["POST_API"])} POST purposes; {len(result["store_checkpoints"])} empty storage checks; third-party requests 0.',flush=True)
    except Exception:
        print('FAILED:',tr.stage,[(e['method'],e['path'],shape(e['body'])) for e in tr.events[-4:]],flush=True)
        raise
    finally:ctx.close()
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--chromium');args.add_argument('--width',type=int,nargs='+',default=[390,1440]);args.add_argument('--evidence',type=Path);a=args.parse_args()
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
        try:
            for width in a.width:exercise(browser,base,width,a.evidence)
        finally:browser.close()
