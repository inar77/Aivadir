"""Actual Chromium beforeunload with accepted/dismissed reload and tab close.
No persistent storage, no injected application data. Inputs are synthetic."""
from __future__ import annotations
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect,Error
from workspace_browser import serve

def run(browser,base,width,shots):
 context=browser.new_context(viewport={"width":width,"height":900 if width>1000 else 844},accept_downloads=True,locale="pl-PL",has_touch=width==390)
 p=context.new_page();p.set_default_timeout(12000)
 errors=[];external=[];dialogs=[];decision={"leave":True,"normal":True}
 def confirm(d):
  dialogs.append((d.type,d.message))
  allow=decision["leave"] if d.type=="beforeunload" else decision["normal"]
  (d.accept if allow else d.dismiss)()
 def listen(page):
  page.on("dialog",confirm);page.on("pageerror",lambda e:errors.append(str(e)))
  page.on("request",lambda r:external.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(base).netloc else None)
 listen(p)
 def unload_count():return sum(kind=="beforeunload" for kind,_ in dialogs)
 def reload_clean():
  decision["leave"]=True;n=unload_count()
  p.reload(wait_until="domcontentloaded")
  expect(p.locator("nav #plan")).to_be_enabled()
  assert unload_count()==n,("Unexpected warning for unchanged or recoverable data",dialogs)
 def cancel_reload():
  decision["leave"]=False;n=unload_count()
  try:p.reload(wait_until="domcontentloaded",timeout=3500)
  except Error as e:
   # The navigation is expected to abort when the native dialog is dismissed.
   assert "ERR_ABORTED" in str(e) or "Timeout" in str(e),str(e)
  assert unload_count()==n+1,("Expected exactly one native unload warning",dialogs)
  assert p.evaluate("!document.hidden") and not p.is_closed()
  decision["leave"]=True
 def home():
  p.get_by_role("link",name="Aivadir, strona główna").click()
  expect(p.locator("#field-next")).to_be_visible()
 def snapshot(button):
  with p.expect_download() as downloaded:p.locator(button).click()
  return json.loads(downloaded.value.path().read_text())
 def acknowledge(selector):
  button=p.locator(selector);expect(button).to_be_visible()
  if width==390:button.tap()
  else:button.focus();p.keyboard.press("Enter")
  expect(button).not_to_be_visible()
 def restore(path,record):
  p.locator(path).set_input_files({"name":"own.json","mimeType":"application/json","buffer":json.dumps(record).encode()})
 def screenshot(name):
  p.evaluate("window.scrollTo(0,0)")
  assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
  if shots:p.screenshot(path=str(shots/f"{width}-{name}.png"),animations="disabled")
 try:
  p.goto(base);expect(p.locator("#field-next")).to_be_visible()
  # Mere view, opening a sample without answering, and default profile
  # activated by user navigation are not work to lose.
  p.locator('#field-next [data-quick="limits"]').click()
  expect(p.get_by_role("radio",name="C",exact=True)).to_be_visible()
  home();reload_clean();expect(p.locator("#field-next")).to_be_visible()
  p.locator('#field-next [data-quick="limits"]').click();p.get_by_role("radio",name="C",exact=True).check()
  p.get_by_role("button",name="Podsumuj teraz").click()
  p.get_by_role("button",name="Zapisz tę próbę w historii").click()
  p.locator("#plan").click();expect(p.locator(".pm-history-row")).to_have_count(1)
  expect(p.locator("#plan-copy-note")).to_contain_text("Zmiany bez kopii")
  screenshot("plan-dirty")
  # Cancelling native reload leaves real answered-and-saved data intact.
  cancel_reload();expect(p.locator(".pm-history-row")).to_have_count(1)
  # An actual initiated export makes the exact document recoverable.
  journal=snapshot("#export-plan")
  assert len(journal["history"]["attempts"])==1 and journal["assessment_draft"]["answers"]["samples"]["limits"]==2
  expect(p.locator("#plan-copy-note")).to_contain_text("Sprawdź ostatni plik")
  screenshot("plan-copy-pending")
  # The browser does not report actual disk completion/cancellation to page
  # scripts. Merely initiating a download cannot deactivate the warning.
  cancel_reload();expect(p.locator(".pm-history-row")).to_have_count(1)
  acknowledge("#plan-copy-confirm");expect(p.locator("#plan-copy-note")).to_contain_text("Potwierdzono zapis")
  screenshot("plan-copy-confirmed")
  reload_clean();expect(p.locator("#export-plan")).to_be_visible();expect(p.locator(".pm-history-row")).to_have_count(0)
  restore("#import-file",journal);expect(p.locator("#notice")).to_contain_text("Wczytano");expect(p.locator(".pm-history-row")).to_have_count(1)
  # Import itself already provides a recoverable file, so no new warning.
  reload_clean();expect(p.locator("#export-plan")).to_be_visible();expect(p.locator(".pm-history-row")).to_have_count(0)
  restore("#import-file",journal);expect(p.locator("#notice")).to_contain_text("Wczytano")
  # Newer real preference change must be guarded, but reverting to the
  # exported value exactly is no longer a change.
  p.locator("#map").click();p.locator("#minutes").select_option("30")
  cancel_reload();expect(p.locator("#minutes")).to_have_value("30")
  p.locator("#plan").click();first=snapshot("#export-plan")
  assert first["profile"]["minutes"]==30
  p.locator("#map").click();p.locator("#minutes").select_option("60")
  p.locator("#plan").click();expect(p.locator("#plan-copy-note")).to_contain_text("Nowsze zmiany")
  acknowledge("#plan-copy-confirm");expect(p.locator("#plan-copy-note")).to_contain_text("nowsze zmiany")
  cancel_reload()
  latest=snapshot("#export-plan");assert latest["profile"]["minutes"]==60
  # Another immediate export retains the same current doc; acknowledgement
  # always refers to the latest file, not to the current editor state.
  assert snapshot("#export-plan")==latest
  acknowledge("#plan-copy-confirm")
  p.locator("#map").click();p.locator("#minutes").select_option("30");cancel_reload()
  p.locator("#minutes").select_option("60")
  p.locator("#plan").click();expect(p.locator("#plan-copy-note")).not_to_contain_text("Zmiany bez kopii")
  # View and report do not create a dirty change when nothing changed.
  home();p.get_by_role("button",name="Mój wynik",exact=True).click()
  expect(p.get_by_role("button",name="Zapisano w historii")).to_be_disabled()
  reload_clean();expect(p.locator("#field-next")).to_be_visible()
  # Empty board editor is not dirty. Actual typed title, even before clicking
  # Save, is protected; cancellation of native close retains the form.
  p.locator("#custom-tab").click();p.locator("#custom-create").click()
  expect(p.locator("#custom-title")).to_be_focused()
  p.locator("#custom-title").fill("Niezapisany szkic")
  decision["leave"]=False;n=unload_count();p.close(run_before_unload=True)
  p.wait_for_timeout(200)
  assert unload_count()==n+1 and not p.is_closed()
  expect(p.locator("#custom-title")).to_have_value("Niezapisany szkic")
  decision["leave"]=True;p.locator("#custom-cancel").click()
  # Create true own task, export plan alone must not clear board protection.
  p.locator("#custom-create").click();p.locator("#custom-title").fill("Kontrola wymiarów")
  p.locator("#custom-description").fill("Spisz trzy pomiary.");p.locator("#custom-success").fill("Trzy wyniki z jednostkami.")
  p.locator("#custom-skill").select_option("precision")
  p.locator("#custom-save").click();expect(p.locator("#custom-match-status")).to_contain_text("Dopasowanie aktualne")
  expect(p.locator("#custom-copy-note")).to_contain_text("Zmiany bez kopii")
  screenshot("board-dirty")
  p.locator("#plan").click();snapshot("#export-plan");acknowledge("#plan-copy-confirm")
  cancel_reload();p.locator("#custom-tab").click();expect(p.locator(".custom-task")).to_have_count(1)
  board=snapshot("#custom-export");assert board['tasks'][0]['status']=='available'
  expect(p.locator("#custom-copy-note")).to_contain_text("Sprawdź ostatni plik")
  cancel_reload();acknowledge("#custom-copy-confirm")
  expect(p.locator("#custom-copy-note")).to_contain_text("Potwierdzono zapis")
  reload_clean();expect(p.locator("#custom-create")).to_be_visible();expect(p.locator(".custom-task")).to_have_count(0)
  restore("#custom-import-file",board);expect(p.locator("#custom-operation-status")).to_contain_text("Wczytano")
  expect(p.locator("#custom-copy-note")).not_to_contain_text("Zmiany bez kopii")
  # Changing after export/import is protected; confirming an older pending
  # file cannot mark a more recent status change as copied.
  assert snapshot("#custom-export")==board
  p.locator("#custom-inspector-next").click()
  expect(p.locator("#custom-copy-note")).to_contain_text("Nowsze zmiany")
  acknowledge("#custom-copy-confirm");expect(p.locator("#custom-copy-note")).to_contain_text("nowsze zmiany")
  expect(p.locator(".custom-task")).to_have_attribute("data-status","planned")
  decision["normal"]=False;restore("#custom-import-file",board);expect(p.locator("#custom-operation-status")).to_contain_text("Anulowano");decision["normal"]=True
  cancel_reload();expect(p.locator(".custom-task")).to_have_attribute("data-status","planned")
  p.locator("#custom-inspector-options-toggle").click();p.locator("#custom-inspector-status").select_option("available")
  expect(p.locator("#custom-copy-note")).not_to_contain_text("Zmiany bez kopii")
  # Explicitly reverting to the copied data makes close safe; native close
  # runs beforeunload unlike Playwright's default force-close.
  n=unload_count()
  with p.expect_event("close"):p.close(run_before_unload=True)
  assert unload_count()==n and p.is_closed()
  # Separate native close, accepted instead of cancelled, after actual edit.
  q=context.new_page();listen(q);q.goto(base);expect(q.locator("#field-next")).to_be_visible()
  q.locator("#map").click();q.locator("#minutes").select_option("30")
  n=unload_count()
  with q.expect_event("close"):q.close(run_before_unload=True)
  assert unload_count()==n+1 and q.is_closed()
  assert not errors,errors
  assert not external,external
  assert not context.cookies()
  print(f"{width}: PASS real dirty/clean reload and close, cancel preserves data, exact backup/import, independent copies, reverted change, editor draft, rejected import.",flush=True)
 finally:
  context.close()

