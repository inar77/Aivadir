"""Public UI E2E of real synthetic experiment sources and Python verification.

All reference answers used here come from authored deterministic test material.
They are only in this test process, never shipped to front-end fixtures.
"""
import argparse,json,re,time,sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from browser_flow import local_server
from journal_browser import exported
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiment_content import EXPERIMENTS

BASE='/api/experiments';V='experiments.v1';FIT=BASE+'/fit'
PUBLIC={'version','item','sources','steps','fields','criteria','note'}
CHECK={'version','id','checks','note'}
FIT_KEYS={'minutes','methods','focus'}
canonical=lambda obj:json.dumps(obj,sort_keys=True,ensure_ascii=False)

def wait(p,fn,timeout=6000):
    end=time.monotonic()+timeout/1000
    while not fn() and time.monotonic()<end:p.wait_for_timeout(15)
    assert fn()

def reach(p,item):
    l=p.locator;selector=f'[data-experiment-item="{item.id}"]:visible'
    if not l(selector).count():
        l(f'[data-experiment-browse="{item.focus[0]}"]:visible').click()
    l(selector).click()
    expect(l(f'[data-experiment-id="{item.id}"]')).to_be_visible(timeout=9000)
    return l(f'[data-experiment-id="{item.id}"]')

def fill_value(p,f,value):
    l=p.locator;ctl=l(f'[data-experiment-value="{f.id}"]')
    if f.kind in ('boolean','token'):
        val='null' if value is None else 'v0' if f.kind=='boolean' and value else 'v1' if f.kind=='boolean' else 'v'+str(f.choices.index(value))
        ctl.select_option(val)
    elif value is None:
        l(f'[data-experiment-null="{f.id}"]').check()
    else:
        ctl.fill(str(value))

def alternative(f):
    v=f.expected
    if f.kind=='integer':return f.minimum if f.minimum!=v else f.maximum
    if f.kind=='token':return next(x for x in f.choices if x!=v)
    if f.kind=='boolean':return not v
    return ('a' if v[0]!='a' else 'b')+v[1:]

class Trace:
    def __init__(self,p,base):
        self.posts=[];self.gets=[];self.private=[];self.foreign=[];self.errors=[];self.base=base
        p.on('request',self.record);p.on('pageerror',lambda e:self.errors.append(str(e)))
    def record(self,r):
        u=urlsplit(r.url)
        if u.scheme in ('http','https') and u.netloc!=urlsplit(self.base).netloc:self.foreign.append(u.netloc)
        if r.method=='POST':self.posts.append((u.path,r.post_data_json))
        if r.method=='GET' and u.path.startswith(BASE):
            self.gets.append(u.path)
            if u.query or r.post_data or 'cookie' in r.all_headers():self.private.append(('GET',u.path))
        if r.method=='POST' and u.path.startswith(BASE) and (u.query or 'cookie' in r.all_headers()):self.private.append(('POST',u.path))
    def matching(self,path):return [body for route,body in self.posts if route==path]
    def checks(self):return [(path,body) for path,body in self.posts if path.startswith(BASE) and path.endswith('/check')]

def call(p,path,action):
    with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==path) as got:action()
    res=got.value;assert res.ok,(path,res.status);return res.request.post_data_json,res.json()

def verify(s,item,expected,body,reply):
    assert set(reply)==CHECK and reply['id']==item.id and reply['version']==V
    assert canonical(body)==canonical({'version':V,'values':expected})
    assert len(reply['checks'])==len(item.fields)
    for result in reply['checks']:
        assert set(result)=={'id','state','detail','expected'}
        supplied=result['id'] in expected
        if not supplied:assert result['state']=='missing' and result['expected'] is None
        row=s.locator(f'[data-experiment-check-field="{result["id"]}"]')
        expect(row).to_have_attribute('data-experiment-check-state',result['state'])
        if not supplied:expect(row).to_contain_text('nieujawnione')
    assert s.locator('.xp-check-state').count()==len(item.fields)

