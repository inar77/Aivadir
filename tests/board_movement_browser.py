"""Actual board moves, inclusive alternatives, status invariants and backup."""
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from workspace_browser import serve

def run(browser,url,width,directory):
 context=browser.new_context(viewport={"width":width,"height":900 if width==1440 else 844},has_touch=width==390,locale="pl-PL",accept_downloads=True)
 page=context.new_page();page.set_default_timeout(12000)
 errors=[];posts=[];foreign=[]
 page.on("pageerror",lambda e: errors.append(str(e)))
 page.on("request", lambda r: posts.append((urlsplit(r.url).path,r.post_data_json)) if r.method=="POST" else None)
 page.on("request", lambda r: foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
 page.on("dialog",lambda d:d.accept())
 def screenshot(name):
  if name not in ("drag-target","move-confirmation"):
   page.evaluate("window.scrollTo(0,0)")
   page.mouse.move(0,0)
  assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,name)
  if directory:
   page.screenshot(path=str(directory/f"{width}-{name}.png"),animations="disabled")
 def archive(button="#custom-export"):
  with page.expect_download() as downloading:page.locator(button).click()
  return json.loads(downloading.value.path().read_text())
 def match():
  expect(page.locator("#custom-match-status")).to_contain_text("Dopasowanie aktualne")
 def create(title,minutes,status,onsite=False):
  page.locator("#custom-create").click()
  page.locator("#custom-title").fill(title);page.locator("#custom-description").fill("Porównaj trzy przykładowe pomiary.")
  page.locator("#custom-success").fill("Zapisane trzy wyniki z jednostkami.")
  page.locator("#custom-skill").select_option("precision")
  page.locator("#custom-minutes").fill(str(minutes));page.locator("#custom-task-status").select_option(status)
  if onsite:page.locator("#custom-onsite").check()
  page.locator("#custom-save").click();match()
  task=page.locator(".custom-task[data-selected=true]")
  expect(task).to_have_count(1)
  return task.get_attribute("data-custom-id")
 def grip(id):return page.locator(f'[data-custom-transfer="{id}"]')
 def bin(status):return page.locator(f'[data-custom-stage="{status}"]')
 def stats(expected):
  for status,(count,minutes) in expected.items():
   expect(bin(status).locator("b")).to_have_text(str(count))
   expect(bin(status).locator("[data-minutes]")).to_have_attribute("data-minutes",str(minutes))
 def check_status(id,status):expect(page.locator(f'.custom-task[data-custom-id="{id}"]')).to_have_attribute("data-status",status)
 def drag(id,status,highlight=False):
  source=grip(id);target=bin(status)
  source.scroll_into_view_if_needed();target.scroll_into_view_if_needed()
  a=source.bounding_box();b=target.bounding_box()
  assert a and b and min(a["y"],b["y"])>=0
  page.mouse.move(a["x"]+a["width"]/2,a["y"]+a["height"]/2);page.mouse.down()
  page.mouse.move(b["x"]+b["width"]/2,b["y"]+b["height"]/2,steps=14)
  page.mouse.move(b["x"]+b["width"]/2,b["y"]+b["height"]/2,steps=2)
  if highlight:
   expect(bin(status)).to_have_attribute("data-drop-active","true")
   expect(page.locator(".custom-dragging")).to_be_visible()
   screenshot("drag-target")
  page.mouse.up()
 try:
  page.goto(url);expect(page.locator("#field-next")).to_be_visible()
  page.locator("#plan").click();personal=archive("#export-plan")
  page.locator("#custom-tab").click();screenshot("empty")
  a=create("Montaż łożyska",20,"available")
  b=create("Kontrola wymiarów",45,"planned")
  c=create("Sprawdzenie układu",80,"done",True)
  stats({"available":(1,20),"planned":(1,45),"done":(1,80)})
  expect(page.locator(f'.custom-task[data-custom-id="{c}"]')).to_have_attribute("data-eligible","false")
  initial=archive()
  fields={obj["id"]:obj for obj in initial["tasks"]}
  assert set(initial)=={"version","tasks"} and initial["version"]==1
  screenshot("populated")
  # Entire-board estimates are not affected by local search/filter.
  page.locator("#custom-board-search").fill("lozyska")
  expect(page.locator(".custom-task:visible")).to_have_count(1)
  page.locator("#custom-board-search").fill("")
  stats({"available":(1,20),"planned":(1,45),"done":(1,80)})
  # Grip is a plainly accessible button. Escape (or touch Cancel) retains draft and status.
  pre=len(posts)
  if width==390:grip(c).tap()
  else:grip(c).focus();grip(c).press("Enter")
  expect(page.locator("#custom-move-form")).to_be_visible();expect(page.locator("#custom-confirm-move")).to_be_disabled()
  expect(page.locator(".custom-move-advisory")).to_contain_text("Poza obecnymi warunkami")
  if width==390:page.locator("#custom-cancel").tap()
  else:page.keyboard.press("Escape")
  expect(page.locator("#custom-dialog")).not_to_be_visible()
  expect(grip(c)).to_be_focused();check_status(c,"done");assert len(posts)==pre
  assert archive()==initial
  # Filtered source can move to a stage whose rows are hidden. Stage dock is always present.
  bin("available").click();expect(page.locator(".custom-task:visible")).to_have_count(1)
  expect(bin("available")).to_have_attribute("aria-pressed","true")
  pre=len(posts)
  if width==1440:drag(a,"planned",True)
  elif width==390:grip(a).tap();page.get_by_role("radio",name="W planie",exact=True).check()
  else:
   grip(a).focus();grip(a).press("Space")
   page.get_by_role("radio",name="W planie",exact=True).focus();page.keyboard.press("Space")
  expect(page.locator("#custom-move-form")).to_be_visible()
  expect(page.get_by_role("radio",name="W planie",exact=True)).to_be_checked()
  check_status(a,"available");assert len(posts)==pre
  screenshot("move-confirmation")
  page.locator("#custom-cancel").click();expect(grip(a)).to_be_focused();check_status(a,"available")
  assert len(posts)==pre and archive()==initial
  # Confirm same intended move; every other field/task remains byte-for-byte identical.
  if width==1440:drag(a,"planned")
  else:grip(a).click();page.get_by_role("radio",name="W planie",exact=True).check()
  page.locator("#custom-confirm-move").click();expect(page.locator("#custom-dialog")).not_to_be_visible()
  check_status(a,"planned");match();expect(grip(a)).to_be_focused()
  stats({"available":(0,0),"planned":(2,65),"done":(1,80)})
  expected=json.loads(json.dumps(initial));next(i for i in expected["tasks"] if i["id"]==a)["status"]="planned"
  assert archive()==expected
  screenshot("after-move")
  # Moving to the current stage and external arbitrary text drag are no-ops.
  if width==1440:
   drag(a,"planned");expect(page.locator("#custom-dialog")).not_to_be_visible()
  dt=page.evaluate_handle("new DataTransfer()")
  dt.evaluate("(d)=>{d.setData('application/x-aivadir-board-move','forged');d.setData('text/plain','bad');}")
  bin("available").dispatch_event("drop",{"dataTransfer":dt});dt.dispose()
  expect(page.locator("#custom-dialog")).not_to_be_visible()
  assert archive()==expected
  # The same intentional flow can set done, but the explicit note distinguishes it from measured skill.
  grip(a).click();page.get_by_role("radio",name="Wykonane",exact=True).check()
  expect(page.locator(".custom-move-done-note")).to_be_visible()
  page.locator("#custom-confirm-move").click();match();check_status(a,"done")
  next(i for i in expected["tasks"] if i["id"]==a)["status"]="done"
  stats({"available":(0,0),"planned":(1,45),"done":(2,100)})
  updated=archive();assert updated==expected
  # Restore and leave board to compare independent plan/profile/history.
  page.locator("#custom-import-file").set_input_files({"name":"tasks.json","mimeType":"application/json","buffer":json.dumps(updated).encode()})
  expect(page.locator("#custom-operation-status")).to_contain_text("Wczytano tablicę");match();assert archive()==updated
  page.locator("#plan").click();assert archive("#export-plan")==personal
  assert not errors and not foreign and not context.cookies()
  assert page.evaluate("localStorage.length+sessionStorage.length")==0
  assert all(not isinstance(body,dict) or 'history' not in body for path,body in posts if path.startswith('/api/custom/'))
  print(f"{width}: PASS stage totals, filter, explicit keyboard/touch/drag and cancel, blocked advisory, same/forged target, exact board restore, independent plan/history")
 finally:context.close()

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--chromium");parser.add_argument("--width",type=int,action="append",choices=[390,768,1440]);parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
 if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
 with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
  br=pw.chromium.launch(executable_path=args.chromium or None)
  try:
   for width in args.width or [1440,768,390]:run(br,url,width,args.screenshots)
  finally:br.close()
