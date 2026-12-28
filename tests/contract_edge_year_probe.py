"""Real planner deadline display on 390 / 1440 across 2026→27 and 2027→28."""
from argparse import ArgumentParser
from contract_edge_probe import live,public_export,public_import,set_day
from playwright.sync_api import sync_playwright,expect
from urllib.parse import urlsplit


def run(browser,url,width,locale,year):
 c=browser.new_context(viewport={'width':width,'height':900},locale=locale,accept_downloads=True)
 p=c.new_page();p.set_default_timeout(6500);errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
 try:
  p.goto(url,wait_until='networkidle');p.locator('#plan').click();source=public_export(p)
  source['entries']={'line':{'done':False,'due':f'{year+1}-01-01'},'guide':{'done':False,'due':f'{year+2}-01-01'}}
  public_import(p,source);saved=public_export(p);p.locator('[data-week-open]').click();root=p.locator('[data-study-week]')
  for task,due in [('line',year+1),('guide',year+2)]:
   lab=p.locator(f'[data-week-task="{task}"]').locator('..');expect(lab).to_contain_text(f'do 1 sty {due}')
   assert lab.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
   p.locator(f'[data-week-task="{task}"]').check()
  assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1') and p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  p.locator('[data-week-continue]').click();start=p.locator('[data-week-start]');start.fill(f'{year}-12-28');start.press('Tab')
  set_day(p,f'{year}-12-31',45);set_day(p,f'{year+1}-01-01',30);set_day(p,f'{year}-12-30',0)
  with p.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).path=='/api/study-week') as r:p.locator('[data-week-submit]').click()
  report=r.value.json();assert {t['id']:d['date'] for d in report['days'] for t in d['tasks']}=={'guide':f'{year}-12-31','line':f'{year+1}-01-01'}
  expect(p.locator('[data-week-result]')).to_be_visible();expect(root.locator('.sw-subtitle')).to_contain_text(str(year));expect(root.locator('.sw-subtitle')).to_contain_text(str(year+1))
  for day,task,due in [(f'{year}-12-31','guide',year+2),(f'{year+1}-01-01','line',year+1)]:
   p.locator(f'[data-week-result-day="{day}"]').click();slot=p.locator(f'[data-week-scheduled="{task}"]');expect(slot).to_contain_text(f'do 1 sty {due}')
   assert slot.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
  assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1') and p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  assert public_export(p)==saved and not errors,errors
  print(f'{width}px, locale {locale}, {year}/{year+1}: explicit Polish year labels, exact cross-year dates, no overflow/state change')
 finally:c.close()


def main():
 p=ArgumentParser();p.add_argument('--chromium',default=None);args=p.parse_args()
 with live() as url,sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox'])
  try:
   for width,locale in [(390,'pl-PL'),(390,'en-US'),(1440,'pl-PL')]:
    for year in (2026,2027):run(browser,url,width,locale,year)
  finally:browser.close()

if __name__=='__main__':main()
