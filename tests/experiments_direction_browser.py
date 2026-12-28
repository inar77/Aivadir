"""Public Direction → Projects bridge, explicit choice and private local history."""
import argparse,json,sys,re
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from browser_flow import local_server
from journal_browser import exported
from playwright.sync_api import sync_playwright,expect
from experiments_browser import Trace,BASE,call

FOCUS={'diagnosis','precision','planning','handover','systems'}
DEV='/api/development'

def read_direction(p,action):
    with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path==DEV) as e:action()
    res=e.value;assert res.ok;report=res.json();expect(p.locator('#development-result-title')).to_be_visible();return report

def select_item(p,tr,report,item):
    l=p.locator;button=l(f'[data-development-focus="{item["id"]}"]:visible').first
    before=len(tr.matching(DEV))
    if item['id']==report['focus_id']:
        button.click();expect(l('#development-detail [data-direction-id="'+item['id']+'"]')).to_be_visible()
        assert len(tr.matching(DEV))==before
    else:
        report=read_direction(p,button.click);assert report['focus_id']==item['id']
    link=l('[data-direction-project]:visible');expect(link).to_be_visible()
    assert link.get_attribute('data-direction-project')==item['skill_id']
    return report,link

def state(p,fragment):
    expect(p).to_have_url(re.compile(re.escape(fragment)+"$"))
    value=p.evaluate('history.state')
    assert set(value)=={'aivadirSectionPosition'} and isinstance(value['aivadirSectionPosition'],int)
    return value['aivadirSectionPosition']

