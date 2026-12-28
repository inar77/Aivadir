"""One real local server, two browser tabs: offline work, delayed replies and isolation."""
import argparse,json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect,Error
from workspace_browser import serve

KEYS={'id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'}
def run(browser,base,width,folder,baseline=False):
    ctx=browser.new_context(viewport={'width':width,'height':900 if width>1000 else 844},accept_downloads=True,locale='pl-PL',has_touch=width<=390)
    a,b=ctx.new_page(),ctx.new_page()
    posts={a:[],b:[]};errors=[];foreign=[];failed=[];dialogs={a:[],b:[]};answers={a:True,b:True}
    def trace(p):
        p.set_default_timeout(12000)
        def request(r):
            if r.url.startswith('http') and urlsplit(r.url).netloc!=urlsplit(base).netloc:foreign.append(r.url)
            if r.method=='POST':posts[p].append((urlsplit(r.url).path,r.post_data_json))
        def dialog(d):
            dialogs[p].append(d.type)
            (d.accept if answers[p] else d.dismiss)()
        p.on('request',request);p.on('requestfailed',lambda r:failed.append((p==a,urlsplit(r.url).path,r.failure)))
        p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',dialog)
    for p in (a,b):trace(p)
    def home(p):
        p.get_by_role('link',name='Aivadir, strona główna',exact=True).click()
        expect(p.locator('#field-next')).to_be_visible()
    def shot(p,name):
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,name)
        if folder:
            p.screenshot(path=str(folder/f'{width}-{name}.png'),animations='disabled')
    def export(p,button='#export-plan',navigate=True):
        if navigate:p.locator('#plan' if button=='#export-plan' else '#custom-tab').click()
        with p.expect_download() as downloaded:p.locator(button).click()
        return json.loads(downloaded.value.path().read_text())
    def board(p,navigate=True):return export(p,'#custom-export',navigate)
    def match(p,ok=True):
        expect(p.locator('#custom-match-status')).to_contain_text('Dopasowanie aktualne' if ok else 'Nie udało się sprawdzić')
    def select_file(p,selector,value):
        p.locator(selector).set_input_files({'name':'test.json','mimeType':'application/json','buffer':json.dumps(value).encode()})
    def configure(p,sector,topic):
        p.goto(base);expect(p.locator('#field-next')).to_be_visible()
        p.locator('#development-tab').click()
        if not p.locator('#development-sector').is_visible():p.locator('#development-filter-toggle').click()
        p.locator('#development-sector').select_option(sector);p.locator('#development-minutes').select_option('60')
        p.locator('[data-development-topic="'+topic+'"]').click();p.locator('#development-apply').click()
        expect(p.locator('.development-focus')).to_be_visible()
    def add_plan(p,tid):
        p.locator('#map').click()
        expect(p.locator('#map-choice:visible,[data-map-choice="'+tid+'"]:visible')).to_be_visible()
        if p.locator('#map-choice').is_visible():p.locator('#map-choice').select_option(tid)
        else:
            p.locator(f'[data-map-choice="{tid}"]').click()
        p.locator(f'[data-add="{tid}"]').click();expect(p.locator(f'.plan-card[data-plan-task="{tid}"]')).to_be_visible()
        expect(p.locator('#plan-summary')).to_contain_text('Ukończono')
    def save_attempt(p,choice):
        home(p);p.get_by_role('button',name='Otwórz próbę: kontrola wymiaru',exact=True).click()
        p.get_by_role('radio',name=choice,exact=True).check()
        p.get_by_role('button',name='Podsumuj teraz').click()
        p.get_by_role('button',name='Zapisz tę próbę w historii').click()
        expect(p.locator('[data-action-save]')).to_be_disabled()
    def task_editor(p,key):
        p.locator('#custom-tab').click();p.locator('#custom-create').click()
        p.locator('#custom-title').fill('Prywatne zadanie '+key)
        p.locator('#custom-description').fill('Trzy odczyty '+key)
        p.locator('#custom-success').fill('Trzy wyniki z jednostkami '+key)
        p.locator('#custom-skill').select_option('precision' if key=='BURSZTYN' else 'planning')
        p.locator('#custom-minutes').fill('30')
    def saved_task(p,key):
        task_editor(p,key);p.locator('#custom-save').click();match(p)
        return board(p,False)
    def expect_hold(p,held):
        for i in range(100):
            if held:return
            p.wait_for_timeout(25)
        raise AssertionError('Request did not reach actual server')
    def late_reply(held):
        r,response=held.pop(0)
        try:r.fulfill(response=response)
        except Error as e:
            # Expected cancellation of an obsolete request by the web client.
            if not any(w in str(e).lower() for w in ('aborted','handled','interception','no resource','canceled','cancelled','closed','invalid')):raise
        finally:response.dispose()
    try:
        # Distinct profile, actual answer and own board in two same-origin tabs.
        configure(a,'industry','robots');save_attempt(a,'C');add_plan(a,'quality')
        a.locator('[data-due=quality]').fill('2001-01-01')
        before_a=export(a,navigate=False);a.locator('#plan-copy-confirm').click()
        own_a=saved_task(a,'BURSZTYN');a.locator('#custom-copy-confirm').click()
        configure(b,'support','supply');save_attempt(b,'A');add_plan(b,'stock')
        b.locator('[data-due=stock]').fill('2099-12-31')
        before_b=export(b,navigate=False);b.locator('#plan-copy-confirm').click()
        own_b=saved_task(b,'KORAL');b.locator('#custom-copy-confirm').click()
        assert before_a['profile']['sector']=='industry' and before_b['profile']['sector']=='support'
        assert before_a['profile']['topics']==['robots'] and before_b['profile']['topics']==['supply']
        assert set(before_a['entries'])=={'quality'} and set(before_b['entries'])=={'stock'}
        assert before_a['assessment_draft']['answers']['samples']['limits']==2
        assert before_b['assessment_draft']['answers']['samples']['limits']==0
        assert before_a['history']['attempts'][0]['attempt_id']!=before_b['history']['attempts'][0]['attempt_id']
        assert own_a['tasks'][0]['id']!=own_b['tasks'][0]['id']
        # A slow real summary response fails after the user has opened the
        # separate week scratchpad. The retry must not reconstruct that panel.
        held=[]
        def hold_summary(r):
            if r.request.method=='POST':held.append((r,r.fetch()))
            else:r.continue_()
        pattern='**/api/plan/summary?*'
        a.route(pattern,hold_summary);a.locator('#plan').click();expect_hold(a,held)
        a.locator('[data-week-open]').click();a.locator('[data-week-task=quality]').check()
        a.locator('[data-week-continue]').click();a.locator('[data-week-include]').check()
        a.locator('[data-week-minutes]').fill('25')
        pending,response=held.pop(0);pending.abort('internetdisconnected');response.dispose()
        a.unroute(pattern,hold_summary)
        if baseline:
            expect(a.locator('#plan-summary')).to_contain_text('Failed to fetch')
            assert not a.locator('#plan-retry-summary').count()
            expect(a.locator('[data-week-minutes]')).to_have_value('25')
            shot(a,'week-no-retry')
            a.locator('#plan').click()
            expect(a.locator('[data-week-minutes]')).to_have_count(0) # Ordinary workaround loses the scratchpad.
            shot(a,'week-redrawn')
        else:
            expect(a.locator('#plan-retry-summary')).to_be_visible()
            expect(a.locator('[data-week-minutes]')).to_have_value('25')
            shot(a,'week-preserved-before-retry')
            a.locator('#plan-retry-summary').click()
            expect(a.locator('#plan-summary')).to_have_text('Ukończono 0 z 1 · Pozostało 15 min · Po terminie: 1')
            expect(a.locator('[data-week-minutes]')).to_have_value('25')
            expect(a.locator('#plan-summary')).to_be_focused()
            shot(a,'week-preserved-after-retry')
        # A local update during a real disconnected session keeps full plan and
        # reports; B can save an own task without a server match.
        a.locator('#plan').click();expect(a.locator('#plan-summary')).to_contain_text('Pozostało')
        task_editor(b,'DODATEK')
        ctx.set_offline(True)
        a.locator('[data-toggle=quality]').click();expect(a.locator('[data-toggle=quality]')).to_have_attribute('aria-pressed','true')
        expect(a.locator('#plan-copy-note')).to_contain_text('Zmiany bez kopii')
        b.locator('#custom-save').click();expect(b.locator('#custom-dialog')).to_be_hidden();match(b,False)
        expect(b.locator('#custom-copy-note')).to_contain_text('Zmiany bez kopii')
        after_a=export(a,navigate=False);after_b=board(b,False)
        assert after_a=={**before_a,'entries':{'quality':{**before_a['entries']['quality'],'done':True}}}
        assert len(after_b['tasks'])==2 and after_b['tasks'][0]==own_b['tasks'][0]
        if baseline:
            expect(a.locator('#plan-summary')).to_contain_text('Failed to fetch')
            assert not a.locator('#plan-retry-summary').count()
            shot(a,'plan-offline-no-retry');shot(b,'board-offline')
        else:
            expect(a.locator('#plan-summary')).to_contain_text('Ukończono 1 z 1')
            expect(a.locator('#plan-summary')).to_contain_text('Plan jest bez zmian')
            expect(a.locator('#plan-retry-summary')).to_be_visible()
            shot(a,'plan-offline-retry');shot(b,'board-offline')
        # Offline import is intentionally unsuccessful; the edited local plan
        # and history must not be overwritten even by a previously valid file.
        select_file(a,'#import-file',before_a)
        expect(a.locator('#notice')).to_contain_text('Bieżące dane są bez zmian')
        assert export(a,navigate=False)==after_a
        select_file(b,'#custom-import-file',own_b)
        expect(b.locator('#custom-operation-status')).to_contain_text('Bieżąca tablica pozostaje bez zmian')
        assert board(b,False)==after_b
        requests_before=sum(path=='/api/plan/summary' for path,_ in posts[a])
        matches_before=sum(path=='/api/custom/match' for path,_ in posts[b])
        ctx.set_offline(False);a.wait_for_timeout(150)
        assert sum(path=='/api/plan/summary' for path,_ in posts[a])==requests_before
        assert sum(path=='/api/custom/match' for path,_ in posts[b])==matches_before
        if baseline:
            a.locator('#plan').click() # Existing workaround redraws whole view.
        else:
            a.locator('#plan-retry-summary').focus();a.keyboard.press('Enter')
        expect(a.locator('#plan-summary')).to_have_text('Ukończono 1 z 1 · Pozostało 0 min')
        if not baseline:expect(a.locator('#plan-summary')).to_be_focused()
        b.locator('#custom-refresh').click();match(b)
        assert export(a,navigate=False)==after_a and board(b,False)==after_b
        shot(a,'plan-reconnected');shot(b,'board-reconnected')
        # Two actual successful summary calls, intentionally deliver the old
        # response last. Local deadline and done flags remain authoritative.
        held=[]
        def hold_once(r):
            if r.request.method=='POST' and not held:
                held.append((r,r.fetch()))
            else:r.continue_()
        pattern='**/api/plan/summary?*'
        a.route(pattern,hold_once)
        a.locator('[data-toggle=quality]').click();expect_hold(a,held)
        a.locator('[data-due=quality]').fill('2099-01-02')
        expect(a.locator('#plan-summary')).to_have_text('Ukończono 0 z 1 · Pozostało 15 min')
        expect(a.locator('#plan-summary')).not_to_contain_text('Po terminie')
        late_reply(held);a.unroute(pattern,hold_once);a.wait_for_timeout(100)
        expect(a.locator('#plan-summary')).not_to_contain_text('Po terminie')
        expected_a=export(a,navigate=False)
        assert expected_a=={**after_a,'entries':{'quality':{**after_a['entries']['quality'],'done':False,'due':'2099-01-02'}}}
        if not baseline:
            # The real server replied to the intercepted request, but the
            # browser receives nothing for ten seconds. An A/B week comparison
            # made while waiting is not discarded by timeout or retry.
            held=[];a.route(pattern,hold_summary);a.bring_to_front();a.locator('#plan').click();expect_hold(a,held)
            a.locator('[data-week-open]').click();a.locator('[data-week-task=quality]').check()
            a.locator('[data-week-continue]').click();a.locator('[data-week-include]').check()
            a.locator('[data-week-minutes]').fill('25');a.locator('[data-week-submit]').click()
            expect(a.locator('[data-week-result]')).to_be_visible()
            a.locator('[data-week-alternative]').click();a.locator('[data-week-minutes]').fill('35')
            a.locator('[data-week-submit]').click();expect(a.locator('[data-week-comparison]')).to_be_visible()
            comparison=a.locator('[data-week-comparison]').inner_text()
            n_week=sum(path=='/api/study-week' for path,_ in posts[a])
            expect(a.locator('#plan-retry-summary')).to_be_visible(timeout=14000)
            expect(a.locator('#plan-summary')).to_contain_text('(w tej karcie)')
            expect(a.locator('[data-week-comparison]')).to_be_visible();assert a.locator('[data-week-comparison]').inner_text()==comparison
            shot(a,'week-ab-after-timeout')
            late_reply(held);a.unroute(pattern,hold_summary)
            a.locator('#plan-retry-summary').click()
            expect(a.locator('#plan-summary')).to_have_text('Ukończono 0 z 1 · Pozostało 15 min')
            expect(a.locator('[data-week-comparison]')).to_be_visible();assert a.locator('[data-week-comparison]').inner_text()==comparison
            assert sum(path=='/api/study-week' for path,_ in posts[a])==n_week
            assert export(a,navigate=False)==expected_a
            a.locator('[data-week-comparison]').scroll_into_view_if_needed();shot(a,'week-ab-after-retry')
            # A syntactically valid but wrong JSON summary is equally unsafe.
            def bad_summary(r):
                real=r.fetch();invalid=real.json();invalid['remaining_minutes']=999
                r.fulfill(response=real,json=invalid);real.dispose()
            a.route(pattern,bad_summary);a.locator('#plan').click()
            expect(a.locator('#plan-retry-summary')).to_be_visible()
            expect(a.locator('#plan-summary')).not_to_contain_text('999')
            expect(a.locator('#next-task')).to_be_hidden()
            a.unroute(pattern,bad_summary);a.locator('#plan-retry-summary').click()
            expect(a.locator('#plan-summary')).to_have_text('Ukończono 0 z 1 · Pozostało 15 min')
        # Actual first-party check, lose internet after loading the Teczka.
        a.locator('#lab').click();a.locator('[data-cbk-enter]').click()
        expect(a.locator('.cbk-hero h2')).to_be_visible()
        a.locator('[data-cbk-id=schedule]').click()
        expect(a.locator('[data-cbk-id=schedule]')).to_have_attribute('aria-pressed','true')
        a.locator('.cbk-pad>summary').click();a.locator('[data-cbk-note=a]').fill('Prywatny brudnopis BURSZTYN')
        a.locator('input[name=cbk-record][value=a]').check();a.locator('[data-cbk-next]').click()
        a.locator('#cbk-number').fill('10');a.locator('[data-cbk-next]').click()
        a.locator('input[name=cbk-decision][value=n3]').check()
        ctx.set_offline(True);a.locator('[data-cbk-next]').click()
        expect(a.locator('.cbk-msg')).to_contain_text('Nie otrzymano wyniku')
        expect(a.locator('[data-cbk-note=a]')).to_have_value('Prywatny brudnopis BURSZTYN')
        expect(a.locator('input[name=cbk-decision][value=n3]')).to_be_checked()
        a.locator('[data-cbk-prev]').click();expect(a.locator('#cbk-number')).to_have_value('10')
        a.locator('[data-cbk-next]').click();expect(a.locator('input[name=cbk-decision][value=n3]')).to_be_checked()
        shot(a,'casebook-offline')
        # B's own draft can be entered while offline, then still be there
        # after a cancelled native close. No unsolicited network requests.
        # Acknowledge the exact last downloaded board first: the subsequent
        # warning is specifically about unsaved editor fields, not board dirt.
        b.locator('#custom-copy-confirm').click()
        expect(b.locator('#custom-copy-note')).to_contain_text('Potwierdzono zapis')
        task_editor(b,'NIEZAPISANY')
        answered_before=len(dialogs[b]);answers[b]=False
        b.close(run_before_unload=True);b.wait_for_timeout(200)
        assert not b.is_closed() and len(dialogs[b])==answered_before+1 and dialogs[b][-1]=='beforeunload'
        expect(b.locator('#custom-title')).to_have_value('Prywatne zadanie NIEZAPISANY')
        answers[b]=True
        ctx.set_offline(False)
        a.locator('[data-cbk-next]').click();expect(a.locator('.cbk-result-title')).to_have_text('Teczka rozwiązana')
        expect(a.locator('[data-cbk-note=a]')).to_have_value('Prywatny brudnopis BURSZTYN')
        shot(a,'casebook-reconnected')
        b.locator('#custom-cancel').click();b.locator('#custom-refresh').click();match(b)
        assert board(b,False)==after_b
        assert export(a)==expected_a
        assert export(b)==before_b
        assert board(a)==own_a and board(b)==after_b
        for p,other,mark in [(a,b,'KORAL'),(b,a,'BURSZTYN')]:
            for path,body in posts[p]:
                assert mark not in json.dumps(body,ensure_ascii=False),('cross-tab prose',path)
                assert 'Prywatny brudnopis' not in json.dumps(body,ensure_ascii=False)
                if path=='/api/custom/match':
                    assert all(t['id'] not in {r['id'] for r in (after_b if other==b else own_a)['tasks']} for t in body['board']['tasks'])
                    assert all(set(t)==KEYS for t in body['board']['tasks'])
                    assert body['profile']['sector']==('industry' if p==a else 'support')
            assert p.evaluate("""async()=>localStorage.length+sessionStorage.length+(await indexedDB.databases()).length+(await caches.keys()).length===0""")
        assert not ctx.cookies() and not errors and not foreign,(errors,foreign)
        assert any('ERR_INTERNET_DISCONNECTED' in (v or '') for _,_,v in failed),failed
        print(f'{width}: two tabs, real disconnected browser, exact saved plan/board and history, casebook scratchpad/answers and retry, cancelled close, stale summary, no cross-tab data or storage; '+('baseline no plan retry' if baseline else 'local summary and retry PASS'),flush=True)
    finally:
        ctx.set_offline(False);ctx.close()
        if folder:(folder/f'{width}-failures.json').write_text(json.dumps(failed,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--checkout',type=Path,default=Path(__file__).resolve().parents[1]);parser.add_argument('--chromium');parser.add_argument('--screenshots',type=Path);parser.add_argument('--width',type=int,action='append');parser.add_argument('--baseline',action='store_true');args=parser.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in args.width or (390,1440):run(browser,url,w,args.screenshots,args.baseline)
        finally:browser.close()
