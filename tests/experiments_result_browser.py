"""Actual browser grouping of artifact fields. Test process uses synthetic reference data only."""
import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from experiments_browser import Trace,reach,fill_value,call,BASE,canonical,alternative
from experiment_content import EXPERIMENTS
from browser_flow import local_server
from journal_browser import exported

def run(browser,base,width,mode,out):
    ctx=browser.new_context(viewport={'width':width,'height':920},locale='pl-PL',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);trace=Trace(p,base);l=p.locator;p.on('dialog',lambda d:d.accept())
    items={x.id:x for x in EXPERIMENTS}
    try:
        p.goto(base,wait_until='networkidle');l('#plan').click();personal=exported(p)
        l('#lab').click();l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible();item=items['clean-table'];card=reach(p,item)
        card.locator('[data-experiment-jump=check]').click()
        for f in item.fields:fill_value(p,f,f.expected)
        path=BASE+'/'+item.id+'/check'
        payload,answer=call(p,path,card.locator('[data-experiment-submit]').click)
        assert all(r['state']=='match' for r in answer['checks'])
        expect(card.locator('[data-experiment-check-field]')).to_have_count(len(item.fields))
        result=card.locator('[data-experiment-results]')
        result.scroll_into_view_if_needed();result.screenshot(path=str(out/f'{mode}-{width}-all-correct.png'),animations='disabled')
        if mode=='before':
            assert result.locator('[data-experiment-check-state="match"]:visible').count()==len(item.fields)
            print(width,'before all',len(item.fields),'matching field explanations visible',flush=True)
            card.get_by_role('button',name='Wyczyść pola').click();item=items['event-pairs'];card=reach(p,item)
            card.locator('[data-experiment-jump=check]').click();nullf=next(f for f in item.fields if f.expected is None)
            wrong=next(f for f in item.fields if f.expected is not None and f.kind=='integer')
            fill_value(p,nullf,None);fill_value(p,wrong,alternative(wrong))
            call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
            result=card.locator('[data-experiment-results]');expect(result.locator('[data-experiment-check-field]:visible')).to_have_count(len(item.fields))
            result.screenshot(path=str(out/f'{mode}-{width}-partial.png'),animations='disabled')
            return
        assert result.locator('[data-experiment-check-state="match"]:visible').count()==0
        counts=result.locator('[data-experiment-result-count]')
        assert counts.count()==3
        assert {k:int(result.locator(f'[data-experiment-result-count="{k}"] b').inner_text()) for k in ('match','review','missing')}=={'match':len(item.fields),'review':0,'missing':0}
        n=len(trace.checks())
        matched=result.locator('[data-experiment-result-group=match]');expect(matched).to_have_count(1)
        matched.locator('summary').click();expect(result.locator('[data-experiment-check-state=match]:visible')).to_have_count(len(item.fields))
        for f,r in zip(item.fields,answer['checks']):
            assert f.id==r['id'];expect(result.locator(f'[data-experiment-check-field="{f.id}"]')).to_contain_text(r['detail'])
        assert len(trace.checks())==n
        matched.locator('summary').click()
        card.get_by_role('button',name='Wyczyść pola').click()
        # Real null/zero choices in another project and an intentionally wrong value,
        # with all other fields deliberately omitted.
        item=items['event-pairs'];card=reach(p,item)
        card.locator('[data-experiment-jump=check]').click()
        nullf=next(f for f in item.fields if f.expected is None)
        wrong=next(f for f in item.fields if f.expected is not None and f.kind=='integer')
        fill_value(p,nullf,None);fill_value(p,wrong,alternative(wrong))
        body,answer=call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        assert body['values'][nullf.id] is None
        assert sum(r['state']=='match' for r in answer['checks'])==1 and sum(r['state']=='review' for r in answer['checks'])==1
        result=card.locator('[data-experiment-results]');expect(result.locator('[data-experiment-check-state=review]:visible')).to_have_count(1)
        assert not result.locator('[data-experiment-check-state=match]:visible').count() and not result.locator('[data-experiment-check-state=missing]:visible').count()
        result.screenshot(path=str(out/f'{mode}-{width}-partial.png'),animations='disabled')
        n=len(trace.checks())
        missing=result.locator('[data-experiment-result-group=missing]');missing.locator('summary').click()
        expect(result.locator('[data-experiment-check-state=missing]:visible')).to_have_count(len(item.fields)-2)
        assert not result.locator('[data-experiment-check-state=missing] .xp-expected-value').count()
        assert 'nieujawnione' in missing.text_content()
        missing.locator('summary').click()
        review=result.locator('[data-experiment-check-state=review] [data-experiment-correction]')
        review.click();expect(card.locator(f'[data-experiment-value="{wrong.id}"]')).to_be_focused()
        assert len(trace.checks())==n
        # An actually correct zero from another exercise remains submitted, not omitted.
        item=items['dependency-dag'];card=reach(p,item);zero=next(f for f in item.fields if f.expected==0)
        card.locator('[data-experiment-jump=check]').click();fill_value(p,zero,0)
        body,answer=call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        assert canonical(body['values'])==canonical({zero.id:0})
        assert next(row for row in answer['checks'] if row['id']==zero.id)['state']=='match'
        card.get_by_role('button',name='Wyczyść pola').click()
        body,answer=call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        assert body['values']=={} and all(r['state']=='missing' and r['expected'] is None for r in answer['checks'])
        assert not card.locator('[data-experiment-check-state=missing]:visible').count()
        l('#plan').click();assert exported(p)==personal
        assert not trace.errors and not trace.foreign and not trace.private
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        print(width,'after grouped 11 matching fields, full details preserved, partial review visible, correction focus without API, explicit null/zero/missing exact, personal plan unchanged',flush=True)
    finally:ctx.close()
