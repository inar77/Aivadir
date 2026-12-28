"""Browser and Python edge regressions, synthetic data; --before shows defects."""
from argparse import ArgumentParser
from contextlib import contextmanager
from copy import deepcopy
import json,sys,threading,time
from pathlib import Path
from urllib.parse import urlsplit
from unittest.mock import patch
import subprocess
import uvicorn
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from main import app
from journal_v3 import parse_local_journal
sys.path.insert(0,str(ROOT/'tests'))
from progress_browser import record,EARLIER,LATER,public_import,public_export,pick
from study_week_browser import set_day

@contextmanager
def live():
 s=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,log_level='error',access_log=False));t=threading.Thread(target=s.run,daemon=True);t.start()
 try:
  for _ in range(500):
   if s.started: break
   time.sleep(.01)
  assert s.started;yield 'http://127.0.0.1:'+str(s.servers[0].sockets[0].getsockname()[1])
 finally:
  s.should_exit=True;t.join(timeout=3)


def file_input(page,selector,data):
 if not isinstance(data,str):data=json.dumps(data,ensure_ascii=False)
 page.locator(selector).set_input_files({'name':'synthetic.json','mimeType':'application/json','buffer':data.encode()})


def export_board(page):
 with page.expect_download() as downloaded:page.locator('#custom-export').click()
 return json.loads(Path(downloaded.value.path()).read_text())


def synthetic_task(title,status='done'):
 return {'id':'00000000-0000-4000-8000-000000000001','title':title,'description':'Próbka danych','success':'Wyjaśnij wynik.',
         'skill_id':'diagnosis','secondary_skill_ids':[],'sector':'all','minutes':30,'onsite':False,'topics':[],'status':status}


def new_page(browser,url):
 ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True)
 p=ctx.new_page();p.set_default_timeout(6500);events=[];dialogs=[];errors=[]
 p.on('request',lambda r:events.append((urlsplit(r.url).path,r.post_data_json)) if r.method=='POST' else None)
 p.on('dialog',lambda d:(dialogs.append(d.message),d.accept()))
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(url,wait_until='networkidle')
 return ctx,p,events,dialogs,errors


def check_plan(browser,url,before):
 ctx,p,events,dialogs,errors=new_page(browser,url)
 try:
  p.locator('#plan').click();valid=public_export(p)
  valid['entries']={'line':{'done':False,'duty':False,'due':'2027-01-01'}}
  valid['assessment_draft']={'encoding':'choice-index.v1','bank_version':'work-samples.v2','method_version':'evidence.v2',
        'answers':{'behavior':{'diagnosis':0},'samples':{'cycle':1}},'saved_snapshot_id':None}
  public_import(p,valid);saved=public_export(p);assert saved['assessment_draft']['answers']['behavior']=={'diagnosis':0}
  bad=deepcopy(valid);bad['entries']={'solar':{'done':False,'duty':False,'due':'2028-01-01'}};del bad['assessment_draft']['answers']['behavior']
  try:parse_local_journal(json.dumps(bad));raise AssertionError('Python must reject truncated v3 draft')
  except ValueError:pass
  n=sum(path=='/api/plan/restore-v3' for path,_ in events)
  if before:
   public_import(p,bad);got=public_export(p)
   assert got['entries']==bad['entries'] and got['assessment_draft']['answers']['behavior']=={}
   assert sum(path=='/api/plan/restore-v3' for path,_ in events)==n+1
   print('BEFORE plan: Python rejects, browser normalized missing map and replaced valid state; one restore request')
  else:
   file_input(p,'#import-file',bad);expect(p.locator('#notice')).to_contain_text('Nie udało się wczytać pliku.')
   assert public_export(p)==saved and sum(path=='/api/plan/restore-v3' for path,_ in events)==n
   print('AFTER plan: truncated v3 rejected, no restore HTTP, previous board and active draft unchanged')
  assert not errors,errors
 finally:ctx.close()


def check_custom(browser,url,before):
 ctx,p,events,dialogs,errors=new_page(browser,url)
 try:
  p.locator('#custom-tab').click();expect(p.locator('#custom-workspace')).to_be_visible()
  initial={'version':1,'tasks':[synthetic_task('Oryginalne zadanie','done')]}
  with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/custom/restore'):
   file_input(p,'#custom-import-file',initial)
  expect(p.locator('.custom-task')).to_have_count(1);saved=export_board(p);assert saved==initial
  malformed={'version':1,'tasks':[synthetic_task('Zastąpione zadanie','done')]}
  raw=json.dumps(malformed,ensure_ascii=False).replace('"status": "done"','"status": "done", "sta\\u0074us": "available"')
  assert raw!=json.dumps(malformed,ensure_ascii=False)
  n=sum(path=='/api/custom/restore' for path,_ in events);d=len(dialogs)
  if before:
   with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/custom/restore'):
    file_input(p,'#custom-import-file',raw)
   expect(p.locator('#custom-workspace')).to_contain_text('Zastąpione zadanie');got=export_board(p);assert got['tasks'][0]['status']=='available'
   assert sum(path=='/api/custom/restore' for path,_ in events)==n+1 and len(dialogs)>d
   print('BEFORE custom: escape-spelled duplicate status chosen last; consent/request and replacement occurred')
  else:
   file_input(p,'#custom-import-file',raw);expect(p.locator('#custom-operation-status')).to_contain_text('powtórzone pole')
   assert export_board(p)==saved and sum(path=='/api/custom/restore' for path,_ in events)==n and len(dialogs)==d
   print('AFTER custom: duplicate rejected before consent/HTTP, exact existing board retained')
  assert not errors,errors
 finally:ctx.close()