def blocked_download(browser,base):
 # A browser context that refuses downloads cannot become clean merely
 # because the application invoked <a download>. No disk assertion is made.
 context=browser.new_context(viewport={"width":1440,"height":900},accept_downloads=False)
 p=context.new_page();prompts=[]
 p.on('dialog',lambda d:(prompts.append(d.type),d.accept()))
 try:
  p.goto(base);expect(p.locator("#field-next")).to_be_visible()
  p.locator("#map").click();p.locator("#minutes").select_option("30");p.locator("#plan").click()
  with p.expect_download() as downloading:p.locator("#export-plan").click()
  try:downloading.value.path()
  except Error:pass
  else:raise AssertionError("Browser did not actually block download access")
  expect(p.locator("#plan-copy-confirm")).to_be_visible()
  p.reload(wait_until='domcontentloaded');expect(p.locator("#export-plan")).to_be_visible()
  assert prompts==['beforeunload'],prompts
  print("Blocked download: native warning stayed armed; no automatic clean state.",flush=True)
 finally:context.close()

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--chromium");parser.add_argument("--width",action="append",type=int,choices=[390,1440]);parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
 if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
 with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
  br=pw.chromium.launch(executable_path=args.chromium or None)
  try:
   for w in args.width or [1440,390]:run(br,url,w,args.screenshots)
   blocked_download(br,url)
  finally:br.close()
