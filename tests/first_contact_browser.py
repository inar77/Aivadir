"""First-contact route audit against real UI, ordinary user actions and local API.
No simulated personal data is imported and no grading logic is overridden.
"""
import argparse,json,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect,sync_playwright
from segments_capture import AUDIT_JS,MEASURE
from workspace_browser import serve

def run(browser,base,w,folder,candidate):
    ctx=browser.new_context(viewport={"width":w,"height":900 if w==1440 else 844},device_scale_factor=1,locale="pl-PL",accept_downloads=True)
    p=ctx.new_page();p.set_default_timeout(12000)
    p.on("dialog",lambda d:d.accept())
    errors=[];foreign=[];bad=[];responses=[];metrics={}
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.on("request",lambda r:foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc!=urlsplit(base).netloc else None)
    p.on("response",lambda r:bad.append((r.status,r.url)) if r.status>=400 else None)
    p.on("response",lambda r:responses.append(r) if r.request.method=="POST" and urlsplit(r.url).path in ("/api/assessment","/api/development") else None)
    bank=ctx.request.get(base+"/api/assessment").json();total=len(bank["samples"])
    def snap(name,detail=None):
        p.evaluate("document.fonts.ready");p.mouse.move(0,0)
        if detail:p.locator(detail).evaluate("(n)=>n.scrollIntoView({block:'start'})")
        else:p.evaluate("scrollTo(0,0)")
        expect(p.locator("nav button.selected")).to_have_count(1)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(w,name)
        flags=p.evaluate(AUDIT_JS);assert not flags,(w,name,flags)
        metrics[name]={"words":p.evaluate(MEASURE),"height":p.evaluate("document.documentElement.scrollHeight"),
            "primary":p.locator("main button.primary:visible").all_text_contents(),"flags":flags}
        p.screenshot(path=str(folder/f"{w}-{name}.png"),full_page=False,animations="disabled")
        p.screenshot(path=str(folder/f"{w}-{name}-full.png"),full_page=True,animations="disabled")
    def latest(path):
        result=next(r for r in reversed(responses) if urlsplit(r.url).path==path)
        assert result.status==200
        return result.json(),result.request.post_data_json
    def report():
        expect(p.locator(".report-segment")).to_be_visible()
        return latest("/api/assessment")
    def dev():
        expect(p.locator(".development-focus")).to_be_visible()
        return latest("/api/development")
    def home():
        p.get_by_role("link",name="Aivadir, strona główna",exact=True).click()
        expect(p.locator("#workspace-dashboard")).to_be_visible()
        expect(p.locator("#studio-actions button")).to_be_visible()
    def export():
        p.locator("#plan").click()
        with p.expect_download() as downloaded:p.locator("#export-plan").click()
        with tempfile.TemporaryDirectory() as d:
            f=Path(d,"sample.json");downloaded.value.save_as(f);return json.loads(f.read_text())
    def start_full():
        p.locator('[data-assessment="new"]').click()
        visited=set()
        for _ in range(total+len(bank["capabilities"])+4):
            if p.locator("[data-action-save]").is_visible(): break
            src=p.locator("[data-source-sample]")
            if src.is_visible():
                sid=src.get_attribute("data-source-sample");assert sid not in visited;visited.add(sid)
                p.locator('input[name=answer][value="0"]').check()
                p.locator('[data-assessment="advance"]').click()
            elif p.locator('[data-assessment="skip"]').is_visible():p.locator('[data-assessment="skip"]').click()
            elif p.locator('[data-assessment="advance"]').is_visible():p.locator('[data-assessment="advance"]').click()
            else:expect(p.locator("[data-action-save]")).to_be_visible();break
        assert visited==set(bank["samples"])
        result,body=report();assert result["attempted"]==total
        return body["answers"]
    try:
        p.goto(base,wait_until="networkidle")
        expect(p.locator("#studio-actions button")).to_be_visible()
        snap("01-home-zero")
        if candidate:
            expect(p.locator("#field-next .field-lead-copy p")).to_have_text(bank["samples"]["limits"]["prompt"])
            expect(p.locator("#field-next .primary")).to_have_count(1)
            expect(p.locator("#studio-actions button")).to_have_class("secondary")
        p.get_by_role("button",name="Przykładowy wynik",exact=True).click()
        sample_report,sample_body=report();assert sample_report["attempted"]>0
        snap("02-exemple")
        if candidate:
            expect(p.locator('.report-controls [data-assessment="begin"]')).to_have_class("primary")
            expect(p.locator(".report-controls [data-open-development]")).to_have_class("secondary")
        p.locator(".report-controls [data-open-development]").click();neutral,neutral_body=dev()
        assert neutral["attempted"]==0 and neutral_body["answers"]=={"samples":{},"behavior":{}}
        assert all(v is None for v in neutral_body["profile"]["skills"].values())
        snap("03-neutral-development")
        if candidate:
            # At 0/20 the CTA now opens a real short sample without an unnecessary homepage detour.
            p.locator("#development-assess").click()
            expect(p.locator("[data-source-sample]")).to_be_visible()
            assert p.locator('input[name=answer]:checked').count()==0
        home()
        p.get_by_role("button",name="Otwórz próbę: kontrola wymiaru").click()
        expect(p.locator("[data-source-sample]")).to_have_attribute("data-source-sample","limits")
        p.locator('input[name=answer][value="2"]').check()
        p.get_by_role("button",name="Podsumuj teraz").click()
        first,first_request=report();assert first["attempted"]==1 and first_request["answers"]["samples"]["limits"]==2
        snap("04-report-partial")
        if candidate:expect(p.locator(".report-next-pane h2")).to_have_text("Ćwiczenia z całego wyniku")
        p.locator(".report-controls [data-open-development]").click()
        partial,partial_request=dev();assert partial["attempted"]==1
        assert partial_request["answers"]==first_request["answers"]
        snap("05-direction-partial")
        if candidate:
            p.locator("#development-assess").click()
            expect(p.locator("[data-source-sample]")).to_be_visible()
            sid=p.locator("[data-source-sample]").get_attribute("data-source-sample");assert sid!="limits"
            p.locator('input[name=answer][value="0"]').check()
            # Last step can go directly to the result; otherwise choose early report.
            early=p.get_by_role("button",name="Podsumuj teraz")
            if early.is_visible():early.click()
            else:p.locator('[data-assessment="advance"]').click()
            second,second_body=report()
            assert second["attempted"]==2 and second_body["answers"]["samples"]["limits"]==2
            assert second_body["answers"]["samples"][sid]==0
            p.locator(".report-controls [data-open-development]").click();dev()
        # A selected direction yields one concrete task and its success criterion.
        target=p.locator(".dev-task-actions [data-development-add]:visible").first
        task=target.get_attribute("data-development-add")
        target.click();expect(p.locator("#myplan .plan-card")).to_be_visible()
        source=export();assert set(source["entries"])=={task};assert len(source["history"]["attempts"])==0
        home()
        p.locator('.field-rail [data-assessment="report"]').click();report()
        full_answers=start_full()
        snap("06-report-complete")
        p.locator(".report-controls [data-open-development]").click()
        complete,complete_body=dev();assert complete["attempted"]==total and complete_body["answers"]==full_answers
        snap("07-direction-complete")
        count_reports=lambda:sum(urlsplit(r.url).path=="/api/assessment" for r in responses)
        reports_before=count_reports()
        if candidate:
            expect(p.locator("#development-assess")).to_have_text("Podsumowanie →")
            p.wait_for_timeout(250)
            assert count_reports()==reports_before,"opening direction unexpectedly requested another report"
        p.locator("#development-assess").click()
        if candidate:
            returned,returned_body=report();assert returned["attempted"]==total
            assert returned_body["answers"]==full_answers
            assert p.locator(".report-segment").is_visible()
            assert count_reports()==reports_before+1,"explicit report click must request exactly one report"
            expect(p.locator('[data-assessment="new"]')).to_be_visible()
            expect(p.locator('[data-assessment="revise"]')).to_be_visible()
        else:expect(p.locator("#workspace-dashboard")).to_be_visible()
        snap("08-return-from-complete")
        final=export();assert final["entries"]==source["entries"] and final["history"]==source["history"]
        assert final["assessment_draft"]["answers"]==full_answers
        assert not errors and not bad and not foreign,(errors,bad,foreign)
        (folder/f"{w}-metrics.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
        print(f"{w}: neutral example, real partial and full path, preserved answers and plan, no errors or overflow.",flush=True)
    finally:ctx.close()
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--chromium");a.add_argument("--checkout",type=Path,required=True)
    a.add_argument("--screenshots",type=Path,required=True);a.add_argument("--candidate",action="store_true");a.add_argument("--width",type=int,action="append",choices=[390,768,1440])
    args=a.parse_args();args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium)
        try:
            for w in args.width or (1440,390,768):run(browser,base,w,args.screenshots,args.candidate)
        finally:browser.close()
