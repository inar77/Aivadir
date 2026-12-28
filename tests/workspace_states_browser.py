"""Home states and accessibility; actual UI, only synthetic server failures."""
import argparse,json,re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from workspace_browser import serve

def run(browser,url,width,out):
 context=browser.new_context(viewport={"width":width,"height":900 if width>=1440 else 844},locale="pl-PL",accept_downloads=True)
 page=context.new_page();page.set_default_timeout(12000)
 errors=[];foreign=[];posts=[]
 page.on("pageerror",lambda e: errors.append(str(e)))
 page.on("request",lambda r:foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
 page.on("request",lambda r:posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=="POST" else None)
 page.on("dialog",lambda d:d.accept())
 def home(wait=True):
  page.get_by_role("link",name="Aivadir, strona główna").click()
  expect(page.locator("#field-next")).to_be_visible()
  if wait:expect(page.locator("#studio-path[data-focus-id]")).to_be_visible()
 def snapshot(name,full=False):
  page.evaluate("window.scrollTo(0,0)");page.mouse.move(0,0)
  assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(width,name)
  if out:page.screenshot(path=str(out/f"{width}-{name}.png"),full_page=full,animations="disabled")
 def archive():
  page.locator("#plan").click()
  with page.expect_download() as downloading:page.locator("#export-plan").click()
  return json.loads(downloading.value.path().read_text())
 def draft(answered,skipped,open_count):
  item=page.locator(".field-draft")
  for key,val in (('answered',answered),('skipped',skipped),('open',open_count)):
   expect(item).to_have_attribute("data-"+key,str(val))
 def focus_retry(button,target):
  page.locator(button).focus();page.keyboard.press("Enter")
  expect(page.locator(target)).to_be_focused()
 try:
  page.goto(url);expect(page.locator("#studio-path[data-focus-id]")).to_be_visible()
  snapshot("empty",width<=768)
  count=page.locator(".studio-count")
  assert count.evaluate("(n)=>n.scrollWidth<=n.clientWidth+1"),width
  if width<=850:
   node=page.locator('[data-studio-skill="precision"]')
   node.focus();page.keyboard.press("Space");expect(node).to_be_focused()
   expect(node).to_have_attribute("aria-pressed","true")
   # User can explicitly go to selected task, not unexpectedly jump on selecting skill.
   page.locator("#studio-jump").focus();page.keyboard.press("Enter")
   expect(page.locator("#studio-detail-title")).to_be_focused()
   assert page.locator('[data-track="precision"]').bounding_box()["width"]>=44
   snapshot("selected",True)
  page.locator('#field-next [data-quick="limits"]').click()
  page.get_by_role("radio",name="C",exact=True).check()
  page.locator('[data-assessment="report"]').click()
  expect(page.locator("[data-action-save]")).to_be_visible()
  home();draft(1,0,19);snapshot("active",width<=768)
  # Finish every remaining step through the real workflow, deliberately skip.
  page.locator('#field-next [data-assessment="begin"]').click()
  for _ in range(25):
   btn=page.locator('[data-assessment="skip"]')
   if not btn.is_visible():break
   advance=page.locator('[data-assessment="advance"]')
   if advance.is_enabled():advance.click()
   else:btn.click()
  expect(page.get_by_role("heading",name="Co pokazały próby?")).to_be_visible()
  current=archive()
  assert len(current["assessment_draft"]["answers"]["samples"])==20 and sum(v is None for v in current["assessment_draft"]["answers"]["samples"].values())==19
  assert not current["history"]["attempts"]
  home();draft(1,19,0);expect(page.locator('#field-next [data-assessment="report"]')).to_be_visible()
  page.locator('[data-studio-skill="precision"]').click()
  expect(page.locator('[data-studio-start="precision"]')).to_have_text(re.compile("Przejrzyj próby"))
  snapshot("complete-draft",width<=768)
  # Server actions retain manually completed state and actual plan timing.
  page.locator('#field-next [data-assessment="report"]').click()
  page.locator("[data-action-save]").click()
  page.get_by_role("link",name="Aivadir, strona główna").click()
  page.locator("[data-studio-add]").click();expect(page.locator(".plan-card")).to_be_visible()
  task_id=page.locator(".plan-card").get_attribute("data-plan-task")
  page.locator("[data-due]").fill("2001-01-01")
  home();expect(page.locator('#field-next [data-field-plan]')).to_have_attribute("data-field-plan",task_id)
  expect(page.locator("#workspace-plan")).to_contain_text("1 po terminie")
  snapshot("scheduled",width<=768)
  # A genuinely wrong server response with plausible counts and ID must not
  # override current local due/order, even if it is valid JSON and HTTP 200.
  def false_summary(route):
   real=route.fetch();bad=real.json();bad["remaining_minutes"]+=500;bad["overdue"]=0
   route.fulfill(response=real,json=bad)
  route="**/api/plan/summary?*"
  page.route(route,false_summary);home()
  expect(page.locator("#workspace-retry-plan")).to_be_visible()
  expect(page.locator(".workspace-local-count")).to_have_text("0/1 ukończone w Twoim planie")
  assert page.locator("#workspace-plan").get_attribute("data-next-id") is None
  page.unroute(route);focus_retry("#workspace-retry-plan","#workspace-plan")
  expect(page.locator("#workspace-plan")).to_have_attribute("data-next-id",task_id)
  expect(page.locator("#workspace-plan")).to_be_focused()
  # Offline errors are independently retryable. Keyboard focus stays on a stable region.
  for pattern in ("**/api/assessment","**/api/development","**/api/plan/summary?*"):
   page.route(pattern,lambda r:r.abort("failed"))
  home(False)
  expect(page.locator("#workspace-retry-development")).to_be_visible()
  expect(page.locator("#workspace-retry-plan")).to_be_visible()
  expect(page.locator("#studio-retry-evidence")).to_be_visible()
  assert page.locator("#studio-map .right").count()==0
  snapshot("offline",True)
  page.unroute("**/api/assessment");focus_retry("#studio-retry-evidence","#studio-evidence-status")
  expect(page.locator("#studio-map .right")).to_have_count(1)
  expect(page.locator("#studio-evidence-status")).to_be_focused()
  page.unroute("**/api/development");focus_retry("#workspace-retry-development","#workspace-recommendation")
  expect(page.locator("#studio-path[data-focus-id]")).to_be_visible()
  expect(page.locator("#workspace-recommendation")).to_be_focused()
  page.unroute(route);focus_retry("#workspace-retry-plan","#workspace-plan")
  expect(page.locator("#workspace-plan")).to_have_attribute("data-next-id",task_id)
  # Real stale response after navigation must not affect assessment or show actions.
  held=[]
  page.route("**/api/development", lambda r: held.append(r))
  home(False)
  page.wait_for_timeout(120)
  assert held
  page.locator("#field-next [data-field-plan]").click()
  expect(page.locator(".plan-card")).to_be_visible()
  for request in held:
   try:request.continue_()
   except Exception:pass
  page.unroute("**/api/development");page.wait_for_timeout(130)
  assert page.locator("#workspace-dashboard:visible").count()==0
  page.locator("[data-toggle]").click()
  home()
  expect(page.locator("#workspace-plan")).to_contain_text("Wszystkie zadania ukończone")
  expect(page.locator("#workspace-plan")).to_have_attribute("data-next-id","")
  snapshot("all-done",width<=768)
  # No eligible recommendation offers explicit settings, without changing user input.
  page.locator("#map").click();page.locator("#minutes").select_option("15")
  page.locator("#plan").click()
  # Import this deliberately narrow, valid journal through the ordinary file input.
  narrow=archive();narrow["profile"]["minutes"]=1
  page.locator("#import-file").set_input_files({"name":"narrow.json","mimeType":"application/json","buffer":json.dumps(narrow).encode()})
  expect(page.locator("#notice")).to_contain_text("Wczytano")
  home(False);expect(page.locator("[data-workspace-settings]")).to_be_visible()
  snapshot("no-match",width<=768)
  page.locator("[data-workspace-settings]").click();expect(page.locator("#minutes")).to_be_focused()
  assert page.locator("#minutes").get_attribute("tabindex")!="-1"
  final=archive()
  assert final["entries"][task_id]["done"] and final["entries"][task_id]["due"]=="2001-01-01"
  assert final["assessment_draft"]["answers"]==current["assessment_draft"]["answers"] and len(final["history"]["attempts"])==1
  home(False);page.get_by_role("button",name="Mój wynik",exact=True).click()
  page.get_by_role("button",name="Nowa próba",exact=True).click()
  page.get_by_role("button",name="Wstęp",exact=True).click()
  expect(page.locator("#field-next h2")).to_have_text("Wszystkie zadania ukończone")
  expect(page.locator("#field-next [data-quick=limits]")).to_be_visible()
  snapshot("done-before-first",width<=768)
  assert not errors,errors
  assert not foreign,foreign
  assert all('history' not in body for _,body in posts if isinstance(body,dict))
  print(f"{width}: PASS all home states, keyboard focus, true saved counts, forged summary, three independent offline recoveries, stale navigation, no overflow/foreign JS")
 finally:context.close()

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--chromium");parser.add_argument("--width",action="append",type=int,choices=[320,390,768,1440,1920]);parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
 if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
 with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
  br=pw.chromium.launch(executable_path=args.chromium or None)
  try:
   for w in args.width or [1440,1920,768,390,320]:run(br,url,w,args.screenshots)
  finally:br.close()
