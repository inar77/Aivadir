"""Actual Chromium HTML printing, only fictional marker data; no generated or fabricated render."""
from pathlib import Path
import argparse,sys,re,json,subprocess
from urllib.parse import urlsplit
from datetime import date,timedelta
sys.path.insert(0,str(Path.cwd()/'tests'))
from playwright.sync_api import sync_playwright,expect
from journal_browser import exported,perform,draft
from progress_browser import record,EARLIER,LATER,BANK,METHOD
from browser_flow import local_server
from privacy_journey_browser import http,CP
from pypdf import PdfReader

MARK='PRYWATNAETYKIETA_SOWA_901'
CUSTOM='OSOBNEZADANIE_KLON_903'
RAW='wycofana_odpowiedz_prywatna'
def pdf_text(file):
    reader=PdfReader(file)
    return [p.extract_text() or '' for p in reader.pages]
def private_markers_absent(file,markers):
    reader=PdfReader(file)
    text=' '.join(page.extract_text() or '' for page in reader.pages)
    # Inspect actual metadata, outlines, annotation text, attachments, tagged
    # objects and decoded streams in addition to the painted/extracted PDF text.
    from pypdf.generic import IndirectObject,StreamObject
    values=[text,str(reader.metadata),str(reader.outline),str(reader.attachments)]
    data=[file.read_bytes()]
    for generation,entries in reader.xref.items():
        for number in entries:
            if not number:continue
            obj=reader.get_object(IndirectObject(number,generation,reader))
            if isinstance(obj,StreamObject):data.append(obj.get_data())
            values.append(str(obj))
    for marker in markers:
        assert all(marker not in v for v in values),('metadata or decoded object marker',marker)
        assert all(marker.encode(encoding) not in v for encoding in ['utf-8','utf-16-be','utf-16-le'] for v in data),('PDF byte/stream marker',marker)

