"""Focused ergonomic regression tests, not a WCAG or assistive-device certification."""
import argparse
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from workspace_browser import serve

def run(browser,url,width,out):
 ctx=browser.new_context(viewport={"width":width,"height":900 if width>1000 else 844},locale="pl-PL")
 p=ctx.new_page();p.set_default_timeout(12000)
 errors=[];foreign=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.on('request',lambda r:foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(url).netloc else None)
 p.on('dialog',lambda d:d.accept())
 def shot(name):
  p.evaluate("window.scrollTo(0,0)")
  assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(width,name)
  if out:p.screenshot(path=str(out/f"{width}-{name}.png"),full_page=width<1000,animations="disabled")
 def home():
  p.get_by_role('link',name='Aivadir, strona główna').click();expect(p.locator('#studio-path[data-focus-id]')).to_be_visible()
 def key(selector):
  p.locator(selector).focus();p.keyboard.press("Enter")
 def focused_within(selector):
  assert p.evaluate("(s)=>document.activeElement?.matches(s)||!!document.activeElement?.closest(s)",selector),(selector,p.evaluate("document.activeElement.outerHTML.slice(0,300)"))
 def contrast(selector):
  # Solid-background audit: visible direct DOM text only. Excludes disabled,
  # SVG, opacity blending and any claim about screen-reader or visual testing.
  return p.evaluate(r"""selector=>{
   const parse=s=>(s.match(/[d.]+/g)||[]).map(Number);
   function bg(n){let out=[255,255,255];const nodes=[];for(let x=n;x;x=x.parentElement)nodes.unshift(x);for(const x of nodes){let a=parse(getComputedStyle(x).backgroundColor);if(a.length<3)continue;const t=a[3]??1;out=out.map((v,i)=>a[i]*t+v*(1-t));}return out}
   const l=c=>c.slice(0,3).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0)
   const fails=[];
   for(const n of document.querySelectorAll(selector+' *')){
    if(!n.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})||n.closest('svg,[disabled],[aria-hidden=true]'))continue;
    if(![...n.childNodes].some(t=>t.nodeType===3&&t.textContent.trim()))continue;
    const s=getComputedStyle(n),a=l(parse(s.color)),b=l(bg(n)),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    const large=parseFloat(s.fontSize)>24||(parseFloat(s.fontSize)>=18.66&&parseInt(s.fontWeight)>=700);
    if(ratio<(large?3:4.5))fails.push({text:n.innerText.trim().slice(0,80),ratio,font:s.fontSize});
   }return fails;
  }""",selector)
 def setup_task():
  key('#custom-create')
  expect(p.locator('#custom-title')).to_be_focused()
  # A modal never lets tab reach live controls outside itself.
  for _ in range(18):
   p.keyboard.press('Tab')
   focused_within('#custom-dialog,body') # native browser chrome may temporarily leave BODY
   assert not p.evaluate("!!document.activeElement.closest('header,#work')")
  key('#custom-save')
  expect(p.locator('#custom-title')).to_be_focused()  # required validation
  p.locator('#custom-title').fill('Kontrola wymiarów')
  p.locator('#custom-description').fill('Porównaj trzy przykładowe pomiary.')
  p.locator('#custom-success').fill('Zapisz trzy wyniki z jednostkami.')
  p.locator('#custom-skill').select_option('precision')
  p.locator('#custom-minutes').fill('80')
  p.locator('#custom-onsite').check()
  key('#custom-save')
  expect(p.locator('#custom-match-status')).to_contain_text('Dopasowanie aktualne')
 try:
  p.goto(url);expect(p.locator('#studio-path[data-focus-id]')).to_be_visible()
  assert not contrast('#workspace-dashboard')
  shot('empty-normal')
  # No body focus even during destination request; do not jump back to hidden workspace.
  for button,destination in [('[data-open-development]','#development-workspace'),('[data-open-lab]','#lab-workspace')]:
   home();key('#workspace-dashboard '+button);expect(p.locator(destination)).to_be_visible()
   focused_within('#heading,'+destination)
  home();key('[data-workspace-custom=""]');expect(p.locator('#custom-title')).to_be_focused()
  p.keyboard.press('Escape');expect(p.locator('#custom-create')).to_be_focused()
  shot('empty-board')
  # The headless browser does not implement a real file-picker UI. These
  # ordinary input file changes verify the app handler's return focus.
  for name,buffer,status_text in [('bad.json',b'{badjson}','Nieprawidłowy plik'),('empty.json',b'{"version":1,"tasks":[]}','Wczytano tablicę')]:
   p.locator('#custom-import').focus()
   p.locator('#custom-import-file').set_input_files({'name':name,'mimeType':'application/json','buffer':buffer})
   expect(p.locator('#custom-operation-status')).to_contain_text(status_text)
   expect(p.locator('#custom-import')).to_be_focused()
  setup_task();assert not contrast('#custom-workspace')
  shot('board-normal')
  # Tab through regular navigation and select another tab; focus stays on a
  # meaningful, visible control when activating keyboard-driven navigation.
  key('#assessment-tab');expect(p.locator('#assessment')).to_be_visible()
  assert p.evaluate("document.activeElement!==document.body")
  key('#custom-tab');expect(p.locator('#custom-match-status')).to_contain_text('Dopasowanie aktualne')
  # Retry disabled during failure/loading: maintain an actual status target.
  pattern='**/api/custom/match'
  p.route(pattern,lambda r:r.abort('failed'));key('#custom-refresh')
  expect(p.locator('#custom-match-status')).to_contain_text('Nie udało')
  expect(p.locator('#custom-refresh')).to_be_focused();shot('match-error')
  p.unroute(pattern)
  held=[];p.route(pattern,lambda r:held.append(r));key('#custom-refresh')
  expect(p.locator('#custom-match-status')).to_be_focused()
  expect(p.locator('#custom-refresh')).to_be_disabled()
  expect(p.locator('#custom-match-status')).to_contain_text('Sprawdzam')
  shot('match-loading')
  p.locator('#custom-inspector-options-toggle').click();key('#custom-inspector-edit')
  expect(p.locator('#custom-title')).to_be_focused()
  p.wait_for_timeout(100);assert held
  for r in held:
   try:r.continue_()
   except Exception:pass
  p.unroute_all(behavior='wait')
  expect(p.locator('#custom-match-status')).to_contain_text('Dopasowanie aktualne')
  p.keyboard.press('Escape');expect(p.locator('#custom-inspector-edit')).to_be_focused()
  # Move modal in system high contrast; confirm/cancel still distinguish states.
  p.emulate_media(forced_colors='active',reduced_motion='reduce')
  assert p.evaluate("matchMedia('(forced-colors:active)').matches && matchMedia('(prefers-reduced-motion:reduce)').matches")
  selected=p.locator('.custom-task[data-selected=true]')
  assert selected.evaluate("(n)=>getComputedStyle(n).outlineStyle==='solid'&&parseFloat(getComputedStyle(n).outlineWidth)>=2")
  key('[data-custom-stage=available]')
  assert p.locator('[data-custom-stage=available]').evaluate("(n)=>getComputedStyle(n).outlineStyle!=='none'")
  key('[data-custom-transfer]');expect(p.locator('#custom-move-form')).to_be_visible()
  assert p.locator('#custom-confirm-move').is_disabled()
  p.get_by_role('radio',name='Wykonane',exact=True).check()
  assert p.get_by_role('radio',name='Wykonane',exact=True).locator('..').evaluate("(n)=>getComputedStyle(n).outlineStyle==='solid'")
  shot('forced-move')
  key('#custom-confirm-move');expect(p.locator('#custom-match-status')).to_contain_text('Dopasowanie aktualne')
  expect(p.locator('.custom-task')).to_have_attribute('data-status','done')
  shot('forced-board')
  # "Open board" when all own tasks are done must not unexpectedly launch the editor.
  home();expect(p.locator('#workspace-own')).to_have_attribute('data-done','1')
  key('[data-workspace-custom=""]');expect(p.locator('#custom-dialog')).not_to_be_visible()
  expect(p.locator('#heading')).to_be_focused()
  home()
  node=p.locator('.studio-node.selected');expect(node).to_be_visible()
  assert node.evaluate("(n)=>getComputedStyle(n).outlineStyle==='solid'")
  tab=p.locator('[data-studio-stage][aria-selected=true]')
  assert tab.evaluate("(n)=>getComputedStyle(n).outlineStyle==='solid'")
  tab.focus();p.keyboard.press("ArrowRight");expect(p.locator('[data-studio-stage][aria-selected=true]')).to_be_focused()
  assert tab.evaluate("(n)=>getComputedStyle(n).transitionDuration")== '0s'
  shot('forced-home')
  assert not errors,errors
  assert not foreign,foreign
  print(f"{width}: PASS real keyboard, cross-workspace focus, modal return after async mutation, failed/loading retry, all-done board, forced-color selection, reduced motion and solid-background text contrasts.",flush=True)
 finally:
  ctx.close()

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--chromium");parser.add_argument("--width",action="append",type=int,choices=[320,390,1440]);parser.add_argument("--screenshots",type=Path);args=parser.parse_args()
 if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
 with serve(Path(__file__).resolve().parents[1]) as url,sync_playwright() as pw:
  br=pw.chromium.launch(executable_path=args.chromium or None)
  try:
   for w in args.width or [390,320,1440]:run(br,url,w,args.screenshots)
  finally:br.close()
