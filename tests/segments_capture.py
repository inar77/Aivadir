"""Comparable user-visible before/after screenshots and rendered-word counts.
Only localhost, real API, real UI selections, entirely fictional samples/plan/board.
"""
import argparse,json,re,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from workspace_browser import serve

MEASURE = r'''() => {
 const result={};
 for(const [name,sel] of [['page','body'],['workspace','main'],['dialog','dialog[open]'],['development','#development-workspace'],['lab','#lab-workspace'],['map','.layout'],['plan','#myplan'],['history','#history-section'],['assessment','#assessment'],['custom','#custom-workspace'],['inspector','#custom-inspector']]){
  const root=document.querySelector(sel); if(!root || !root.checkVisibility({checkVisibilityCSS:true,checkOpacity:true})){result[name]=null;continue;}
  // Modal reading load counts active dialog separately; page is still visibly painted below backdrop.
  let all=0,fold=0;
  const walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  while(walk.nextNode()){const n=walk.currentNode,p=n.parentElement;if(!p||p.closest('script,style,[hidden],[aria-hidden=true],.sr-only')||!p.checkVisibility({checkVisibilityCSS:true,checkOpacity:true}))continue;
   if(p.closest('dialog:not([open])'))continue;
   for(const m of n.data.matchAll(/[\p{L}\p{N}]+(?:[-’'][\p{L}\p{N}]+)*/gu)){
    const r=document.createRange();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);const rects=[...r.getClientRects()].filter(a=>a.width>0&&a.height>0);
    if(!rects.length || rects.every(a=>a.width<=1||a.height<=1))continue;
    all++;if(rects.some(a=>a.top>=0&&a.bottom<=innerHeight+1&&a.left>=0&&a.right<=innerWidth+1))fold++;
   }
  } result[name]={all,fold};
 }
 return result;
}'''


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
AUDIT_JS=r'''()=>{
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
        }'''.replace('__SAMPLE__',SAMPLE_JS)

