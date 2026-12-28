"""Ordinary browser review, independent source oracle, faults and legacy parity."""
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,sys,tempfile
from playwright.sync_api import sync_playwright,expect
from practice_browser import serve
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_practice_edition2 import source_solution
from test_practice_visual_review import observed


def start(page,url):
    page.goto(url);page.locator('#lab').click();expect(page.locator('#practice-focus')).to_be_visible()


def select(page,k,i,title=None):
    mobile=page.locator('#practice-select')
    if mobile.is_visible():mobile.select_option(k)
    else:page.locator(f'[data-practice-id="{k}"]').click()
    if title:expect(page.locator('#practice-focus')).to_have_text(title)
    page.locator('#practice-variant').select_option(str(i));expect(page.locator('#practice-variant')).to_have_value(str(i));expect(page.locator('#practice-choices')).to_be_visible()


def submit(page,j,want):
    page.locator(f'input[name=practice-choice][value="{j}"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź' if want else 'Wróć do rozwiązania')


def run(browser,url,width,shots):
    ctx=browser.new_context(viewport={'width':width,'height':910 if width>=1000 else 844},accept_downloads=True,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000);errors=[];http=[];calls=[];foreign=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:http.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));page.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    def shot(name,element=None):
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if shots:
            path=str(shots/f'{width}-{name}.png')
            if element:element.screenshot(path=path,animations='disabled')
            else:page.screenshot(path=path,full_page=True,animations='disabled')
    def export():
        page.locator('#plan').click();expect(page.locator('#myplan')).to_be_visible()
        with page.expect_download() as downloaded:page.get_by_role('button',name='Pobierz plik').click()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.json';downloaded.value.save_as(p);return json.loads(p.read_text())
    def inspect(data,body,choice,want):
        pane=page.locator('.practice-visual-review');explain=page.locator('.pr-text')
        plain=ctx.request.post(f'{url}/api/practice/{body["id"]}/check?edition=2',data=dict(version='practice-v2',variant=body['variant'],choice=choice)).json()
        if data is None:expect(pane).to_have_count(0);expect(page.locator('#practice-feedback')).to_contain_text(plain['explanation']);return
        expect(pane).to_be_visible();expect(pane).to_have_attribute('data-pr-kind',data['kind']);expect(pane.locator('svg[aria-hidden=true]')).to_have_count(3)
        heading_contrast=pane.locator('h3').evaluate(r'''element => {
          function channels(s){return s.match(/[\d.]+/g).map(Number);}
          const light=([r,g,b])=>[r,g,b].map(x=>x/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((s,c,i)=>s+c*[.2126,.7152,.0722][i],0);
          const ink=channels(getComputedStyle(element).color);let node=element,bg;
          do{bg=channels(getComputedStyle(node).backgroundColor);node=node.parentElement;}while(bg.length===4&&bg[3]===0&&node);
          const levels=[light(ink),light(bg)].sort((a,b)=>a-b);return (levels[1]+.05)/(levels[0]+.05);
        }''')
        assert heading_contrast>=4.5,(body['id'],body['variant'],heading_contrast)
        field={'diagnosis':'total','precision':'difference','planning':'margin','systems':'closing'}[data['kind']]
        actual=[int(e.get_attribute('data-pr-value')) for e in pane.locator('[data-pr-value]').all()];assert actual==[r[field] for r in data['rows']],(body,actual)
        if data['kind']!='systems':expect(pane.locator('.pr-target')).to_have_count(1)
        else:
            expect(pane.locator('.pr-queue-final')).to_contain_text(str(data['rows'][-1]['closing']));assert pane.locator('.pr-unused-note').count()==sum(r['unused']>0 for r in data['rows'])
        expect(page.locator('#practice-data-diagram')).to_be_visible()
        expect(explain.locator('p')).to_be_hidden();explain.locator('summary').press('Enter');expect(explain.locator('p')).to_have_text(plain['explanation']);explain.locator('summary').press('Space');expect(explain.locator('p')).to_be_hidden()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    try:
        page.goto(url,wait_until='networkidle');page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();page.get_by_role('radio',name='C',exact=True).check();page.get_by_role('button',name='Podsumuj teraz').click();page.get_by_role('button',name='Zapisz tę próbę w historii').click();page.locator('[data-assign]:visible').first.click();baseline=export();assert len(baseline['entries'])==len(baseline['history']['attempts'])==1
        page.locator('#lab').click();expect(page.locator('#practice-choices')).to_be_visible()
        catalog=ctx.request.get(url+'/api/practice?edition=2').json();expected=[]
        for item in catalog['exercises']:
            k=item['id']
            for i in range(3):
                select(page,k,i,item['title']);body=ctx.request.get(f'{url}/api/practice/{k}?variant={i}&edition=2').json();a,_=source_solution(body);review=observed(body)
                expect(page.locator('.practice-visual-review, .pr-text')).to_have_count(0)
                expect(page.locator('#practice-feedback')).to_be_empty();expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
                if i==2 and review:shot(k+'-przed')
                suffix='?edition=2'+('&review=1' if review else '')
                wrong=(a+1)%3;submit(page,wrong,False);inspect(review,body,wrong,False);expected.append((f'{url}/api/practice/{k}/check'+suffix,dict(version='practice-v2',variant=i,choice=wrong)))
                if i==2 and review:shot(k+'-omowienie',page.locator('.practice-visual-review'))
                page.locator('#practice-repeat').click();expect(page.locator('.practice-visual-review,.pr-text')).to_have_count(0);expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
                submit(page,a,True);inspect(review,body,a,True);expected.append((f'{url}/api/practice/{k}/check'+suffix,dict(version='practice-v2',variant=i,choice=a)))
                if i==2 and review:shot(k+'-po')
        sent=[(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u];assert sent==expected,(sent,expected)
        # A bad review payload must not suppress a valid canonical result or
        # display fabricated numbers. Plain textual feedback remains visible.
        select(page,'diagnosis-delay',0);body=dict(version='practice-v2',variant=0,choice=1);target='**/api/practice/diagnosis-delay/check?edition=2&review=1'
        actual=ctx.request.post(url+'/api/practice/diagnosis-delay/check?edition=2&review=1',data=body).json();actual['review']['data']['rows'][0]['total']+=100
        tampered=lambda route:route.fulfill(status=200,content_type='application/json',body=json.dumps(actual));page.route(target,tampered)
        submit(page,1,True);expect(page.locator('.practice-visual-review')).to_have_count(0);expect(page.locator('#practice-feedback')).to_contain_text(actual['explanation']);page.unroute(target,tampered)
        # If an optional request fails entirely, do not automatically replay.
        # A user may explicitly request the existing text-only endpoint.
        page.locator('#practice-repeat').click();broken=lambda r:r.abort();page.route(target,broken)
        before=len([1 for m,u,_ in calls if m=='POST' and '/api/practice/' in u]);page.locator('input[name=practice-choice][value="1"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-text-only')).to_be_visible();expect(page.locator('input[name=practice-choice][value="1"]')).to_be_checked()
        assert len([1 for m,u,_ in calls if m=='POST' and '/api/practice/' in u])==before+1
        page.locator('#practice-text-only').click();expect(page.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź');expect(page.locator('#practice-feedback')).to_contain_text(actual['explanation']);expect(page.locator('.practice-visual-review')).to_have_count(0);page.unroute(target,broken)
        assert [(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u][-2:]==[(url+'/api/practice/diagnosis-delay/check?edition=2&review=1',body),(url+'/api/practice/diagnosis-delay/check?edition=2',body)]
        # A real successful result from the prior edition cannot show review or
        # feedback on a v2 answer, even if its key and visible score match.
        page.locator('#practice-repeat').click();prior=ctx.request.post(url+'/api/practice/diagnosis-delay/check?edition=1&review=1',data=dict(body,version='practice-v1')).json();assert prior['correct'];assert prior['review']
        stale=lambda route:route.fulfill(status=200,content_type='application/json',body=json.dumps(prior));page.route(target,stale)
        page.locator('input[name=practice-choice][value="1"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-retry')).to_be_visible();expect(page.locator('.practice-visual-review')).to_have_count(0);expect(page.locator('#practice-text-only')).to_have_count(0);expect(page.locator('#practice-check')).to_be_disabled();page.unroute(target,stale)
        page.locator('#practice-retry').click();expect(page.locator('input[name=practice-choice]:checked')).to_have_count(0)
        # High contrast: all values still text, decorative SVG hidden to AT.
        if width==390:
            page.emulate_media(forced_colors='active');submit(page,1,True);expect(page.locator('.practice-visual-review')).to_be_visible();shot('wymuszone-kolory',page.locator('.practice-visual-review'));page.emulate_media(forced_colors='none')
        assert export()==baseline
        assert not errors and not http and not foreign,(errors,http,foreign)
        print(f'{width}px PASS 15 variants before/after, 30 wrong/correct submissions, 24 actual diagrams + 6 textual results; full explanation keyboard, exact source values, malformed review text fallback, transport explicit text-only, stale revision rejected, unchanged history/plan',flush=True)
    finally:ctx.close()


def mixed(browser,old,new,oldpath,newpath):
    # Use new index/JS/review assets in a real old application, or previous
    # practice.js in the new application. Only static resources are substituted.
    for url,side in ((new,'old UI / new server'),(old,'new UI / old server')):
        ctx=browser.new_context(viewport={'width':1440,'height':910});p=ctx.new_page();calls=[];errors=[];bad=[];p.set_default_timeout(12000)
        p.on('request',lambda r:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));p.on('pageerror',lambda e:errors.append(str(e)));p.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
        # Pair the complete static frontend revision with the other real API.
        # Supplying only practice.js/HTML would leave newer art or fonts missing.
        from mimetypes import guess_type
        from urllib.parse import urlsplit, unquote
        source=oldpath if side.startswith('old') else newpath
        static=(source/'static').resolve()
        p.route(url+'/',lambda r:r.fulfill(content_type='text/html',body=(static/'index.html').read_bytes()))
        def serve_asset(route):
            name=unquote(urlsplit(route.request.url).path).removeprefix('/static/')
            asset=(static/name).resolve()
            if not asset.is_relative_to(static) or not asset.is_file():
                route.fulfill(status=404,content_type='text/plain',body='Missing static resource in selected frontend')
                return
            route.fulfill(content_type=guess_type(asset)[0] or 'application/octet-stream',body=asset.read_bytes())
        p.route('**/static/**',serve_asset)
        try:
            start(p,url);select(p,'diagnosis-delay',0);submit(p,1,True);expect(p.locator('.practice-visual-review')).to_have_count(0);expect(p.locator('#practice-feedback')).to_contain_text('Od każdego z dwóch czasów')
            actual=[(u,b) for m,u,b in calls if m=='POST' and '/api/practice/' in u]
            suffix='?edition=2'+('&review=1' if side.startswith('new') else '')
            assert actual==[(url+'/api/practice/diagnosis-delay/check'+suffix,dict(version='practice-v2',variant=0,choice=1))],(side,actual)
            assert not errors and not bad,(side,errors,bad)
            print('PASS '+side+' with canonical text only; real API server',flush=True)
        finally:ctx.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--chromium',default=None);ap.add_argument('--shots',type=Path);ap.add_argument('--baseline',type=Path);args=ap.parse_args()
    if args.shots:args.shots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        try:
            for width in (390,768,1440):run(browser,url,width,args.shots)
            if args.baseline:
                with serve(args.baseline.resolve()) as old:mixed(browser,old,url,args.baseline,Path(__file__).resolve().parents[1])
        finally:browser.close()