def run(browser,base,width,out,mode='after'):
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);trace=Trace(p,base);l=p.locator;p.on('dialog',lambda d:d.accept())
    try:
        # A real personal trial and one planned task: the bridge must not mutate
        # them or send them to the new independent library.
        p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru',exact=True).click()
        p.get_by_role('radio',name='C',exact=True).check();p.get_by_role('button',name='Podsumuj teraz').click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click();l('[data-assign]:visible').first.click()
        expect(l('.plan-card')).to_be_visible()
        report=read_direction(p,l('#development-tab').click)
        # Set conditions explicitly so the ordinary Direction report has every
        # available real skill family. This is not a request from the bridge.
        if not l('#development-minutes').is_visible():l('#development-filter-toggle').click()
        l('#development-minutes').select_option('60');l('#development-onsite').check()
        report=read_direction(p,l('#development-apply').click)
        assert FOCUS.issubset({item['skill_id'] for item in report['suggestions']})
        l('#plan').click();before=exported(p);assert len(before['entries'])==len(before['history']['attempts'])==1
        report=read_direction(p,l('#development-tab').click)
        assert not l('[data-direction-project]:visible').count()
        if mode=='before':
            first=next(x for x in report['suggestions'] if x['skill_id']=='precision')
            target=l(f'[data-development-focus="{first["id"]}"]:visible').first
            if first['id']!=report['focus_id']:read_direction(p,target.click)
            else:target.click()
            assert not l('[data-direction-project]').count()
            l('#development-detail article.development-focus').screenshot(path=str(out/f'before-{width}-direction.png'),animations='disabled')
            print(width,'before: conscious direction selection, no project link',flush=True)
            return
        seen=set();records=[];catalog=ctx.request.get(base+BASE).json()
        # Exercise the automatically focused suggestion explicitly as well.
        first=next(x for x in report['suggestions'] if x['id']==report['focus_id'])
        families=[first['skill_id']]+sorted(FOCUS-{first['skill_id']})
        for family in families:
            item=next(x for x in report['suggestions'] if x['skill_id']==family)
            report,link=select_item(p,trace,report,item);before_state=state(p,'#kierunek')
            if out and family=='precision':
                l('#development-detail article.development-focus').screenshot(path=str(out/f'after-{width}-direction-precision.png'),animations='disabled')
            n=len(trace.posts);g=len(trace.gets)
            link.click();state_after=state(p,'#laboratorium');assert state_after==before_state+1
            projects=l('[data-experiments]');expect(projects).to_be_visible()
            chosen=next(x for x in catalog['items'] if x['focus'][0]==family)
            expect(projects.locator(f'[data-experiment-id="{chosen["id"]}"]')).to_be_visible()
            expect(projects.locator('[data-experiment-opened-area]')).to_have_attribute('data-experiment-opened-area',family)
            assert trace.gets[g:]==[BASE,BASE+'/'+chosen['id']],trace.gets[g:]
            assert len(trace.posts)==n,trace.posts[n:]
            assert not projects.locator('[data-experiment-focus]:checked').count() # browse is not a fit filter
            assert not projects.locator('[data-experiment-check-field]').count() # no answer key
            assert not trace.checks() and not trace.matching(BASE+'/fit')
            assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            if out and family=='precision':
                p.screenshot(path=str(out/f'after-{width}-precision-projects.png'),animations='disabled')
                projects.locator('[data-experiment-id]').screenshot(path=str(out/f'after-{width}-precision-task.png'),animations='disabled')
            # Native Back restores the same deliberately picked direction from
            # the already-read report, with no report POST during direct return.
            p.go_back();assert state(p,'#kierunek')==before_state
            expect(l('#development-detail article.development-focus')).to_have_attribute('data-direction-id',item['id'])
            expect(l('[data-direction-project]:visible')).to_have_attribute('data-direction-project',family)
            assert len(trace.posts)==n,(family,trace.posts[n:])
            assert not l('[data-experiment-value]').count()
            seen.add(family);records.append({'focus':family,'public_gets':trace.gets[g:],'post_delta':0})
        assert seen==FOCUS
        # Ordinary Forward remains a section traversal, not a restored specific
        # project or a new ID-bearing URL/history state.
        req=len(trace.posts);gets=len(trace.gets)
        p.go_forward();state(p,'#laboratorium');expect(l('#practice-variant')).to_be_visible()
        assert len(trace.posts)==req and len(trace.gets)==gets
        assert not l('[data-experiment-id]').count()
        # Since Projects was left, the usual Direction read is safe; it must not
        # reuse the previous selected report from the bridge.
        report=read_direction(p,p.go_back);state(p,'#kierunek')
        assert not l('[data-direction-project]:visible').count()
        l('#plan').click();assert exported(p)==before
        assert not trace.errors and not trace.foreign and not trace.private
        assert not trace.checks() and not trace.matching(BASE+'/fit')
        if out:(out/f'{width}-direction-bridge.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
        print(width,'all 5 explicitly chosen areas: catalog + exact public detail GET, no personal POST from bridge/Back, no fit/check, plan/history unchanged; natural Forward restores ordinary lab',flush=True)
    finally:ctx.close()

def reset_guard(browser,base,width):
    # A real personal change elsewhere must still invalidate the cache and
    # force the ordinary read, even after a linked Projects excursion.
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL');p=ctx.new_page();p.set_default_timeout(10000)
    trace=Trace(p,base);l=p.locator;p.on('dialog',lambda d:d.accept())
    try:
        p.goto(base,wait_until='networkidle');r=read_direction(p,l('#development-tab').click)
        it=next(x for x in r['suggestions'] if x['id']==r['focus_id']);r,link=select_item(p,trace,r,it)
        link.click();expect(l('[data-experiment-id]')).to_be_visible()
        # Leave the linked session, then explicitly modify personal preferences
        # through a different real view (Map) before re-entering Direction.
        l('#map').click();expect(l('#results')).to_be_visible()
        if not l('#minutes').is_visible():l('#edit').click()
        l('#minutes').select_option('15')
        r=read_direction(p,l('#development-tab').click)
        assert not l('[data-direction-project]:visible').count()
        assert trace.matching(DEV)[-1]['profile']['minutes']==15
        assert all(x['minutes']<=15 for x in r['suggestions'])
        print(width,'actual Map preference edit takes normal fresh Direction read; no stale area link',flush=True)
    finally:ctx.close()
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--chromium');args.add_argument('--width',type=int,nargs='+',default=[390,1440]);args.add_argument('--mode',choices=['before','after'],default='after');args.add_argument('--evidence',type=Path);a=args.parse_args()
    if a.evidence:a.evidence.mkdir(exist_ok=True,parents=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
        try:
            for w in a.width:
                run(browser,base,w,a.evidence,a.mode)
                if a.mode=='after':reset_guard(browser,base,w)
        finally:browser.close()