def one_project(p,ctx,base,tr,item,width,out):
    card=reach(p,item)
    public=ctx.request.get(base+BASE+'/'+item.id).json()
    assert set(public)==PUBLIC
    # Public JSON, DOM and browser wire never contain answer-key fields.
    assert 'expected' not in canonical(public) and 'expected' not in card.text_content().split('Wpisz wyniki do weryfikacji')[0]
    assert card.locator('[data-experiment-value]').count()==len(item.fields)
    assert card.locator('.xp-project-art svg').count()==1
    figures=card.locator('.xp-source');assert figures.count()==len(public['sources'])
    for i,source in enumerate(public['sources']):
        parsed=[json.loads(c) for c in figures.nth(i).locator('tbody td').all_text_contents()]
        assert parsed==[x for row in source['rows'] for x in row],item.id
    portable=json.loads(card.locator('.xp-source-tools pre').text_content())
    assert portable=={'version':V,'project_id':item.id,'sources':public['sources']}
    if item.id=='checksum-manifest':
        card.locator('.xp-source-tools summary').click()
        with p.expect_download() as e:card.locator('[data-experiment-source-download]').click()
        assert json.loads(Path(e.value.path()).read_text())==portable
        assert any(isinstance(v,str) and '\n' in v for src in portable['sources'] for row in src['rows'] for v in row)
        card.locator('.xp-source-tools summary').click()
    if out and item.id in ['dependency-dag','workflow-trace','clean-table']:
        p.screenshot(path=str(out/f'{width}-{item.id}-sources.png'),animations='disabled')
    before=len(tr.checks());card.locator('[data-experiment-jump=check]').click()
    expect(card.locator('[data-experiment-check]')).to_have_attribute('open','');assert len(tr.checks())==before
    assert not card.locator('[data-experiment-check-field]').count()
    # Deliberate all-missing check must reveal no key.
    path=BASE+'/'+item.id+'/check'
    body,reply=call(p,path,card.locator('[data-experiment-submit]').click);verify(card,item,{},body,reply)
    assert all(x['state']=='missing' for x in reply['checks'])
    # Missing, explicit null, false and zero remain distinct throughout UI and HTTP.
    expected={f.id:f.expected for f in item.fields}
    for f in item.fields:fill_value(p,f,f.expected)
    assert len(tr.checks())==before+1 and not card.locator('[data-experiment-check-field]').count()
    body,reply=call(p,path,card.locator('[data-experiment-submit]').click);verify(card,item,expected,body,reply)
    assert all(x['state']=='match' for x in reply['checks']),item.id
    if out and item.id in ['checksum-manifest','minimal-projection']:
        p.screenshot(path=str(out/f'{width}-{item.id}-result.png'),animations='disabled')
    card.get_by_role('button',name='Wyczyść pola',exact=True).click()
    f=item.fields[0];bad=alternative(f);fill_value(p,f,bad)
    assert len(tr.checks())==before+2
    body,reply=call(p,path,card.locator('[data-experiment-submit]').click);verify(card,item,{f.id:bad},body,reply)
    assert sum(x['state']=='review' for x in reply['checks'])==1 and all(x['state'] in ('review','missing') for x in reply['checks'])
    card.get_by_role('button',name='Wyczyść pola',exact=True).click()
    assert len(tr.checks())==before+3
    if out and item.id=='dependency-dag':
        card.locator('[data-experiment-jump=check]').click();p.screenshot(path=str(out/f'{width}-dependency-dag-fields.png'),animations='disabled')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),item.id

def filters(p,tr,width,out):
    l=p.locator;l('[data-experiment-fit] summary').click();n=len(tr.matching(FIT))
    def submit(values):
        body,data=call(p,FIT,l('[data-experiment-fit-submit]').click)
        assert set(body)==FIT_KEYS and canonical(body)==canonical(values)
        expect(l('.xp-fit-status')).to_contain_text('bez stwierdzonego')
        return data
    data=submit({'minutes':None,'methods':None,'focus':[]})
    assert all(r['fits_conditions'] and set(r['unknown'])=={'time','method'} for r in data['rows'])
    assert l('[data-experiment-fit-state=unknown]:visible').count()>0
    l('[data-experiment-minutes]').fill('0');l('[data-experiment-methods-specified]').check()
    assert len(tr.matching(FIT))==n+1
    data=submit({'minutes':0,'methods':[],'focus':[]})
    assert all(not r['fits_conditions'] and r['blockers']==['time','method'] and not r['unknown'] for r in data['rows'])
    l('[data-experiment-minutes]').fill('30');l('[data-experiment-method=python]').check();l('[data-experiment-focus=precision]').check()
    data=submit({'minutes':30,'methods':['python'],'focus':['precision']})
    assert any(r['fits_conditions'] for r in data['rows']) and any(not r['fits_conditions'] for r in data['rows'])
    if out:p.screenshot(path=str(out/f'{width}-fit.png'),animations='disabled')
    # A client-invalid range cannot issue new requests.
    l('[data-experiment-minutes]').fill('481');expect(l('[data-experiment-fit-submit]')).to_be_disabled()
    assert len(tr.matching(FIT))==n+3
    l('[data-experiment-minutes]').fill('');l('[data-experiment-methods-specified]').uncheck();l('[data-experiment-focus=precision]').uncheck()
    l('[data-experiment-fit] summary').click()