def run_browser(browser,url,w,folder):
    errors=[]; foreign=[]; bad=[]; posts=[]; result={}
    ctx=browser.new_context(viewport={'width':w,'height':900 if w==1440 else 844},device_scale_factor=1,locale='pl-PL',accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(12000)
    p.on('pageerror',lambda e: errors.append(str(e)));p.on('dialog',lambda dialog:dialog.accept())
    p.on('response', lambda r: bad.append((r.status,r.url)) if r.status>=400 else None)
    p.on('request',lambda r: foreign.append(r.url) if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
    p.on('request',lambda r:posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
    def capture(name,focus=None,dialog=False):
        if not dialog:p.locator('#heading').click()
        p.mouse.move(0,0)
        if focus:p.locator(focus).evaluate('(n)=>n.scrollIntoView({block:"start"})')
        elif not dialog:p.evaluate('scrollTo(0,0)')
        p.wait_for_timeout(100)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,name)
        expect(p.locator('nav button.selected')).to_have_count(1);expect(p.locator('nav button.selected')).to_have_attribute('aria-current','page')
        result[name]={'words':p.evaluate(MEASURE),'height':p.evaluate('document.documentElement.scrollHeight'),'active':p.locator('nav button.selected').get_attribute('id'),'contrast_flags':p.evaluate(AUDIT_JS)}
        p.screenshot(path=str(folder/f'{w}-{name}.png'),full_page=False,animations='disabled');p.screenshot(path=str(folder/f'{w}-{name}-full.png'),full_page=True,animations='disabled')
    def tab(id,visible):
        p.locator('#'+id).click();expect(p.locator(visible)).to_be_visible();expect(p.locator('#'+id)).to_have_attribute('aria-current','page')
    def home():p.get_by_role('link',name='Aivadir, strona główna',exact=True).click();expect(p.locator('#workspace-dashboard')).to_be_visible()
    def export(button):
        with p.expect_download() as downloaded:button.click()
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.json';downloaded.value.save_as(f);return json.loads(f.read_text())
    def core():
        p.locator('#plan').click();return export(p.locator('#export-plan'))
    def board():
        p.locator('#custom-tab').click();expect(p.locator('#custom-workspace')).to_be_visible();return export(p.locator('#custom-export'))
    def create(title,skill,secondary='',minutes=25,status='available',onsite=False):
        p.locator('#custom-create').click();expect(p.locator('#custom-dialog')).to_be_visible()
        p.locator('#custom-title').fill(title);p.locator('#custom-description').fill('Porównaj trzy wyniki z dokumentacji przykładowego stanowiska i opisz rozbieżności.')
        p.locator('#custom-success').fill('Tabela zawiera trzy wiersze z poprawnymi jednostkami.')
        p.locator('#custom-skill').select_option(skill)
        if p.locator('.custom-editor-additional').count() and p.locator('.custom-editor-additional').get_attribute('open') is None: p.locator('.custom-editor-additional>summary').click()
        p.locator('#custom-secondary-1').select_option(secondary);p.locator('#custom-minutes').fill(str(minutes));p.locator('#custom-task-status').select_option(status);p.locator('#custom-onsite').set_checked(onsite)
        p.locator('#custom-save').click();expect(p.locator('#custom-dialog')).to_be_hidden()
    try:
        p.goto(url,wait_until='networkidle');expect(p.locator('#studio-path')).to_have_attribute('data-focus-id',re.compile('.+'))
        capture('home-empty')
        tab('development-tab','.development-focus');expect(p.locator('#development-path .development-step')).to_have_count(3);capture('development-empty')
        if p.locator('[data-development-stage="2"]').count():p.locator('[data-development-stage="2"]').click();capture('development-empty-stage2')
        home();p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru').click();expect(p.locator('#assessment [data-focus]')).to_be_visible()
        capture('assessment-question');p.get_by_role('radio',name='C',exact=True).check();capture('assessment-answer-selected')
        p.get_by_role('button',name='Podsumuj teraz').click();expect(p.locator('[data-action-save]')).to_be_visible();capture('assessment-report-1of20')
        # Add second incorrect actual sample; no import, no mutation on report viewing.
        home();p.locator('[data-studio-skill="diagnosis"]').click();p.locator('[data-studio-start="diagnosis"]').click();p.locator('[data-assessment=skip]').click()
        expect(p.locator('#assessment [data-focus]')).to_contain_text('Od którego etapu zaczniesz obserwację?');p.locator('#assessment input[name=answer][value="1"]').check();p.get_by_role('button',name='Podsumuj teraz').click()
        expect(p.locator('[data-action-save]')).to_be_visible();capture('assessment-report-mixed')
        # Review is a genuine disclosure, then close; do not score or save via opening.
        review=p.locator('.assessment-review > summary')
        if review.is_visible():
            review.click();capture('assessment-review',focus='.assessment-review')
            explanation=p.locator('.assessment-review-explanation summary').first
            if explanation.is_visible():explanation.click();capture('assessment-review-explanation',focus='.assessment-review');explanation.click()
            review.click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click();p.locator('[data-assign]:visible').first.click();expect(p.locator('#myplan .plan-card')).to_have_count(1)
        personal=core();assert len(personal['history']['attempts'])==1 and len(personal['entries'])==1
        assert sum(k['attempted'] for k in personal['history']['attempts'][0]['skills'])==2
        assert sum(k['correct'] for k in personal['history']['attempts'][0]['skills'])==1
        expect(p.locator('#plan-summary')).to_contain_text('Ukończono 0 z 1');capture('plan-populated')
        hist=p.locator('#history-section details summary').first;hist.click();capture('history-open',focus='#history-section')
        hist.click();assert core()==personal
        tab('development-tab','.development-focus');expect(p.locator('#development-path .development-step')).to_have_count(3);capture('development-mixed')
        if p.locator('[data-development-stage="2"]').count():p.locator('[data-development-stage="2"]').click();capture('development-mixed-stage2');p.locator('[data-development-stage="3"]').click();capture('development-mixed-stage3')
        assert core()==personal
        tab('map','#results');expect(p.locator('[data-explain]:visible').first).to_be_visible();capture('map-personal')
        rows=p.locator('[data-map-choice]')
        if rows.count():
            first=rows.first.get_attribute('data-map-choice');native=p.locator('#map-choice')
            if native.is_visible():native.select_option(first)
            else:rows.first.click()
            expect(p.locator(f'[data-test="{first}"]')).to_be_visible();capture('map-first-offer')
        p.locator('[data-explain]:visible').first.click();expect(p.locator('#dialog')).to_be_visible();capture('map-explanation',dialog=True);p.locator('#close').click();assert core()==personal
        tab('lab','#practice-focus');select=p.locator('#practice-select')
        if select.is_visible():select.select_option('diagnosis-delay')
        else:p.locator('[data-practice-id="diagnosis-delay"]').click()
        expect(p.locator('#practice-data-table tbody tr')).to_have_count(3);capture('lab-default')
        if not p.locator('#practice-data-table').is_visible():p.locator('[data-practice-view="table"]').click()
        expect(p.locator('#practice-data-table')).to_be_visible();capture('lab-data')
        body=ctx.request.get(url+'/api/practice/diagnosis-delay?variant=0').json();reference=ctx.request.post(url+'/api/practice/diagnosis-delay/check',data={'variant':0,'choice':0,'version':body['version']}).json();good=reference['correct_choice']
        p.locator('[data-practice-view="diagram"]').click();expect(p.locator('#practice-data-diagram')).to_be_visible();capture('lab-diagram')
        p.locator(f'input[name=practice-choice][value="{(good+1)%3}"]').check();p.locator('#practice-check').click();expect(p.locator('#practice-feedback')).to_contain_text('Wróć do rozwiązania');capture('lab-feedback-review',focus='#practice-feedback')
        p.locator('#practice-repeat').click();p.locator(f'input[name=practice-choice][value="{good}"]').check();p.locator('#practice-check').click();expect(p.locator('#practice-feedback')).to_contain_text('Trafna odpowiedź');capture('lab-feedback-correct',focus='#practice-feedback');assert core()==personal
        tab('custom-tab','#custom-workspace');capture('custom-empty')
        create('Pomiary kontrolne','precision','planning',25,'planned');create('Próba stanowiskowa','diagnosis',minutes=90,onsite=True);create('Instrukcja zmiany','handover',minutes=20,status='done')
        expect(p.locator('.custom-task[data-category]')).to_have_count(3);own=export(p.locator('#custom-export'));capture('custom-populated')
        target=next(t for t in own['tasks'] if t['title']=='Pomiary kontrolne');p.locator(f'[data-custom-select="{target["id"]}"]').click();expect(p.locator('#custom-inspector-title')).to_have_text(target['title']);capture('custom-inspector',focus='#custom-inspector' if w<1440 else None)
        p.locator('#custom-create').click();expect(p.locator('#custom-dialog')).to_be_visible();capture('custom-dialog',dialog=True);p.locator('#custom-cancel').click();assert board()==own;assert core()==personal
        home();expect(p.locator('#workspace-plan')).to_have_attribute('data-total','1');expect(p.locator('#workspace-history')).to_have_attribute('data-count','1');expect(p.locator('#workspace-own')).to_have_attribute('data-planned','1');capture('home-populated')
        assert not errors,errors;assert not foreign,foreign;assert not bad,bad
        assert all('history' not in body for _,body in posts if isinstance(body,dict))
        (folder/f'{w}-measure.json').write_text(json.dumps(result,indent=2,ensure_ascii=False));print(f'{w}: {len(result)} actual views; synthetic data; no unexpected network/errors/overflow',flush=True)
    finally:ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,required=True);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path,required=True);parser.add_argument('--width',type=int,action='append',choices=[390,768,1440])
    a=parser.parse_args();a.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(a.checkout.resolve()) as url,sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=a.chromium or None)
        try:
            for w in a.width or (1440,768,390):run_browser(b,url,w,a.screenshots)
        finally:b.close()