def check_progress(browser,url,before):
 ctx,p,events,dialogs,errors=new_page(browser,url)
 try:
  p.locator('#plan').click();archive=public_export(p)
  archive['history']['attempts']=[record(1,EARLIER),record(2,LATER)]
  public_import(p,archive);saved=public_export(p);pick(p,0,1)
  with patch('journal_seal._SEALED',False):
   with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/learning-progress') as response:
    p.locator('[data-progress-submit]').click()
   r=response.value;assert r.status==200
   allrows=r.json()['rows'];assert all(x['comparison']=='unsupported_version' and x['delta_correct'] is None and x['delta_attempted'] is None and x['next_step']['kind']=='sample' for x in allrows)
   if before:
    expect(p.locator('[data-progress]')).to_contain_text('Nie udało się potwierdzić danych porównania')
    expect(p.locator('[data-progress-result]')).to_have_count(0)
    print('BEFORE progress: correct fail-closed server report rejected by browser, no accessible result')
   else:
    expect(p.locator('[data-progress-result]')).to_be_visible();expect(p.locator('[data-progress]')).to_contain_text('Niepotwierdzona zgodność')
    for key in ('diagnosis','precision','planning','handover','systems'):
     p.locator(f'[data-progress-skill="{key}"]').click()
     detail=p.locator(f'[data-progress-detail="{key}"]');expect(detail.locator('.pg-unpaired')).to_be_visible()
     expect(detail.locator('.pg-plot')).to_have_count(0)
     expect(detail.locator('[data-progress-next]')).to_have_attribute('data-progress-next',key)
     detail.locator('summary').click();expect(detail.locator('dd')).to_have_count(2)
    print('AFTER progress: honest separate raw counts, no delta chart, no inferred practice/plan action in all 5 areas')
    # The new branch must not weaken validation. Mutate the *actual* valid
    # fail-closed response to exercise three independent dishonest shapes.
    raw=r.json()
    corrupt=[]
    a=deepcopy(raw);a['rows'][0]['delta_attempted']=1;corrupt.append(a)
    a=deepcopy(raw);a['rows'][0]['next_step']={'kind':'practice','id':'diagnosis-delay','action':'Przykład','success':'Przykład'};corrupt.append(a)
    a=deepcopy(raw);a['rows'][0]['comparison']='comparable';a['rows'][0]['delta_correct']=2;a['rows'][0]['delta_attempted']=0;corrupt.append(a)
    for wrong in corrupt:
     pick(p,0,1)
     def handler(route):
      route.fulfill(status=200,content_type='application/json',body=json.dumps(wrong))
     p.route('**/api/learning-progress',handler)
     p.locator('[data-progress-submit]').click()
     expect(p.locator('[data-progress]')).to_contain_text('Nie udało się potwierdzić danych porównania')
     expect(p.locator('[data-progress-result]')).to_have_count(0)
     p.unroute('**/api/learning-progress',handler)
    print('AFTER progress negative: forged delta, practice action, mixed seal statuses all rejected')
  assert public_export(p)==saved and not errors,errors
 finally:ctx.close()


def check_deadlines(browser,url,before):
 ctx,p,events,dialogs,errors=new_page(browser,url)
 try:
  p.locator('#plan').click();data=public_export(p)
  data['entries']={'line':{'done':False,'due':'2027-01-01'},'guide':{'done':False,'due':'2028-01-01'}}
  public_import(p,data);saved=public_export(p);p.locator('[data-week-open]').click()
  labels={id:p.locator(f'[data-week-task="{id}"]').locator('..').inner_text() for id in ('line','guide')}
  if before:
   assert 'do 1 sty' in labels['line'] and 'do 1 sty' in labels['guide'] and '2027' not in labels['line'] and '2028' not in labels['guide']
   print('BEFORE deadlines: two due dates a year apart have the identical visible day/month label')
  else:
   assert '2027' in labels['line'] and '2028' in labels['guide'];print('AFTER deadlines: dates explicitly contain the respective year')
  for id in ('line','guide'):p.locator(f'[data-week-task="{id}"]').check()
  p.locator('[data-week-continue]').click();start=p.locator('[data-week-start]');start.fill('2026-12-28');start.press('Tab')
  expect(p.locator('[data-week-day]')).to_have_count(7)
  set_day(p,'2026-12-31',45);set_day(p,'2027-01-01',30);set_day(p,'2026-12-30',0)
  with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/study-week') as response:p.locator('[data-week-submit]').click()
  r=response.value;assert r.status==200
  result=r.json(); assert {t['id']:d['date'] for d in result['days'] for t in d['tasks']}=={'guide':'2026-12-31','line':'2027-01-01'}
  expect(p.locator('[data-week-result]')).to_be_visible();p.locator('[data-week-result-day="2027-01-01"]').click()
  if not before:expect(p.locator('[data-week-scheduled="line"]')).to_contain_text('2027')
  assert public_export(p)==saved and not errors,errors
  print('Both: week crossing year exact 45/30 placement, explicit zero day, plan byte-equivalent after view')
 finally:ctx.close()


def main():
 parser=ArgumentParser();parser.add_argument('--before',action='store_true');parser.add_argument('--chromium',default=None);args=parser.parse_args()
 with live() as url,sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
  try:
   for test in (check_plan,check_custom,check_progress,check_deadlines):test(browser,url,args.before)
  finally:browser.close()

if __name__=='__main__':main()
