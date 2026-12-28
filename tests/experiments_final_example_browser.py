"""One real complete project from displayed source JSON, three viewport widths.

python tests/experiments_final_example_browser.py --checkout . --screenshots ./zrzuty-projekt
Use --chromium with a custom local path; otherwise Playwright chooses its installed browser.
"""
from argparse import ArgumentParser
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit
import json
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve

ROOT=Path(__file__).resolve().parents[1]

def dump(path,data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")

def run(browser,base,width,out):
    ctx=browser.new_context(viewport={'width':width,'height':900 if width>700 else 844},accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(12000);events=[];errors=[];foreign=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    def observe(r):
        loc=urlsplit(r.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:foreign.append(r.url)
        if r.method=='POST' and loc.path.startswith('/api/experiments'):events.append((loc.path,r.post_data_json))
    p.on('request',observe)
    def export():
        with p.expect_download() as e:p.get_by_role('button',name='Pobierz plik',exact=True).click()
        return json.loads(Path(e.value.path()).read_bytes())
    def check(values):
        before=len(events)
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path.endswith('/event-pairs/check')) as response:
            p.locator('[data-experiment-submit]').click()
        assert response.value.ok
        expect(p.locator('[data-experiment-submit]')).not_to_be_disabled()
        assert events[before:]==[('/api/experiments/event-pairs/check',{'version':'experiments.v1','values':values})]
        return {r['id']:r['state'] for r in response.value.json()['checks']}
    def partial_ui(field,status):
        expect(p.locator(f'[data-experiment-check-field="{field}"]')).to_have_attribute('data-experiment-check-state',status)
    def snapshot(name,locator):
        locator.scroll_into_view_if_needed();tree=locator.aria_snapshot()
        (out/f'{width}-{name}.yaml').write_text(tree,encoding='utf-8')
        p.screenshot(path=str(out/f'{width}-{name}.png'),animations='disabled')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    try:
        # Start from an actual new document. No seeded file, no private answers.
        p.goto(base,wait_until='networkidle');p.locator('#plan').click();empty=export()
        assert empty['entries']=={} and empty['history']['attempts']==[] and empty['assessment_draft'] is None
        p.locator('#lab').click();p.locator('[data-experiments-open]').click();expect(p.locator('[data-experiment-id="clean-table"]')).to_be_visible()
        assert not events
        p.locator('[data-experiment-item="event-pairs"]:visible').click();detail=p.locator('[data-experiment-id="event-pairs"]');expect(detail).to_be_visible()
        p.get_by_text('Dane do Pythona / JSON',exact=False).first.click()
        source_json=detail.locator('.xp-source-tools pre')
        source=json.loads(source_json.inner_text());assert set(source)=={'version','project_id','sources'}
        # The user's publicly displayed data, not API solution key or a test hook.
        pairs=defaultdict(dict)
        for _,id_,kind,minute in source['sources'][0]['rows']:pairs[id_][kind]=minute
        result={}
        for key,pair in pairs.items():
            value=pair['finish']-pair['start'] if {'start','finish'}==pair.keys() and pair['finish']>=pair['start'] else None
            result['duration-'+key.lower()]=value
        result['unresolved-count']=sum(x is None for x in result.values())
        assert len(result)==6 and result['duration-a']==17 and result['duration-b']==5
        snapshot('public-source',source_json)
        form=p.locator('[data-experiment-check]')
        if form.get_attribute('open') is None:form.locator(':scope > summary').click()
        p.locator('[data-experiment-value="duration-a"]').fill(str(result['duration-a']))
        p.locator('[data-experiment-null="duration-c"]').check()
        p.locator('[data-experiment-value="duration-d"]').fill('0') # deliberately wrong: missing start is not zero
        p.locator('[data-experiment-value="unresolved-count"]').fill(str(result['unresolved-count']))
        assert not events
        partial={'duration-a':17,'duration-c':None,'duration-d':0,'unresolved-count':3}
        mark=check(partial)
        assert mark=={'duration-a':'match','duration-b':'missing','duration-c':'match','duration-d':'review','duration-e':'missing','unresolved-count':'match'}
        for key,status in mark.items():partial_ui(key,status)
        snapshot('partial-missing-vs-null-vs-zero',form)
        # Correct—not merely restart—the existing local attempt. Record
        # native pointer/focus targets to detect any layout change on blur.
        p.evaluate("""() => {
            window.__experimentAuditEvents=[];
            const controller=new AbortController();window.__experimentAuditStop=()=>controller.abort();
            const rect=k=>{const el=document.querySelector('[data-experiment-null="'+k+'"]');if(!el)return [];const r=el.getBoundingClientRect();return [r.x,r.y,r.width,r.height];};
            const log=e=>{const t=e.target;window.__experimentAuditEvents.push({
                type:e.type,target:t.id||t.getAttribute('data-experiment-null')||t.tagName,
                rects:{'duration-d':rect('duration-d'),'duration-e':rect('duration-e')},
                scroll:scrollY,x:e.clientX??null,y:e.clientY??null,active:document.activeElement?.id
            });};
            ['pointerdown','pointerup','click','focusout','input','change'].forEach(k=>document.addEventListener(k,log,{capture:true,signal:controller.signal}));
        }""")
        try:
            p.locator('[data-experiment-value="duration-b"]').fill(str(result['duration-b']))
            for key in ('duration-d','duration-e'):
                p.locator(f'[data-experiment-null="{key}"]').check()
        except Exception:
            dump(out/f'{width}-correction-pointer-failure.json',p.evaluate('window.__experimentAuditEvents'))
            p.screenshot(path=str(out/f'{width}-correction-pointer-failure.png'),animations='disabled')
            raise
        trace=p.evaluate('window.__experimentAuditEvents');p.evaluate('window.__experimentAuditStop()')
        dump(out/f'{width}-correction-pointer.json',trace)
        for key in ('duration-d','duration-e'):
            start=next(i for i,e in enumerate(trace) if e['type']=='pointerdown' and e['target']==key)
            end=next(e for e in trace[start+1:] if e['type']=='pointerup')
            click=next(e for e in trace[start+1:] if e['type']=='click')
            begin=trace[start]
            assert end['target']==click['target']==key,(width,key,begin,end,click)
            assert all(abs(a-b)<=1 for a,b in zip(begin['rects'][key],end['rects'][key])),(width,key,begin,end)
            assert abs(begin['scroll']-end['scroll'])<=1,(width,key,begin,end)
        assert len(events)==1
        completed=check(result);assert set(completed.values())=={'match'}
        for key in result:partial_ui(key,'match')
        snapshot('own-corrected-artifact',form)
        # Explicit zero is a valid start in another public artifact, not blank.
        cat=p.locator('[data-experiment-browse="planning"]')
        if cat.count() and cat.first.is_visible():cat.first.click()
        p.locator('[data-experiment-item="dependency-dag"]:visible').click()
        expect(p.locator('[data-experiment-id="dependency-dag"]')).to_be_visible()
        form=p.locator('[data-experiment-check]')
        if form.get_attribute('open') is None:form.locator(':scope > summary').click()
        p.locator('[data-experiment-value="a-start"]').fill('0')
        assert len(events)==2
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path.endswith('/dependency-dag/check')) as response:
            p.locator('[data-experiment-submit]').click()
        assert response.value.ok
        expect(p.locator('[data-experiment-submit]')).not_to_be_disabled()
        assert events[-1]==('/api/experiments/dependency-dag/check',{'version':'experiments.v1','values':{'a-start':0}})
        partial_ui('a-start','match')
        p.locator('#plan').click();assert export()==empty
        assert p.evaluate('localStorage.length+sessionStorage.length')==0 and not ctx.cookies()
        assert not errors and not foreign,(errors,foreign)
        print(f'{width}px PASS: complete self-produced 6-field artifact from visible source JSON, partial/repair/full check, explicit null/zero vs missing, journal unchanged',flush=True)
        return {'width':width,'public_result':result,'partial_states':mark,'completed_states':completed,'posts':events,'no_journal_write':True}
    finally:ctx.close()

def main():
    a=ArgumentParser(description=__doc__)
    a.add_argument('--checkout',type=Path,default=ROOT)
    a.add_argument('--chromium',help='Własna ścieżka; domyślnie Chromium Playwright.')
    a.add_argument('--screenshots',type=Path)
    a.add_argument('--width',nargs='+',type=int,default=[390,768,1440])
    args=a.parse_args()
    def verify(out):
        out.mkdir(exist_ok=True,parents=True)
        with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=args.chromium)
            try:
                evidence=[run(browser,url,w,out) for w in args.width]
            finally:
                browser.close()
        dump(out/'full-example-results.json',evidence)
    if args.screenshots:
        verify(args.screenshots.resolve())
    else:
        with TemporaryDirectory() as tmp:verify(Path(tmp))


if __name__=='__main__':
    main()