def run(browser,base,width,out):
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);tr=Trace(p,base);l=p.locator;p.on('dialog',lambda d:d.accept())
    try:
        # Seed existing personal data through the ordinary real user journey, not a JS state hook.
        p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru',exact=True).click()
        p.get_by_role('radio',name='C',exact=True).check();p.get_by_role('button',name='Podsumuj teraz').click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click();l('[data-assign]:visible').first.click()
        expect(l('.plan-card')).to_be_visible();prior=exported(p)
        l('#lab').click();expect(l('#practice-variant')).to_be_visible()
        l('[data-cbk-enter]').click();expect(l('.cbk-hero')).to_be_visible()
        assert l('[data-experiments-open]').count()==1
        l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible()
        assert not tr.checks() and not tr.matching(FIT)
        if out:p.screenshot(path=str(out/f'{width}-projects-overview.png'),animations='disabled')
        filters(p,tr,width,out)
        for item in EXPERIMENTS:one_project(p,ctx,base,tr,item,width,out)
        # Native lab mode switching keeps the established two experiences and no hidden private form.
        l('[data-cbk-classic]').click();expect(l('#practice-variant')).to_be_visible()
        assert not l('[data-experiment-value]').count()
        l('[data-cbk-enter]').click();expect(l('.cbk-hero')).to_be_visible()
        l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible()
        assert len(tr.checks())==3*len(EXPERIMENTS) and len(tr.matching(FIT))==3
        l('#plan').click();assert exported(p)==prior
        assert not ctx.cookies() and p.evaluate('localStorage.length+sessionStorage.length')==0
        assert not tr.errors and not tr.foreign and not tr.private,(tr.errors,tr.foreign,tr.private)
        print(width,'15 projects,',sum(len(i.fields) for i in EXPERIMENTS),'real fields: missing + complete + isolated review; 3 explicit filters, no personal mutation, no overflow/errors/foreign',flush=True)
    finally:ctx.close()

def race(browser,base,width):
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(9000);tr=Trace(p,base);l=p.locator;p.on('dialog',lambda d:d.accept())
    def hold(path,action):
        held=[]
        def intercept(route):held.append((route,route.fetch()))
        p.route('**'+path,intercept,times=1);action();wait(p,lambda:len(held)==1)
        return held[0]
    def release(pair):
        route,response=pair
        try:route.fulfill(response=response)
        except Exception as e:
            if not any(x in str(e).lower() for x in ('already','closed','canceled','cancelled','invalid','no resource')):raise
        p.wait_for_timeout(120)
    try:
        p.goto(base,wait_until='networkidle');l('#lab').click();l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible()
        # A truly delayed detail response must not overwrite the next explicit chosen project.
        a,b,c=EXPERIMENTS[:3];next_=lambda item:l(f'[data-experiment-item="{item.id}"]:visible').click()
        overdue=hold(BASE+'/'+b.id,lambda:next_(b));next_(c);expect(l(f'[data-experiment-id="{c.id}"]')).to_be_visible();release(overdue)
        expect(l(f'[data-experiment-id="{c.id}"]')).to_be_visible();assert not l(f'[data-experiment-id="{b.id}"]').count()
        card=reach(p,a);card.locator('[data-experiment-jump=check]').click();f=a.fields[0];fill_value(p,f,f.expected)
        # A real check was explicitly sent, then leave that project while response waits.
        late=hold(BASE+'/'+a.id+'/check',card.locator('[data-experiment-submit]').click);reach(p,b);release(late)
        assert not l('[data-experiment-check-field]').count();card=reach(p,a)
        expect(card.locator('[data-experiment-check]')).to_have_attribute('open','')
        expect(card.locator(f'[data-experiment-value="{f.id}"]')).to_have_value('v'+str(f.choices.index(f.expected)))
        # Retained only as a local draft, with no stale result/key from the first check.
        assert not card.locator('[data-experiment-check-field]').count()
        q=card.locator('[data-experiment-submit]');body,result=call(p,BASE+'/'+a.id+'/check',q.click)
        assert canonical(body['values'])==canonical({f.id:f.expected})
        # Late proposed fit after edited conditions cannot claim new conditions match.
        l('[data-experiment-fit] summary').click();prior=len(tr.matching(FIT))
        latefit=hold(FIT,l('[data-experiment-fit-submit]').click)
        l('[data-experiment-minutes]').fill('0');release(latefit)
        expect(l('.xp-fit-status')).to_contain_text('Sprawdź ponownie')
        assert not l('[data-experiment-fit-state]:visible').count() and len(tr.matching(FIT))==prior+1
        body,report=call(p,FIT,l('[data-experiment-fit-submit]').click)
        assert body['minutes']==0 and all(not r['fits_conditions'] for r in report['rows'])
        # Real Back/Forward leaves the mode. Hidden inputs are cleared immediately
        # and a new Projects session never restores a choice or auto-posts.
        counts=len(tr.checks()),len(tr.matching(FIT))
        l('#plan').click();assert not l('[data-experiment-value]').count()
        p.go_back();expect(l('#practice-variant')).to_be_visible()
        p.go_forward();expect(l('#myplan')).to_be_visible()
        l('#lab').click();l('[data-experiments-open]').click();card=l('[data-experiment-id=clean-table]');expect(card).to_be_visible()
        card.locator('[data-experiment-jump=check]').click();expect(card.locator(f'[data-experiment-value="{f.id}"]')).to_have_value('')
        assert counts==(len(tr.checks()),len(tr.matching(FIT)))
        assert not tr.errors and not tr.foreign and not tr.private
        print(width,'three real delayed replies discarded, local project draft retained only within mode, native navigation clears it, no unexpected request',flush=True)
    finally:ctx.close()