def correction_pointer(browser,base,width):
    # A true pointer click on D's checkbox can be lost when blur of B emits
    # another change and causes the status below the form to reflow. Exercise
    # that exact natural sequence, with no synthetic blur or wait.
    ctx=browser.new_context(viewport={'width':width,'height':900 if width>700 else 844},accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);trace=Trace(p,base);l=p.locator
    try:
        p.goto(base,wait_until='networkidle');l('#lab').click();l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible()
        item=next(it for it in EXPERIMENTS if it.id=='event-pairs');card=reach(p,item)
        card.locator('.xp-source-tools summary').click()
        card.locator('[data-experiment-jump=check]').click();f={field.id:field for field in item.fields}
        for key,val in {'duration-a':17,'duration-c':None,'duration-d':0,'unresolved-count':3}.items():fill_value(p,f[key],val)
        _,partial=call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        assert any(row['state']=='review' for row in partial['checks'])
        card.locator('[data-experiment-check]').scroll_into_view_if_needed()
        # Real focus and mouse behavior only.
        l('[data-experiment-value=duration-b]').fill('5')
        l('[data-experiment-null=duration-d]').check()
        l('[data-experiment-null=duration-e]').check()
        expect(l('[data-experiment-null=duration-d]')).to_be_checked();expect(l('[data-experiment-null=duration-e]')).to_be_checked()
        assert len(trace.checks())==1
        body,complete=call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        assert canonical(body['values'])==canonical({field.id:field.expected for field in item.fields})
        assert all(row['state']=='match' for row in complete['checks']) and len(trace.checks())==2
        assert not trace.errors and not trace.foreign
        print(width,'natural input→blur→checkbox correction: two nulls selected immediately, no extra POST',flush=True)
    finally:ctx.close()

def forced_colors(browser,base,out):
    ctx=browser.new_context(viewport={'width':390,'height':900},forced_colors='active',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(10000);trace=Trace(p,base);l=p.locator
    try:
        p.goto(base,wait_until='networkidle');l('#lab').click();l('[data-experiments-open]').click();expect(l('[data-experiment-id=clean-table]')).to_be_visible()
        assert p.evaluate("matchMedia('(forced-colors:active)').matches")
        item=next(it for it in EXPERIMENTS if it.id=='event-pairs');card=reach(p,item)
        card.locator('[data-experiment-jump=check]').click();f={field.id:field for field in item.fields}
        for key,val in {'duration-a':17,'duration-c':None,'duration-d':0,'unresolved-count':3}.items():fill_value(p,f[key],val)
        call(p,BASE+'/'+item.id+'/check',card.locator('[data-experiment-submit]').click)
        result=card.locator('[data-experiment-results]');expect(result.locator('[data-experiment-check-state=review]:visible')).to_have_count(1)
        for word in ('Zgodne','Do poprawy','Brak'):expect(result.get_by_text(word,exact=True)).to_be_visible()
        n=len(trace.checks())
        for group,key,count in [(result.locator('[data-experiment-result-group=match]'),'match',3),(result.locator('[data-experiment-result-group=missing]'),'missing',2)]:
            summary=group.locator('summary');summary.focus();p.keyboard.press('Enter')
            expect(group.locator(f'[data-experiment-check-state={key}]:visible')).to_have_count(count)
            expect(summary).to_contain_text('Zwiń pola')
            p.keyboard.press('Enter');expect(group.locator(f'[data-experiment-check-state={key}]:visible')).to_have_count(0)
        review=result.locator('[data-experiment-correction]');review.focus();p.keyboard.press('Enter')
        expect(card.locator('[data-experiment-value=duration-d]')).to_be_focused()
        assert len(trace.checks())==n
        # Audit actual computed system palette, not nominal author colors.
        ratios=result.evaluate("""root=>{
          const rgb=s=>s.match(/[0-9.]+/g).map(Number);
          const lum=v=>v.slice(0,3).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4).reduce((a,b,i)=>a+b*[.2126,.7152,.0722][i],0);
          const out=[];
          for(const node of root.querySelectorAll('.xp-result-count span,.xp-result-count b,.xp-result-toggle b,.xp-result-toggle span,.xp-check-state,.xp-correct-value')){
            if(!node.getClientRects().length)continue;
            let e=node,bg=rgb(getComputedStyle(e).backgroundColor);
            while(e.parentElement&&bg[3]===0){e=e.parentElement;bg=rgb(getComputedStyle(e).backgroundColor);}
            const fg=rgb(getComputedStyle(node).color),a=lum(fg),b=lum(bg);
            out.push((Math.max(a,b)+.05)/(Math.min(a,b)+.05));
          }
          return out;
        }""")
        assert ratios and all(r>=4.5 for r in ratios),ratios
        result.screenshot(path=str(out/'390-forced-colors-partial.png'),animations='disabled')
        assert not trace.errors and not trace.foreign
        print('forced colors: visible counts and review, keyboard expands/closes every group and focuses correction, min actual contrast',round(min(ratios),2),'no additional POST',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--chromium');args.add_argument('--width',type=int,nargs='+',default=[390,768,1440]);args.add_argument('--mode',choices=['before','after'],default='after');args.add_argument('--evidence',type=Path,default=Path('/tmp/aivadir-experiment-result'));a=args.parse_args();a.evidence.mkdir(exist_ok=True,parents=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
        try:
            for w in a.width:
                run(browser,base,w,a.mode,a.evidence)
                if a.mode=='after':correction_pointer(browser,base,w)
            if a.mode=='after':forced_colors(browser,base,a.evidence)
        finally:browser.close()
