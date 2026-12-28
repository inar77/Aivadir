"""Opt-in real-clock E2E: held HTTP headers/body, abort, retry and double click.

No external host or mocked scoring. A stdlib local proxy lets a real FastAPI
response finish upstream, then deliberately pauses delivery to the browser.
By default verify the repaired app, including partial JSON body; use
--baseline-mode --headers-only to reproduce the original bug.
"""
import argparse,json,sys,time,http.client,threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from practice_browser import serve
from test_casebook import ANSWERS

def short(p,url):
 p.goto(url,wait_until='load');p.locator('#lab').click();expect(p.locator('#practice-choices')).to_be_visible()

def teczki(p,url):
 short(p,url);p.locator('[data-cbk-enter]').click();expect(p.locator('.cbk-foot')).to_contain_text('edycja 3')

def short_choice(p):
 p.locator('input[name=practice-choice][value="0"]').check()

def casebook_choice(p,v=0):
 want,nums,note=ANSWERS['weigh'][v];p.locator(f'input[name=cbk-record][value="{want}"]').check();p.locator('[data-cbk-next]').click();p.locator('#cbk-number').fill(str(nums['abc'.index(want)]));p.locator('#cbk-number').press('Enter');p.locator(f'input[name=cbk-decision][value="{note}"]').check();return want,nums['abc'.index(want)],note

class DelayedResponse:
 def __init__(self,body_only=False):self.ready=threading.Event();self.release=threading.Event();self.count=0;self.body_only=body_only