def deadline(browser,base,width):
    # Two real server answers are withheld concurrently, one per tab. Their
    # client-side deadlines must elapse without any retry or clearing.
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL')
    p,q=ctx.new_page(),ctx.new_page();tr=Trace(p,base);trq=Trace(q,base)
    held=[]
    def intercept(route):held.append((route,route.fetch()))
    try:
        for page in [p,q]:
            page.goto(base,wait_until='networkidle');page.locator('#lab').click()
            page.locator('[data-experiments-open]').click();expect(page.locator('[data-experiment-id=clean-table]')).to_be_visible()
        p.locator('[data-experiment-fit] summary').click();p.locator('[data-experiment-minutes]').fill('30')
        p.route('**'+FIT,intercept,times=1);start=time.monotonic();p.locator('[data-experiment-fit-submit]').click()
        item=EXPERIMENTS[0];f=item.fields[0];card=q.locator('[data-experiment-id=clean-table]')
        card.locator('[data-experiment-jump=check]').click();fill_value(q,f,f.expected)
        path=BASE+'/'+item.id+'/check';q.route('**'+path,intercept,times=1);card.locator('[data-experiment-submit]').click()
        wait(q,lambda:len(held)==2)
        expect(p.locator('.xp-fit-status')).to_contain_text('nie odpowiedział na czas',timeout=20000)
        expect(q.locator('.xp-check-status')).to_contain_text('nie odpowiedział na czas',timeout=20000)
        elapsed=time.monotonic()-start;assert elapsed>=14 and elapsed<35
        expect(p.locator('[data-experiment-fit-submit]')).to_be_enabled()
        expect(q.locator('[data-experiment-submit]')).to_be_enabled()
        expect(p.locator('[data-experiment-minutes]')).to_have_value('30')
        expect(card.locator(f'[data-experiment-value="{f.id}"]')).to_have_value('v'+str(f.choices.index(f.expected)))
        for route,response in held:
            try:route.fulfill(response=response)
            except Exception as e:
                if not any(x in str(e).lower() for x in ('already','closed','canceled','cancelled','invalid','no resource')):raise
        p.wait_for_timeout(200)
        assert not p.locator('[data-experiment-fit-state]:visible').count() and not card.locator('[data-experiment-check-field]').count()
        assert len(tr.matching(FIT))==1 and len(trq.checks())==1
        call(p,FIT,p.locator('[data-experiment-fit-submit]').click)
        call(q,path,card.locator('[data-experiment-submit]').click)
        expect(card.locator('[data-experiment-result-count=match]')).to_be_visible();expect(card.locator('[data-experiment-check-field]').first).to_have_count(1)
        assert len(tr.matching(FIT))==2 and len(trq.checks())==2
        assert not tr.errors and not trq.errors
        print(width,'real 15-second dual deadline:',round(elapsed,1),'sec; held replies ignored, manual retry only, inputs retained',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--chromium');args.add_argument('--width',type=int,nargs='+',default=[390,768,1440]);args.add_argument('--evidence',type=Path);args.add_argument('--only-race',action='store_true');args.add_argument('--deadline-only',action='store_true');opts=args.parse_args()
    if opts.evidence:opts.evidence.mkdir(exist_ok=True,parents=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=opts.chromium,args=['--no-sandbox'])
        try:
            if opts.deadline_only:deadline(browser,base,opts.width[0])
            else:
                for width in opts.width:
                    if not opts.only_race:run(browser,base,width,opts.evidence)
                    race(browser,base,width)
                if not opts.only_race:deadline(browser,base,opts.width[0])
        finally:browser.close()