def normal(s):return re.sub(r'\s+',' ',s).strip()
def run(browser,base,width,mode,out):
    ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True,locale='pl-PL')
    p=ctx.new_page();p.set_default_timeout(10000);errors=[];posted=[];foreign=[]
    p.on('dialog',lambda d:d.accept())
    p.on('pageerror',lambda e:errors.append(str(e)))
    def observe(r):
        loc=urlsplit(r.url)
        if loc.scheme.startswith('http') and loc.netloc!=urlsplit(base).netloc:foreign.append(r.url)
        if r.method=='POST':posted.append((loc.path,r.post_data_json))
    p.on('request',observe)
    l=p.locator
    def print_pdf(tag):
        f=out/f'{mode}-{width}-{tag}.pdf'
        # Actual Chromium page to PDF, using print media (not a screenshot or separate generated report).
        p.emulate_media(media='print');p.pdf(path=str(f),format='A4',prefer_css_page_size=True,print_background=True)
        p.emulate_media(media='screen');return f,pdf_text(f)
    try:
        p.goto(base,wait_until='networkidle');l('#plan').click();zero=exported(p)
        f,empty=print_pdf('empty');print(width,mode,'clean empty',len(empty),normal(' '.join(empty))[:180],flush=True)
        assert not zero['entries'] and not zero['history']['attempts']
        if mode=='after':
            assert len(empty)==1 and 'Plan jest pusty' in normal(' '.join(empty))
            private_markers_absent(f,[MARK,CUSTOM,RAW])
        # A *real* user-owned custom board and journal. The plan PDF may not include either historical notes or separate tasks.
        l('#custom-tab').click();l('#custom-create').click()
        l('#custom-title').fill(CUSTOM);l('#custom-description').fill('Prywatny osobny tekst ćwiczenia.');l('#custom-success').fill('Osobne prywatne kryterium.')
        l('#custom-skill').select_option('precision');http(p,CP,l('#custom-save').click)
        l('#plan').click()
        archive=zero
        a,b=record(1,EARLIER),record(2,LATER)
        for row in a['skills']:row['label']=MARK+' '+row['id']
        archive['history']['attempts']=[a,b]
        archive['detached_drafts']=[draft('retired1','retired2',{'behavior':{},'samples':{RAW:1}},None)]
        # Marker history and unrelated board must remain in their files/UI, but not in printed paper.
        perform(p,archive)
        l('.pm-history-row').last.locator('summary').click()
        expect(p.get_by_text(MARK+' diagnosis',exact=True)).to_be_visible()
        n=len(posted);f,with_history=print_pdf('empty-history');assert len(posted)==n
        hit=MARK in '\n'.join(with_history)
        print(width,mode,'empty with journal pages',len(with_history),'history marker',hit,flush=True)
        if mode=='before':assert hit
        else:
            assert not hit and 'plan jest pusty' in ' '.join(with_history).lower()
            assert 'Historia prób' not in ' '.join(with_history)
            private_markers_absent(f,[MARK,CUSTOM,RAW,a['attempt_id'],b['attempt_id'],'retired1','retired2'])
        tasks=ctx.request.get(base+'/api/catalog').json()['tasks']
        ids=list(tasks);assert len(ids)==8
        now=date.today()
        entries={id:{'done':i%4==1,'due':(now+timedelta(days=(i%3)-1)).isoformat() if i%4!=3 else None,'duty':i%2==0} for i,id in enumerate(ids)}
        sizes=(1,3,8) if mode=='before' else tuple(range(1,9))
        for count in sizes:
            archive['entries']={i:entries[i] for i in ids[:count]}
            perform(p,archive)
            expect(l('#print')).to_be_visible()
            # Printing must not depend on selected row or hidden date filter.
            if count>1:
                l('[data-plan-period=done]').click()
            l('.pm-history-row').last.locator('summary').click()
            n=len(posted)
            f,pages=print_pdf(str(count))
            all_text=normal(' '.join(pages));hit=MARK in all_text
            assert len(posted)==n
            names=[tasks[i]['duty' if entries[i]['duty'] else 'title'] for i in ids[:count]]
            assert all(normal(name) in all_text for name in names),[n for n in names if normal(n) not in all_text]
            assert CUSTOM not in all_text and RAW not in all_text
            print(width,mode,count,'tasks',len(pages),'pages; historical marker',hit,'history heading','Historia prób' in all_text,flush=True)
            if mode=='after':
                assert not hit and 'Historia prób' not in all_text
                private_markers_absent(f,[MARK,CUSTOM,RAW,a['attempt_id'],b['attempt_id'],'retired1','retired2','work-samples.v2','evidence.v2'])
                assert not any(t in all_text for t in ['Własne zadania','Pobierz plik','Wczytaj plik','Rozplanuj tydzień','Zestaw prób','Profil','Archiwalny opis','Samoopis','Niewznowione szkice','Późniejszy zapis','Podsumowanie odpowiedzi'])
                for i in ids[:count]:
                    t=tasks[i];assert normal(t['success']) in all_text
                assert 'Osobisty plan rozwoju' in all_text
                assert len(pages)==1 if count<=2 else len(pages)>=1
                assert all(len(normal(txt))>60 for txt in pages),'Blank/sliver page'
                for nm in names:assert all_text.count(normal(nm))==1,(nm,all_text.count(normal(nm)))
                assert 'Termin' in all_text and 'Kryterium wykonania' in all_text
                # Every item is a complete reading band; no title and matching criterion split between pages.
                for i,name in zip(ids[:count],names):
                    page=next(txt for txt in pages if normal(name) in normal(txt));assert normal(tasks[i]['success']) in normal(page)
        if mode=='after':
            # Exercise user entry point without opening the real native print dialog: actual PDF was already printed above.
            p.wait_for_load_state('networkidle')
            p.evaluate('()=>{window.__printInvocations=0;window.print=()=>window.__printInvocations++;}')
            n=len(posted);l('#print').click();assert (p.evaluate('window.__printInvocations'),len(posted)-n)==(1,0),(p.evaluate('window.__printInvocations'),posted[n:])
            final=exported(p);assert final['entries']==archive['entries'] and final['history']==archive['history'] and final['detached_drafts']==archive['detached_drafts']
            # Native Ctrl+P/Chromium print-media outside the one explicit printable
            # view must not reveal a hidden plan or unrelated user's own text.
            for tab,tag in [('#custom-tab','custom'),('#development-tab','development'),('#assessment-tab','assessment'),('#map','map'),('#lab','lab')]:
                l(tab).click();p.wait_for_load_state('networkidle');n=len(posted)
                f,other=print_pdf('outside-'+tag);t=normal(' '.join(other))
                assert len(other)==1 and 'Otwórz Mój plan' in t and 'Osobisty plan rozwoju' not in t,tag
                private_markers_absent(f,[MARK,CUSTOM,RAW,a['attempt_id'],b['attempt_id'],'retired1','retired2']+names)
                assert len(posted)==n
            l('#plan').click();assert exported(p)['entries']==archive['entries']
            # Deliberately delay a confirmed restore with a real server response.
            # Native print must not silently print the previous commitments in this interval.
            held=[]
            def intercept(route):held.append((route,route.fetch()))
            p.route('**/api/plan/restore-v3',intercept)
            changed=json.loads(json.dumps(archive));changed['entries']={}
            from journal_browser import select_file
            from privacy_journey_browser import until
            select_file(p,changed);until(p,lambda:len(held)==1)
            expect(l('#print')).to_be_disabled()
            post_n=len(posted);f,mid=print_pdf('pending-import')
            assert len(posted)==post_n and 'Trwa wczytywanie planu' in normal(' '.join(mid))
            private_markers_absent(f,[MARK,CUSTOM,RAW]+names)
            route,reply=held.pop();route.fulfill(response=reply);p.unroute('**/api/plan/restore-v3',intercept)
            expect(l('#print')).to_have_count(0);assert exported(p)['entries']=={}
            f,after=print_pdf('after-import');assert 'Plan jest pusty' in normal(' '.join(after))
            private_markers_absent(f,[MARK,CUSTOM,RAW]+names)
            print(width,mode,'explicit print count 1 (no POST); five other real view PDFs neutral; confirmed pending import no stale paper; decoded PDF privacy verified',flush=True)
        assert not errors and not foreign and not ctx.cookies()
    finally:ctx.close()
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--mode',choices=['before','after'],default='after');args.add_argument('--chromium');args.add_argument('--width',type=int,nargs='+',default=[390,1440]);args.add_argument('--evidence',type=Path,default=Path('/tmp/aivadir-plan-print'));opts=args.parse_args();opts.evidence.mkdir(exist_ok=True,parents=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=opts.chromium,args=['--no-sandbox'])
        try:
            for w in opts.width:run(browser,base,w,opts.mode,opts.evidence)
        finally:browser.close()
