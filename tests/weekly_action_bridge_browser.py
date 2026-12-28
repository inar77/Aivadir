"""Week proposal → exact task → practical action. Uses public UI and portable synthetic v3 archives."""
import argparse,sys,re
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright,expect
from privacy_journey_browser import *
from navigation_history_browser import current
from journal_browser import exported,perform
from browser_flow import local_server
def run(browser,base,width,mode,out):
    ctx=browser.new_context(viewport={'width':width,'height':900},accept_downloads=True,locale='pl-PL')
    p=ctx.new_page();p.set_default_timeout(10000);tr=Trace(p,ctx,base);tr.base=base;l=p.locator
    try:
        # One actual saved personal attempt plus explicit synthetic v3 historical fixtures.
        personal(p,tr);b=exported(p)
        tasks=ctx.request.get(base+'/api/catalog').json()['tasks']
        # Existing task quality plus another real exercise: intentionally select the other card.
        ids=('quality','ev')
        assert all(i in tasks for i in ids)
        b['entries']={i:{'done':False,'due':None,'duty':False} for i in ids}
        current_date=l('[data-week-result-day]').first.get_attribute('data-week-result-day')
        b['entries']['quality']['due']=current_date
        perform(p,b);saved=exported(p)
        expect(l('.pm-task-row')).to_have_count(2)
        l('[data-plan-choice=ev]').click();expect(l('[data-plan-task=ev]')).to_be_visible()
        tr.stage='Jawne warianty'
        l('[data-week-jump=week]').click();l('[data-week-open]').click();l('[data-week-task=quality]').check()
        l('[data-week-continue]').click();l('[data-week-include]').check()
        l('[data-week-minutes]').fill('10');http(p,SW,l('[data-week-submit]').click)
        expect(l('[data-week-conflict=quality]')).to_be_visible()
        l('[data-week-alternative]').click();l('[data-week-minutes]').fill('15')
        http(p,SW,l('[data-week-submit]').click);expect(l('[data-week-comparison]')).to_be_visible()
        expect(l('[data-week-scheduled=quality]')).to_be_visible()
        l('[data-week-scheduled=quality]').scroll_into_view_if_needed()
        l('[data-study-week]').screenshot(path=str(out/f'{mode}-{width}-week.png'),animations='disabled')
        n=len(tr.events)
        if mode=='before':
            assert not l('[data-week-scheduled=quality] button').count()
            l('[data-week-jump=tasks]').click();l('[data-plan-choice=quality]').click()
            expect(l('[data-plan-task=quality]')).to_be_visible()
            assert not l('[data-week-comparison]').count() and not l('[data-week-result]').count()
            l('[data-study-week]').screenshot(path=str(out/f'{mode}-{width}-lost.png'),animations='disabled')
            assert exported(p)==saved
            print(f'{width}: baseline had no task link; after ordinary task selection A/B lost though untouched saved plan',flush=True)
            return
        assert l('[data-week-scheduled=quality] button').count()==1
        btn=l('[data-week-scheduled=quality] button')
        btn.click();expect(l('[data-plan-task=quality] h3')).to_be_focused()
        expect(l('[data-week-comparison]')).to_be_visible()
        assert len(tr.events)==n and exported(p)==saved
        l('[data-plan-task=quality]').screenshot(path=str(out/f'{mode}-{width}-linked-task.png'),animations='disabled')
        l('[data-plan-week-return]').click();expect(btn).to_be_focused()
        expect(l('[data-week-comparison]')).to_be_visible()
        # A filtered rail hides quality, but choosing it from the schedule is allowed.
        l('[data-plan-period=unscheduled]').click();expect(l('[data-plan-task=ev]')).to_be_visible()
        assert not l('[data-plan-choice=quality]').count()
        expect(l('[data-week-comparison]')).to_be_visible()
        btn.click();expect(l('[data-plan-task=quality] h3')).to_be_focused()
        expect(l('[data-plan-period=all]')).to_have_attribute('aria-pressed','true')
        # Real rail browsing must also preserve proposal.
        l('[data-plan-choice=ev]').click();expect(l('[data-plan-task=ev]')).to_be_visible()
        expect(l('[data-week-comparison]')).to_be_visible()
        btn.click();expect(l('[data-plan-task=quality] h3')).to_be_focused()
        # Open actual exercise; only existing suggest/check calls. Dialog close preserves schedule.
        l('[data-plan-practice]').click();expect(l('#dialog')).to_be_visible()
        l('[data-option]').first.click();l('#submit').click()
        expect(l('#feedback')).not_to_be_empty();p.keyboard.press('Escape')
        expect(l('[data-plan-task=quality]')).to_be_visible();expect(l('[data-week-comparison]')).to_be_visible()
        observed=[e['path'] for e in tr.events[n:] if e['method']=='POST']
        assert observed==['/api/suggest','/api/tasks/quality/check'],observed
        after_practice=exported(p)
        assert after_practice['entries']==saved['entries'] and after_practice['history']==saved['history']
        assert 'quality' in after_practice['samples']; assert l('[data-plan-task=quality] [data-toggle]').get_attribute('aria-pressed')=='false'
        # Another scenario: the weekly context is visibly separate from execution and a real completion invalidates it.
        l('[data-toggle=quality]').click();expect(l('[data-toggle=quality]')).to_have_attribute('aria-pressed','true')
        assert not l('[data-week-result]').count() and not l('[data-week-comparison]').count()
        after_done=exported(p);assert after_done['entries']['quality']['done'];assert after_done['history']==saved['history']
        expect(l('.sw-status')).to_contain_text('Plan się zmienił')
        # A separately confirmed plan change also invalidates a report.
        l('[data-plan-choice=ev]').click();l('[data-week-jump=week]').click();l('[data-week-open]').click();l('[data-week-task=ev]').check()
        l('[data-week-continue]').click();l('[data-week-include]').check();l('[data-week-minutes]').fill('60')
        l('[data-week-onsite]').check();http(p,SW,l('[data-week-submit]').click);expect(l('[data-week-result]')).to_be_visible()
        expect(l('[data-plan-task=ev]')).to_be_visible()
        today=l('[data-week-result-day]').first.get_attribute('data-week-result-day')
        l('[data-due=ev]').fill(today);expect(l('[data-due=ev]')).to_have_value(today)
        assert not l('[data-week-result]').count() and not l('[data-week-comparison]').count()
        expect(l('.sw-status')).to_contain_text('Plan się zmienił')
        after_done=exported(p);assert after_done['entries']['ev']['due']==today
        l('[data-study-week]').screenshot(path=str(out/f'{mode}-{width}-recalculate.png'),animations='disabled')
        # Explicit recovery: preserve real completed state after import and browser navigation, never auto-recompute.
        before_counts=len(tr.posted(SW));l('#lab').click();current(p,'lab');p.go_back();current(p,'plan');p.go_forward();current(p,'lab');p.go_back();current(p,'plan')
        assert len(tr.posted(SW))==before_counts and exported(p)==after_done
        perform(p,after_done);assert exported(p)==after_done and len(tr.posted(SW))==before_counts
        # History remains usable; archived comparison is still conscious and independent from plan completion.
        l('[data-week-jump=history]').click();pick(p,0,1);prior=len(tr.posted(PG));send(p)
        assert len(tr.posted(PG))==prior+1 and exported(p)==after_done
        tr.store();assert not tr.errors and not tr.foreign
        print(f'{width}: exact task via week, zero requests until explicit short exercise, A/B remains after reading and short attempt, completion invalidates proposal but not history; native nav/import no replay.',flush=True)
    finally:ctx.close()
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('--mode',choices=['before','after'],default='after');args.add_argument('--width',type=int,nargs='+',default=[320,390,1440]);args.add_argument('--chromium');args.add_argument('--evidence',type=Path,required=True);a=args.parse_args()
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
        try:
            for w in a.width:run(browser,base,w,a.mode,a.evidence)
        finally:browser.close()
