"""Theme snapshots + representative computed contrast; real local app, synthetic data."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from urllib.parse import urlsplit
from urllib.error import URLError
from playwright.sync_api import sync_playwright,expect
from PIL import Image

@contextmanager
def serve(root):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    with subprocess.Popen([sys.executable,'-B','-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],cwd=root) as process:
        try:
            for i in range(100):
                if process.poll() is not None: raise RuntimeError('server exited')
                try:
                    with urlopen(f'{url}/api/health',timeout=1) as r:
                        if r.status==200: break
                except (URLError,TimeoutError):time.sleep(.1)
            else:raise RuntimeError('server unavailable')
            yield url
        finally:process.terminate()

# Solid-background approximation. Gradient/image backgrounds flagged instead of
# claiming WCAG conformance based on nominal CSS colors. Sample text foreground
# composited over effective ancestor background; no subpixel raster assumptions.
SAMPLE_JS=r'''node=>{
 const cs=getComputedStyle(node),layers=[];
 const rgba=value=>{
   let v=value.match(/^rgba?\(([^)]+)\)$/);if(!v)return null;
   const n=v[1].split(/[,\s/]+/).filter(Boolean).map(Number);return n.length>=3&&!n.some(Number.isNaN)?[n[0],n[1],n[2],n[3]??1]:null;
 };
 const blend=(over,base)=>[0,1,2].map(i=>over[3]*over[i]+(1-over[3])*base[i]);
 for(let n=node;n;n=n.parentElement){let s=getComputedStyle(n);layers.unshift({bg:rgba(s.backgroundColor),image:s.backgroundImage,opacity:Number(s.opacity),name:n.tagName+'#'+n.id+'.'+n.className});}
 let bg=[255,255,255],gradient=false,opacity=1;
 for(const row of layers){if(row.bg){bg=blend(row.bg,bg);if(row.bg[3]===1)gradient=false;} if(row.image!=='none')gradient=true;opacity*=row.opacity;}
 const fgRaw=rgba(cs.color),fg=fgRaw?blend(fgRaw,bg):null;
 const lin=n=>n/255<=.04045?(n/255)/12.92:Math.pow(((n/255)+.055)/1.055,2.4);
 const l=c=>.2126*lin(c[0])+.7152*lin(c[1])+.0722*lin(c[2]);
 const ratio=(a,b)=>(Math.max(l(a),l(b))+.05)/(Math.min(l(a),l(b))+.05);
 let minimum=4.5; const size=parseFloat(cs.fontSize),weight=parseInt(cs.fontWeight);if(size>=24||size>=18.667&&weight>=700)minimum=3;
 const rect=node.getBoundingClientRect(),outline=rgba(cs.outlineColor),border=rgba(cs.borderBottomColor);
 return {text:node.innerText?.trim().slice(0,100)||node.getAttribute('aria-label')||'',fg:cs.color,bg:bg.map(x=>Math.round(x)),gradient,opacity,ratio:fg?Math.round(ratio(fg,bg)*100)/100:null,minimum,fontSize:size,fontWeight:weight,rect:{x:rect.x,y:rect.y,w:rect.width,h:rect.height},outline:cs.outlineStyle+' '+cs.outlineWidth+' '+cs.outlineColor,outlineContrast:outline?Math.round(ratio(blend(outline,bg),bg)*100)/100:null,borderBottom:cs.borderBottomStyle+' '+cs.borderBottomWidth+' '+cs.borderBottomColor,borderContrast:border?Math.round(ratio(blend(border,bg),bg)*100)/100:null,focusVisible:node.matches(':focus-visible')};
}'''


def run_browser(browser,url,w,folder):
    errors=[]; foreign=[]; bad=[]; result={}
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},device_scale_factor=1,locale='pl-PL')
    page=ctx.new_page();page.set_default_timeout(12000)
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    page.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    page.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    def contrast(selector):
        node=page.locator(selector+':visible').first
        return node.evaluate(SAMPLE_JS) if node.count() else None
    def capture(name,selectors,dialog=False,focus=False):
        if not focus:page.mouse.move(0,0)
        if not dialog and not focus:page.evaluate('scrollTo(0,0)')
        page.wait_for_timeout(100)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        samples={s:contrast(s) for s in selectors}
        common=['#heading','#kicker','nav .brand','nav button.selected','nav button#help']
        samples.update({s:contrast(s) for s in common})
        # Distinguish SVG illustrations from broken/zero-size containers. Their
        # original palettes require separate visual inspection, not text WCAG.
        arts=page.locator('svg:visible').evaluate_all('(nodes)=>nodes.filter(n=>n.getBoundingClientRect().width>=25).map(n=>({cl:n.getAttribute("class")||"",w:Math.round(n.getBoundingClientRect().width),h:Math.round(n.getBoundingClientRect().height),shapes:n.querySelectorAll("path,line,rect,circle,polygon,ellipse,polyline").length})).filter(n=>n.shapes>1)')
        selected=page.locator('nav button.selected');expect(selected).to_have_count(1);expect(selected).to_have_attribute('aria-current','page')
        # Supplemental scan of visible non-disabled direct text nodes, excluding
        # gradients and decorative ARIA-hidden marks. This is diagnostic only:
        # transparent/painted ancestor layering is approximate.
        text_audit=page.evaluate(r'''()=>{
            const sample=__SAMPLE__;
            const out=[],seen=new Set();
            for(const n of document.querySelectorAll('body *')){
                if(n instanceof SVGElement||n.closest('[aria-hidden=true],[hidden],[disabled]')||n.closest('dialog:not([open])')||n.closest('.sr-only')||n.tagName==='SCRIPT'||n.tagName==='STYLE'||n.tagName==='OPTION')continue;
                if(n.checkVisibility&&!n.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
                const rect=n.getBoundingClientRect();if(rect.width<4||rect.height<4||!n.childNodes.length)continue;
                const text=[...n.childNodes].filter(v=>v.nodeType===Node.TEXT_NODE).map(v=>v.textContent).join(' ').trim();if(!text)continue;
                const r=sample(n);if(r.gradient||r.opacity<.99||r.ratio===null||r.ratio>=r.minimum)continue;
                const id=n.tagName+'#'+n.id+'.'+n.className+'|'+r.fg+'|'+r.bg.join(',');if(seen.has(id))continue;seen.add(id);
                out.push({element:n.tagName+'#'+n.id+'.'+n.className,text:text.slice(0,100),ratio:r.ratio,minimum:r.minimum,fg:r.fg,bg:r.bg});
            }
            return out;
        }'''.replace('__SAMPLE__',SAMPLE_JS))
        p=folder/f'{w}-{name}.png';page.screenshot(path=str(p),full_page=False,animations='disabled')
        page.screenshot(path=str(folder/f'{w}-{name}-full.png'),full_page=True,animations='disabled')
        with Image.open(p) as im:
            rgb=im.convert('RGB');pixels=rgb.getdata();near_white=sum(r>=240 and g>=240 and b>=240 for r,g,b in pixels)/(rgb.width*rgb.height)
            white=sum(r>=250 and g>=250 and b>=250 for r,g,b in pixels)/(rgb.width*rgb.height)
        result[name]={'near_white':round(near_white*100,2),'white':round(white*100,2),'contrast':samples,'art':arts,
                      'active_nav':selected.get_attribute('id'),'height':page.evaluate('document.documentElement.scrollHeight'),'text_audit':text_audit}
    def tab(id,visible):
        page.locator('#'+id).click();expect(page.locator(visible)).to_be_visible()
        expect(page.locator('#'+id)).to_have_attribute('aria-current','page')
    def select_exercise(id):
        select=page.locator('#practice-select')
        if select.is_visible():select.select_option(id)
        else:page.locator(f'[data-practice-id="{id}"]').click()
    def create(title,primary,second='',minutes=25,onsite=False):
        page.locator('#custom-create').click();expect(page.locator('#custom-dialog')).to_be_visible()
        page.locator('#custom-title').fill(title);page.locator('#custom-description').fill('Porównaj dane z przykładowego stanowiska i opisz rozbieżności.')
        page.locator('#custom-success').fill('Tabela zawiera trzy wiersze z poprawnymi jednostkami.')
        page.locator('#custom-skill').select_option(primary)
        if page.locator('.custom-editor-additional').count() and page.locator('.custom-editor-additional').get_attribute('open') is None: page.locator('.custom-editor-additional>summary').click()
        page.locator('#custom-secondary-1').select_option(second);page.locator('#custom-minutes').fill(str(minutes));page.locator('#custom-onsite').set_checked(onsite)
        return page.locator('#custom-save')
    try:
        page.goto(url+'/?practice-edition=1',wait_until='networkidle');expect(page.locator('#workspace-dashboard.studio')).to_be_visible()
        capture('assessment',['.studio-map-header h2','.studio-map-header p','.studio-node-label b','.studio-node-count small','.studio-inspector-kicker','#studio-detail-title','#studio-evidence .primary','#workspace-recommendation h4','#workspace-recommendation p','#workspace-plan h4','#workspace-history p'])
        # Keyboard navigation focus decoration, not merely active styling.
        page.locator('nav .brand').focus();page.keyboard.press('Tab');expect(page.locator('#assessment-tab')).to_be_focused()
        first_focus=contrast('#assessment-tab');assert first_focus['focusVisible'] and 'none' not in first_focus['outline'],first_focus
        page.keyboard.press('Tab');expect(page.locator('#development-tab')).to_be_focused()
        focused=contrast('#development-tab');assert focused['focusVisible'] and 'none' not in focused['outline'],focused
        capture('keyboard-focus',['#development-tab'],focus=True)
        page.keyboard.press('Enter');expect(page.locator('#development-workspace .development-focus')).to_be_visible()
        capture('development',['.development-focus h2','.development-focus-copy p','.development-focus .primary','.development-filter h2','.development-filter p','.development-filter label','.development-filter select','.development-step-copy h3','.development-step-copy p','.dm-route .dm-evidence b','.dm-node','.development-map h2','.development-option-actions button'])
        # One real sample establishes non-empty plan/history while preserving neutral profile.
        page.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        page.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();page.get_by_role('radio',name='C',exact=True).check()
        capture('question',['.assessment-option span','.assessment-option:has(input:checked) span','.question-actions .primary','.question-actions .secondary','.question-sheet h2','table th','table td'])
        page.get_by_role('button',name='Podsumuj teraz').click();page.get_by_role('button',name='Zapisz tę próbę w historii').click()
        page.locator('[data-assign]:visible').first.click();expect(page.locator('#myplan .plan-card')).to_be_visible();expect(page.locator('#history-section details')).to_have_count(1)
        capture('plan',['.plan-card h3','.plan-card p','.plan-card b','.plan-card small','.plan-card .date','.plan-card input','.plan-card .primary','.plan-card .secondary','#plan-summary','#history-section h2','#history-section p','#history-section summary','#export-plan'])
        tab('map','#results .hero');capture('map',['#profile h2','#profile label','#profile select','#profile small','#results h2','#results .copy p','#results .primary','#results .secondary','.reason b','.reason','.badge','.meta'])
        tab('lab','#practice-focus');select_exercise('diagnosis-delay')
        if not page.locator('#practice-data-table').is_visible():page.locator('[data-practice-view="table"]').click()
        expect(page.locator('#practice-data-table tbody tr')).to_have_count(3)
        capture('lab',['#practice-focus','.practice-context p','.practice-side-note','[data-practice-id]','.practice-data th','.practice-data td','.practice-variant-label','#practice-variant','.practice-option span','.practice-local-label'])
        body=ctx.request.get(url+'/api/practice/diagnosis-delay?variant=0').json();reference=ctx.request.post(url+'/api/practice/diagnosis-delay/check',data={'variant':0,'choice':0,'version':body['version']}).json();good=reference['correct_choice']
        page.locator('[data-practice-view="diagram"]').click();expect(page.locator('#practice-data-diagram')).to_be_visible()
        capture('lab-diagram',['.source-legend span','.source-row-name b','.source-track b','.practice-option span','#practice-variant','.practice-data-caption h3'])
        page.locator(f'input[name=practice-choice][value="{(good+1)%3}"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-feedback')).to_contain_text('Wróć do rozwiązania')
        capture('feedback-review',['.practice-result.review b','.practice-result.review p','.practice-correct-mark','#practice-repeat'],focus=True)
        page.locator('#practice-repeat').click();page.locator(f'input[name=practice-choice][value="{good}"]').check();page.locator('#practice-check').click();expect(page.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź')
        capture('feedback-correct',['.practice-result.correct b','.practice-result.correct p','.practice-correct-mark','#practice-repeat'],focus=True)
        page.locator('#practice-repeat').click();page.locator(f'input[name=practice-choice][value="{good}"]').check()
        path='**/api/practice/diagnosis-delay/check';page.route(path,lambda route:route.abort('failed'));page.locator('#practice-check').click();expect(page.locator('#practice-feedback')).to_contain_text('Nie udało się')
        capture('feedback-error',['#practice-feedback p','#practice-retry'],focus=True);page.unroute(path)
        if page.locator('#practice-retry').is_visible():page.locator('#practice-retry').click()
        tab('custom-tab','#custom-workspace');save=create('Pomiary kontrolne','precision','planning')
        # Dialog at its top, no screenshot of malicious fields or random data.
        page.locator('#custom-title').focus();page.locator('#custom-dialog').evaluate('(n)=>n.scrollTop=0')
        capture('custom-dialog',['#custom-dialog-title','#custom-title','#custom-description','#custom-success','#custom-skill','#custom-save','#custom-cancel','#custom-form label','#custom-form small'],dialog=True)
        save.click();expect(page.locator('.custom-task[data-category]')).to_have_count(1)
        save=create('Próba stanowiskowa','diagnosis',minutes=90,onsite=True);save.click();expect(page.locator('.custom-task[data-category]')).to_have_count(2)
        capture('custom',['.custom-summary-copy h2','.custom-summary-copy p','#custom-create','#custom-refresh','#custom-export','.custom-column-head h2','.custom-task h3','.custom-primary-skill','.custom-task-meta','.custom-category','.custom-eligible--yes','.custom-eligible--no','.custom-next','.custom-match-blockers li','.custom-evidence b','.custom-evidence small','.custom-why summary','.custom-task-details summary','.custom-card-actions select','.custom-delete','.custom-match-status'])
        row=page.locator('.custom-task[data-eligible=true]').first;row.locator('.custom-row-operations summary').first.click();row.locator('[data-custom-status]').select_option('planned');expect(page.locator('.custom-task[data-category]')).to_have_count(2);expect(page.locator('.custom-task[data-status=planned]')).to_have_count(1)
        capture('custom-planned',['.custom-column-planned h2','.custom-column-planned .custom-task h3','.custom-column-planned .custom-category','.custom-column-planned .custom-evidence small','.custom-eligible--no','.custom-delete'])
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        print(f'{w}px: {len(result)} actual views, selected/focus states, feedback correct/review/error, dialog, artwork and cards; no overflow/errors/foreign requests',flush=True)
    finally:ctx.close()
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,required=True);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path,required=True);parser.add_argument('--width',type=int,action='append',choices=[390,768,1440])
    args=parser.parse_args();repo=args.checkout.resolve();folder=args.screenshots.resolve();folder.mkdir(parents=True,exist_ok=True)
    report={}
    with serve(repo) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in (args.width or (390,768,1440)):report[w]=run_browser(browser,url,w,folder)
        finally:browser.close()
    (folder/'theme-report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
