"""Illustration QA via ordinary controls and real API (no answer substitutions)."""
import argparse,json,hashlib,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from workspace_browser import serve

def run(browser,url,w,out,candidate):
    pctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},locale='pl-PL',accept_downloads=True)
    p=pctx.new_page();p.set_default_timeout(12000)
    errors=[];bad=[];foreign=[];responses=[];metrics={}
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    p.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
    p.on('response',lambda r:responses.append(r) if r.request.method=='POST' and urlsplit(r.url).path in ('/api/development','/api/assessment','/api/career') else None)
    def snap(name,sel,task=None,stage=False):
        x=p.locator(sel);expect(x).to_be_visible();p.evaluate('document.fonts.ready');p.mouse.move(0,0)
        x.evaluate("n=>n.scrollIntoView({block:'center',behavior:'instant'})")
        p.wait_for_timeout(120)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        svgs=x.locator('svg:visible').all()
        art=[]
        for s in svgs:
            if s.get_attribute('class') and ('editorial-task-plate' in s.get_attribute('class') or 'development-step-scene' in s.get_attribute('class')):
                b=s.evaluate('''n=>{const b=n.getBBox(),v=n.viewBox.baseVal,r=n.getBoundingClientRect();return {class:n.getAttribute('class'),task:n.dataset.exerciseArt||null,stage:n.dataset.exerciseStage||null,x:b.x,y:b.y,w:b.width,h:b.height,vw:v.width,vh:v.height,rw:r.width,rh:r.height,hidden:n.getAttribute('aria-hidden'),text:n.textContent,hash:n.outerHTML}}''')
                b['hash']=hashlib.sha256(b['hash'].encode()).hexdigest()
                if candidate and task:
                    assert b['task']==task and b['hidden']=='true' and not b['text'].strip(),(name,b)
                    assert b['x']>=-0.1 and b['y']>=-0.1 and b['x']+b['w']<=b['vw']+.1 and b['y']+b['h']<=b['vh']+.1,(name,b)
                art.append(b)
        if task:assert len(art)==(3 if stage else 1),(name,art)
        metrics[name]=art
        p.screenshot(path=str(out/f'{w}-{name}.png'),animations='disabled')
        x.screenshot(path=str(out/f'{w}-{name}-art.png'),animations='disabled')
    def dev_action(control):
        with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/development') as result:control.click()
        r=result.value;assert r.status==200;rj=r.json();expect(p.locator('.development-focus')).to_be_visible()
        return rj
    def focus(id,report):
        if report['focus_id']==id:return report
        return dev_action(p.locator(f'[data-development-focus="{id}"]:visible').first)
    try:
        p.goto(url,wait_until='networkidle');expect(p.locator('#studio-actions button')).to_be_visible()
        p.locator('[data-studio-skill="systems"]').click()
        select=p.locator('#studio-task-select')
        if select.is_visible():select.select_option('ev')
        expect(p.locator('[data-workspace-development="ev"]')).to_be_visible()
        snap('01-pracownia-ev','.studio-task-art','ev')
        snap('02-pracownia-etapy','#studio-path .studio-stage-rail','ev',True)
        report=dev_action(p.locator('[data-workspace-development="ev"]').first);report=focus('ev',report)
        assert report['focus_id']=='ev' and report['attempted']==0
        snap('03-kierunek-ev','.development-image','ev');snap('04-kierunek-etapy-ev','.dev-stage-rail','ev',True)
        if not p.locator('#development-onsite').is_visible():p.locator('#development-filter-toggle').click()
        p.locator('#development-onsite').set_checked(True)
        report=dev_action(p.locator('#development-apply'))
        for id,number in [('bench','05'),('guide','07')]:
            report=focus(id,report);assert report['focus_id']==id and report['attempted']==0
            snap(number+'-kierunek-'+id,'.development-image',id)
            snap(str(int(number)+1).zfill(2)+'-etapy-'+id,'.dev-stage-rail',id,True)
            assert all(x['hash']!=y['hash'] for i,x in enumerate(metrics[str(int(number)+1).zfill(2)+'-etapy-'+id]) for y in metrics[str(int(number)+1).zfill(2)+'-etapy-'+id][i+1:]),id
        p.locator('#career-tab').click();expect(p.locator('#career-detail')).to_be_visible()
        for id,exercise,n in [('production-preparation','bench','09'),('technical-documentation','guide','10')]:
            p.locator(f'[data-career-path="{id}"]').click();expect(p.locator('#career-detail')).to_have_attribute('data-path-id',id)
            snap(n+'-zawody-'+exercise,'.career-art',exercise)
        # Unchanged quality route artwork and all changes only by deliberate navigation.
        p.locator('[data-career-path="quality-control"]').click();expect(p.locator('#career-detail')).to_have_attribute('data-path-id','quality-control')
        snap('11-zawody-kontrola','.career-art')
        p.locator('#plan').click();with_download=p.expect_download()
        with with_download as exported:p.locator('#export-plan').click()
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'plan.json';exported.value.save_as(f);data=json.loads(f.read_text())
        assert data['entries']=={} and data['history']['attempts']==[] and (data['assessment_draft'] is None or data['assessment_draft']['answers']=={'samples':{},'behavior':{}})
        assert not errors and not bad and not foreign,(errors,bad,foreign)
        (out/f'{w}-metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
        print(f'{w}px: task-specific art across Workspace, Direction and Careers; 3 stages per mapped task; no assignment or answers, no overflow/error.',flush=True)
    finally:pctx.close()

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--checkout',type=Path,required=True);a.add_argument('--chromium');a.add_argument('--screenshots',type=Path,required=True);a.add_argument('--candidate',action='store_true');a.add_argument('--width',type=int,action='append',choices=(390,768,1440))
    args=a.parse_args();args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=args.chromium)
        try:
            for w in args.width or (1440,768,390):run(b,url,w,args.screenshots,args.candidate)
        finally:b.close()
