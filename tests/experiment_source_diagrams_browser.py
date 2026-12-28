"""Compare optional graph geometry against the actual public tables, not keys."""
import argparse,json,copy
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from workspace_browser import serve

CASES={'dependency-dag':'planning','workflow-trace':'systems'}

def run(browser,url,w,out,candidate):
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},locale='pl-PL')
    p=ctx.new_page();p.set_default_timeout(12000)
    errors=[];foreign=[];bad=[];posts=[];requests=[];metrics={}
    p.on('pageerror',lambda e:errors.append(str(e)));p.on('request',lambda r:foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    p.on('request',lambda r:requests.append(r.url));p.on('request',lambda r:posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None);p.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
    def snap(name,sel):
        x=p.locator(sel);expect(x).to_be_visible();p.evaluate('document.fonts.ready');p.mouse.move(0,0);x.evaluate("n=>n.scrollIntoView({block:'start',behavior:'instant'})");p.wait_for_timeout(100)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        p.screenshot(path=str(out/f'{w}-{name}.png'),animations='disabled')
        x.screenshot(path=str(out/f'{w}-{name}-element.png'),animations='disabled')
    def reach(id):
        target=p.locator(f'[data-experiment-item="{id}"]:visible')
        if not target.count():p.locator(f'[data-experiment-browse="{CASES[id]}"]:visible').click()
        p.locator(f'[data-experiment-item="{id}"]:visible').first.click();expect(p.locator(f'[data-experiment-id="{id}"]')).to_be_visible()
        return p.locator(f'[data-experiment-id="{id}"]')
    def exact_tables(card,public):
        tables=card.locator('.xp-source table');expect(tables).to_have_count(len(public['sources']))
        for table,source in zip(tables.all(),public['sources']):
            assert table.locator('th').all_text_contents()==source['columns']
            actual=table.locator('tbody tr').evaluate_all('rows=>rows.map(r=>Array.from(r.cells,x=>JSON.parse(x.textContent)))')
            assert actual==source['rows']
        # Data JSON still exports the original public tables, not diagram data.
        portable=json.loads(card.locator('.xp-source-tools pre').text_content())
        assert portable=={'version':public['version'],'project_id':public['item']['id'],'sources':public['sources']}
    try:
        p.goto(url,wait_until='networkidle');p.locator('#lab').click();p.locator('[data-experiments-open]').click();expect(p.locator('[data-experiment-id]')).to_be_visible()
        for id in CASES:
            card=reach(id);data=ctx.request.get(url+'/api/experiments/'+id).json();source=data['sources'][0];exact_tables(card,data)
            snap(id+'-sources','.xp-sources')
            if not candidate:
                expect(card.locator('[data-experiment-source-graph]')).to_have_count(0);continue
            details=card.locator(f'[data-experiment-source-graph="{id}"]');expect(details).to_have_count(1);assert not details.evaluate('n=>n.open')
            before=len(posts);network_before=len(requests);details.locator('summary').focus();p.keyboard.press('Enter');assert details.evaluate('n=>n.open');p.wait_for_timeout(100);assert len(requests)==network_before
            visual=details.locator('svg:visible');expect(visual).to_have_count(1);expect(visual).to_have_attribute('role','img')
            expect(visual).to_have_attribute('data-source-graph-mode','narrow' if w<=390 else 'wide')
            b=visual.evaluate('''n=>{const b=n.getBBox(),v=n.viewBox.baseVal,r=n.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height,vw:v.width,vh:v.height,rw:r.width,rh:r.height,label:n.getAttribute('aria-label')}}''')
            assert b['x']>=-0.1 and b['y']>=-0.1 and b['x']+b['w']<=b['vw']+.1 and b['y']+b['h']<=b['vh']+.1,(w,id,b)
            if id=='dependency-dag':
                rows=source['rows'];wanted_nodes={x[0]:x[1] for x in rows};wanted_edges={(pre,x[0]) for x in rows if x[2]!='-' for pre in x[2].split(',')}
                actual_nodes=dict(visual.locator('[data-source-node]').evaluate_all('ns=>ns.map(n=>[n.dataset.sourceNode,Number(n.dataset.sourceMinutes)])'))
                actual_edges={tuple(x) for x in visual.locator('[data-source-from]').evaluate_all('ns=>ns.map(n=>[n.dataset.sourceFrom,n.dataset.sourceTo])')}
                assert actual_nodes==wanted_nodes and actual_edges==wanted_edges,(actual_nodes,actual_edges)
                assert visual.locator('.xp-source-graph-box').evaluate_all("ns=>ns.every(n=>n.getAttribute('class')==='xp-source-graph-box')")
                assert visual.locator('.xp-source-graph-edge').evaluate_all("ns=>ns.every(n=>n.getAttribute('class')==='xp-source-graph-edge')")
                for name,minutes in actual_nodes.items():expect(visual.locator(f'[data-source-node="{name}"]')).to_have_text(f'{name}{minutes} min')
                # Neither fields nor candidate answers nor derived times appear.
                text=visual.text_content();assert all(f'{x} min' in text for x in wanted_nodes.values()) and not visual.locator('[data-source-event]').count()
                for a,c in wanted_edges:assert a+' → '+c in b['label']
            else:
                nodes={x for row in source['rows'] for x in (row[0],row[2])};actual_nodes=set(visual.locator('[data-source-node]').evaluate_all('ns=>ns.map(n=>n.dataset.sourceNode)'))
                wanted_edges={tuple(row) for row in source['rows']};actual_edges={tuple(x) for x in visual.locator('[data-source-from]').evaluate_all('ns=>ns.map(n=>[n.dataset.sourceFrom,n.dataset.sourceEvent,n.dataset.sourceTo])')}
                assert actual_nodes==nodes and actual_edges==wanted_edges,(actual_nodes,actual_edges)
                assert set(visual.locator('.xp-source-graph-event').all_text_contents())=={x[1] for x in source['rows']}
                assert not visual.locator('[data-source-minutes]').count() and all(f'q{i}' not in b['label'] for i in range(1,10))
                for a,event,c in wanted_edges:assert f'{a}, zdarzenie {event}, następny stan {c}' in b['label']
                # Next table remains the actual untouched log.
                expect(card.locator('.xp-source table').nth(1)).to_be_visible()
            assert len(posts)==before;exact_tables(card,data)
            snap(id+'-diagram',f'[data-experiment-source-graph="{id}"]')
            # Native disclosure closes using keyboard and does not send anything.
            details.locator('summary').focus();p.keyboard.press('Space');assert not details.evaluate('n=>n.open');p.wait_for_timeout(100);assert len(posts)==before and len(requests)==network_before
            details.locator('summary').click();assert details.evaluate('n=>n.open');p.emulate_media(forced_colors='active')
            paint=visual.evaluate("n=>({stroke:getComputedStyle(n.querySelector('.xp-source-graph-edge')).stroke,fill:getComputedStyle(n.querySelector('.xp-source-graph-box')).fill,text:getComputedStyle(n.querySelector('.xp-source-graph-id')).fill})")
            assert paint['stroke']!=paint['fill'] and paint['text']!=paint['fill'],(id,paint)
            snap(id+'-forced',f'[data-experiment-source-graph="{id}"]');p.emulate_media(forced_colors='none')
            # Unsupported future geometry and malformed rows must not invent a
            # graph. Exercise the pure DOM factory without changing app data.
            unsupported=copy.deepcopy(source);unsupported['columns'][0]='unknown'
            assert p.evaluate('([id,s])=>window.AivadirExperimentSourceDiagrams.build(id,s,0)===null',[id,unsupported])
            invalid=copy.deepcopy(source);invalid['rows'][0][-1]='invented-node'
            assert p.evaluate('([id,s])=>window.AivadirExperimentSourceDiagrams.build(id,s,0)===null',[id,invalid])
            assert p.evaluate('([id,s])=>window.AivadirExperimentSourceDiagrams.build(id,s,1)===null',[id,source])
            metrics[id]={'bounds':b,'forced':paint,'nodes':sorted(actual_nodes),'edges':sorted(actual_edges)}
        # No graph available for other exercises; participation remains local.
        if w<=390:p.locator('[data-experiment-browse="diagnosis"]').click()
        p.locator('[data-experiment-item="clean-table"]:visible').first.click();expect(p.locator('[data-experiment-id="clean-table"]')).to_be_visible();expect(p.locator('[data-experiment-source-graph]')).to_have_count(0)
        assert not any(path.startswith("/api/experiments") for path,body in posts) and not errors and not bad and not foreign,(posts,errors,bad,foreign)
        assert not ctx.cookies() and p.evaluate('localStorage.length+sessionStorage.length')==0
        (out/f'{w}-metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
        print(f'{w}px: exact public rows/types, all literal graph edges and nodes, native disclosure, no result values, zero requests when toggling, no experiment POST or overflow/error' if candidate else f'{w}px: exact original public tables recorded',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--checkout',type=Path,required=True);a.add_argument('--chromium');a.add_argument('--screenshots',type=Path,required=True);a.add_argument('--candidate',action='store_true');a.add_argument('--width',type=int,choices=(320,390,768,1440),action='append');args=a.parse_args();args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for w in args.width or (1440,390):run(browser,url,w,args.screenshots,args.candidate)
        finally:browser.close()