@contextmanager
def held_proxy(upstream):
 endpoint=urlparse(upstream);holds={};lock=threading.Lock()
 class Handler(BaseHTTPRequestHandler):
  protocol_version='HTTP/1.1'
  def log_message(self,*_):pass
  def forward(self):
   # All payloads in this test are synthetic. Proxy only this local app; no internet.
   conn=http.client.HTTPConnection(endpoint.hostname,endpoint.port,timeout=10)
   body=self.rfile.read(int(self.headers.get('Content-Length',0)))
   headers={k:v for k,v in self.headers.items() if k.lower() not in ('host','connection','x-audit-slot','content-length','transfer-encoding')}
   try:
    conn.request(self.command,self.path,body=body if self.command=='POST' else None,headers=headers)
    response=conn.getresponse();data=response.read();status=response.status;received=response.getheaders()
   finally:conn.close()
   # Hold actual backend response bytes before headers or partially through
   # the JSON body. Each page has
   # its own fault slot. No request interception or mock data in the browser.
   with lock:
    blocker=holds.get((self.headers.get('X-Audit-Slot'),self.path))
    if blocker:blocker.count+=1;blocker.ready.set()
   if blocker and not blocker.body_only:blocker.release.wait(timeout=45)
   try:
    self.send_response(status)
    for key,value in received:
     if key.lower() not in ('connection','content-length','transfer-encoding','date','server'):self.send_header(key,value)
    self.send_header('Content-Length',str(len(data)));self.end_headers()
    if blocker and blocker.body_only:
     split=max(1,len(data)//2);self.wfile.write(data[:split]);self.wfile.flush();blocker.release.wait(timeout=45);self.wfile.write(data[split:])
    else:self.wfile.write(data)
   except (BrokenPipeError,ConnectionResetError):pass
  do_GET=do_POST=forward
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:yield f'http://127.0.0.1:{server.server_port}',holds,lock
 finally:
  with lock:
   for blocker in holds.values():blocker.release.set()
  server.shutdown();server.server_close()

def hold(slot,pattern,proxy,body_only=False):
 _,holds,lock=proxy;b=DelayedResponse(body_only);path=pattern.removeprefix('**');
 with lock:holds[(slot,path)]=b
 return b

def release(slot,pattern,blocker,proxy):
 _,holds,lock=proxy
 with lock:holds.pop((slot,pattern.removeprefix('**')),None)
 blocker.release.set()

def click2(p,button):
 # Browser dispatch of genuine click events (including native disabled state),
 # not calls to hidden application handlers.
 node=p.locator(button);node.evaluate('(b)=>{b.click();b.click();}')

def wait_for_route(p,blocker):
 end=time.monotonic()+5
 while not blocker.ready.is_set() and time.monotonic()<end:p.wait_for_timeout(20)
 assert blocker.count==1,blocker.count

def measure_start(p):
 p.evaluate("""() => {
   const start=performance.now();window._deadlineObservation={start,seen:null};
   const observer=new MutationObserver(()=>{if(document.querySelector('#lab-workspace')?.textContent.includes('15 s')){window._deadlineObservation.seen=performance.now();observer.disconnect();}});
   observer.observe(document.querySelector('#lab-workspace'),{childList:true,subtree:true,characterData:true,attributes:true});
 }""")
 return time.monotonic()

def faults(browser,url,width,patched,proxy,body_only=False,shots=None):
 contexts=[];browser_contexts=[]
 faults={};errors=[]
 try:
  for name in (('short_post','casebook_post') if body_only else ('short_catalog','short_detail','short_post','casebook_detail','casebook_post')):
   ctx=browser.new_context(viewport={'width':width,'height':844 if width==390 else 910},locale='pl-PL');browser_contexts.append(ctx);p=ctx.new_page();p.set_extra_http_headers({'X-Audit-Slot':name});p.set_default_timeout(20_000);p.on('pageerror',lambda e:errors.append(str(e)));calls=[];received=[];p.on('request',lambda r,calls=calls:calls.append((r.method,r.url,r.post_data_json if r.method=='POST' else None)));p.on('response',lambda r,received=received:received.append((r.status,r.url)));p.goto(url)
   if name=='short_catalog':
    route='**/api/practice?edition=2';held=hold(name,route,proxy,body_only);start=measure_start(p);p.locator('#lab').click();expect(p.locator('.practice-loading')).to_be_visible();state='.practice-loading';retry='#practice-retry';recover='#practice-choices';choice=None
   elif name=='short_detail':
    short(p,url);route='**/api/practice/diagnosis-delay?variant=1&edition=2';held=hold(name,route,proxy,body_only);start=measure_start(p);p.locator('#practice-variant').select_option('1');state='.practice-task-status';retry='#practice-retry';recover='#practice-choices';choice=None
   elif name=='short_post':
    short(p,url);short_choice(p);route='**/api/practice/diagnosis-delay/check?edition=2&review=1';held=hold(name,route,proxy,body_only);start=measure_start(p);click2(p,'#practice-check');state='#practice-feedback';retry='#practice-retry';recover='.practice-visual-review';choice=0
    expect(p.locator('#practice-check')).to_be_disabled();expect(p.locator('input[name=practice-choice][value="0"]')).to_be_checked()
   elif name=='casebook_detail':
    teczki(p,url);route='**/api/casebook/weigh?variant=1&edition=3';held=hold(name,route,proxy,body_only);start=measure_start(p);p.locator('[data-cbk-variant]').select_option('1');state='.cbk-frame [role=status]';retry='.cbk-frame .secondary';recover='.cbk-foot';choice=None
   else:
    teczki(p,url);choice=casebook_choice(p);route='**/api/casebook/weigh/check?edition=3';held=hold(name,route,proxy,body_only);start=measure_start(p);click2(p,'[data-cbk-next]');state='[data-cbk-next]';retry='[data-cbk-next]';recover='.cbk-result-title'
    expect(p.locator('[data-cbk-next]')).to_be_disabled()
   wait_for_route(p,held);contexts.append((name,p,start,calls,received,route,held,state,retry,recover,choice))
  # All five requests are stalled concurrently: >15 sec real time, not mocked clocks.
  for (name,p,start,calls,received,route,held,state,retry,recover,choice) in contexts:
   if patched:
    target=p.locator(retry);expect(target).to_be_enabled(timeout=18_000) if name=='casebook_post' else expect(target).to_be_visible(timeout=18_000)
    observed=p.evaluate('()=>{const v=window._deadlineObservation;return v?.seen===null?null:(v.seen-v.start)/1000;}');assert observed is not None and 14.5<=observed<19.5,(name,observed)
    if body_only:assert (200,url+route.removeprefix('**')) in received,(name,received)
    if name=='short_post':
     expect(p.locator('#practice-check')).to_be_enabled();expect(p.locator('input[name=practice-choice][value="0"]')).to_be_checked();expect(p.locator('#practice-text-only')).to_be_visible();expect(p.locator('#practice-feedback')).to_contain_text('15 s')
    if name=='casebook_post':
     expect(p.locator('input[name=cbk-decision]:checked')).to_have_value(choice[2]);expect(p.locator('.cbk-msg')).to_contain_text('15 s');p.locator('[data-cbk-prev]').click();expect(p.locator('#cbk-number')).to_have_value(str(choice[1]));p.locator('[data-cbk-prev]').click();expect(p.locator('input[name=cbk-record]:checked')).to_have_value(choice[0]);p.locator('[data-cbk-next]').click();p.locator('[data-cbk-next]').click();expect(p.locator('input[name=cbk-decision]:checked')).to_have_value(choice[2]);expect(p.locator('[data-cbk-next]')).to_be_enabled()
    if shots and name.endswith('_post'):p.screenshot(path=str(shots/(f'{width}-{name}-'+('body' if body_only else 'headers')+'.png')),full_page=True,animations='disabled')
    if name=='short_catalog':expect(p.locator('.practice-error')).to_contain_text('15 s')
    if name=='short_detail':expect(p.locator('.practice-task-status')).to_contain_text('15 s')
    if name=='casebook_detail':expect(p.locator('.cbk-frame [role=alert]')).to_contain_text('15 s')
    participants=[(m,u,b) for m,u,b in calls if '/check' in u];assert len(participants)==(1 if name.endswith('_post') else 0),(name,participants)
    release(name,route,held,proxy);target.click();expect(p.locator(recover)).to_be_visible();
    if name.endswith('_post'):
     after=[(u,b) for m,u,b in calls if '/check' in u];assert len(after)==2 and after[0]==after[1],(name,after)
    if name=='short_detail':expect(p.locator('#practice-variant')).to_have_value('1')
    if name=='casebook_detail':expect(p.locator('[data-cbk-variant]')).to_have_value('1')
    faults[name]={'deadline_observed_s':round(observed,2),'explicit_retry':True,'one_request_per_submission':True,'responses_preserved':True,'partial_body_headers_received':body_only}
   else:
    p.wait_for_timeout(max(1,round((16.5-(time.monotonic()-start))*1000)))
    expect(p.locator(state)).to_be_visible();
    if name.endswith('_post'):
     expect(p.locator('#practice-check' if name=='short_post' else '[data-cbk-next]')).to_be_disabled();expect(p.locator(state)).to_contain_text('Sprawdzam');assert len([1 for _,u,_ in calls if '/check' in u])==1
    else:expect(p.locator(state)).to_contain_text('Wczytuję')
    if name!='casebook_post':expect(p.locator(retry)).to_have_count(0)
    faults[name]={'pending_s':round(time.monotonic()-start,2),'retry_not_available':True};release(name,route,held,proxy)
  assert not errors,errors
  print(width,'PATCHED' if patched else 'BASELINE',faults,flush=True);return faults
 finally:
  for ctx in browser_contexts:ctx.close()

def late(browser,url,width,proxy):
 ctx=browser.new_context(viewport={'width':width,'height':844 if width==390 else 910},locale='pl-PL');p=ctx.new_page();slot='late';p.set_extra_http_headers({'X-Audit-Slot':slot});p.set_default_timeout(10_000);errors=[];p.on('pageerror',lambda e:errors.append(str(e)));calls=[];p.on('request',lambda r:calls.append((r.method,r.url)))
 try:
  short(p,url);pattern='**/api/practice/diagnosis-delay?variant=1&edition=2';held=hold(slot,pattern,proxy);p.locator('#practice-variant').select_option('1');wait_for_route(p,held);p.locator('#practice-variant').select_option('2');expect(p.locator('#practice-choices')).to_be_visible();release(slot,pattern,held,proxy);p.wait_for_timeout(300);expect(p.locator('#practice-variant')).to_have_value('2');expect(p.locator('#practice-feedback')).to_be_empty()
  expected=ctx.request.get(url+'/api/practice/diagnosis-delay?edition=2&variant=2').json();assert p.locator('.lab-choice-text').all_inner_texts()==expected['choices']
  pattern='**/api/practice/diagnosis-delay/check?edition=2&review=1';held=hold(slot,pattern,proxy);short_choice(p);click2(p,'#practice-check');wait_for_route(p,held);p.locator('#practice-variant').select_option('1');expect(p.locator('#practice-choices')).to_be_visible();release(slot,pattern,held,proxy);p.wait_for_timeout(300);expect(p.locator('#practice-variant')).to_have_value('1');expect(p.locator('#practice-feedback')).to_be_empty();expect(p.locator('.practice-visual-review')).to_have_count(0);assert len([1 for m,u in calls if m=='POST' and '/api/practice/' in u])==1
  p.locator('[data-cbk-enter]').click();expect(p.locator('.cbk-foot')).to_contain_text('edycja 3');pattern='**/api/casebook/weigh?variant=1&edition=3';held=hold(slot,pattern,proxy);p.locator('[data-cbk-variant]').select_option('1');wait_for_route(p,held);p.locator('[data-cbk-classic]').click();expect(p.locator('#practice-choices')).to_be_visible();release(slot,pattern,held,proxy);p.wait_for_timeout(300);expect(p.locator('.cbk-frame')).to_have_count(0)
  p.locator('[data-cbk-enter]').click();expect(p.locator('.cbk-foot')).to_contain_text('edycja 3');casebook_choice(p);pattern='**/api/casebook/weigh/check?edition=3';held=hold(slot,pattern,proxy);click2(p,'[data-cbk-next]');wait_for_route(p,held);p.locator('[data-cbk-variant]').select_option('2');expect(p.locator('.cbk-foot')).to_contain_text('edycja 3');release(slot,pattern,held,proxy);p.wait_for_timeout(300);expect(p.locator('[data-cbk-variant]')).to_have_value('2');expect(p.locator('.cbk-result-title')).to_have_count(0);expect(p.locator('input[name=cbk-record]:checked')).to_have_count(0);assert len([1 for m,u in calls if m=='POST' and '/api/casebook/' in u])==1
  assert not errors,errors;print(width,'PASS stale GET/POST × both modes, double click exactly one submission',flush=True)
 finally:ctx.close()

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--chromium',help='Własna ścieżka; domyślnie Chromium zainstalowany przez Playwright.');ap.add_argument('--baseline-mode',action='store_true',help='Odtwórz historyczny brak deadline, tylko w starym checkout.');ap.add_argument('--width',type=int,choices=(390,1440));mode=ap.add_mutually_exclusive_group();mode.add_argument('--body-only',action='store_true');mode.add_argument('--headers-only',action='store_true');ap.add_argument('--out',type=Path);ap.add_argument('--shots',type=Path);a=ap.parse_args();out={};started=time.monotonic()
 if a.shots:a.shots.mkdir(parents=True,exist_ok=True)
 with serve(ROOT) as upstream,held_proxy(upstream) as proxy,sync_playwright() as pw:
  url=proxy[0];b=pw.chromium.launch(headless=True,executable_path=a.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
  try:
   for width in ((a.width,) if a.width else (390,1440)):
    out[width]={}
    if not a.body_only:
     late(b,url,width,proxy);out[width]['headers']=faults(b,url,width,not a.baseline_mode,proxy,False,a.shots)
    if not a.headers_only:
     out[width]['body']=faults(b,url,width,not a.baseline_mode,proxy,True,a.shots)
    if a.out:a.out.write_text(json.dumps(out,indent=2))
  finally:b.close()
 print(f'Completed in {time.monotonic()-started:.1f} real seconds',flush=True)
