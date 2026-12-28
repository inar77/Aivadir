"""Actual map controls + local API. Synthetic data only.
Run: python tests/map_refinement_browser.py --chromium /path/to/chrome --screenshots /tmp/map
"""
import argparse
import json
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from segments_capture import AUDIT_JS
from workspace_browser import serve


def run(browser, url, width, folder):
    ctx = browser.new_context(viewport={"width": width, "height": 900 if width == 1440 else 844},
                              locale="pl-PL", device_scale_factor=1, accept_downloads=True)
    page = ctx.new_page()
    page.set_default_timeout(10000)
    posts, foreign, bad, errors, records = [], [], [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: posts.append(urlsplit(r.url).path) if r.method == "POST" else None)
    page.on("request", lambda r: foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc != urlsplit(url).netloc else None)
    page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    page.on("response", lambda r: records.append(r) if r.request.method == "POST" and urlsplit(r.url).path == "/api/suggest" else None)
    page.on("dialog", lambda d: d.accept())
    capture_data = {}
    panel = page.locator("#results")
    summary = page.locator("#pm-map-availability")
    ready = page.locator("#results[aria-busy=false]")

    def snapshot(name):
        page.evaluate("document.fonts.ready")
        page.evaluate("scrollTo(0,0)")
        page.mouse.move(0, 0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, name, "overflow")
        duplicate = page.evaluate("""() => {let ids=[...document.querySelectorAll('[id]')].map(e=>e.id);return ids.filter((id,i)=>ids.indexOf(id)!==i)}""")
        assert not duplicate, (width, name, duplicate)
        flags = page.evaluate(AUDIT_JS)
        assert not flags, (width, name, flags)
        capture_data[name] = {"height": page.evaluate("document.documentElement.scrollHeight"), "contrast_flags": flags}
        page.screenshot(path=str(folder / f"{width}-{name}.png"), full_page=True, animations="disabled")

    def status():
        expect(ready).to_be_visible()
        response = records[-1]
        assert response.status == 200 and "/api/suggest" in response.url
        return response.json(), response.request.post_data_json

    def validate(report, source):
        data = report["items"]
        ids = panel.locator("[data-map-choice]").evaluate_all("ns=>ns.map(n=>n.dataset.mapChoice)")
        assert ids == [item["id"] for item in data]
        groups = summary.locator("[data-fit-kind]").evaluate_all("ns=>Object.fromEntries(ns.map(n=>[n.dataset.fitKind,+n.querySelector('b').textContent]))")
        counts = {"available": len(ids), "time": report["excluded"]["time"], "site": report["excluded"]["site"]}
        counts["sector"] = total - sum(counts.values())
        assert groups == {k:v for k,v in counts.items() if v or k=="available"}, (source, groups, counts)
        strip = summary.locator(".pm-fit-strip i").evaluate_all("ns=>Object.fromEntries(ns.map(n=>[n.dataset.fit,+n.style.flexGrow]))")
        assert strip == {k:v for k,v in counts.items() if v}
        assert all(t["minutes"] <= source["minutes"] and (source["onsite"] or not t["onsite"]) for t in data)
        if not data:
            expect(panel.get_by_role("heading", name="Brak zadań w tym zakresie")).to_be_visible()
            assert panel.locator("[data-add],[data-test],[data-explain]").count() == 0
            return
        selected = panel.locator("[data-map-choice][aria-pressed=true]").get_attribute("data-map-choice")
        item = next(t for t in data if t["id"] == selected)
        expect(panel.locator(".pm-inspector h2")).to_have_text(item["title"])
        time = panel.locator(".pm-time-fit")
        expect(time).to_have_attribute("data-task-minutes", str(item["minutes"]))
        expect(time).to_have_attribute("data-available-minutes", str(source["minutes"]))
        scale = time.locator(".pm-time-scale i").evaluate_all("ns=>ns.map(n=>({weight:+n.style.flexGrow,width:n.getBoundingClientRect().width}))")
        assert [x["weight"] for x in scale] == [item["minutes"], source["minutes"]-item["minutes"]]
        actual_ratio=scale[0]["width"]/sum(x["width"] for x in scale)
        assert abs(actual_ratio-item["minutes"]/source["minutes"])<.008, (width, scale, actual_ratio)
        expect(time.locator(".pm-location")).to_have_text("Na miejscu" if item["onsite"] else "Także zdalnie")
        assert panel.locator(".pm-map-fit-info .pm-topic").all_text_contents()[:len(item["interests"])] == item["interests"]
        expect(panel.locator(".pm-map-fit-info dt").nth(1)).to_have_text("Obszary ćwiczenia")
        expect(panel.locator(".pm-map-fit-info dd").nth(1)).to_have_text(", ".join(item["needs"]))
        assert not page.evaluate("document.documentElement.scrollWidth > innerWidth+1"), source
        return counts

    def change(selector, value, check=False):
        control = page.locator(selector)
        same = control.is_checked()==value if check else control.input_value()==value
        if same:
            return status()
        control.focus()
        with page.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/api/suggest"):
            control.set_checked(value) if check else control.select_option(value)
        expect(ready).to_be_visible()
        expect(control).to_be_focused()
        return status()

    def choose(id):
        mobile = page.locator("#map-choice")
        button = page.locator(f'[data-map-choice="{id}"]')
        if mobile.is_visible():
            mobile.focus();mobile.select_option(id)
            expect(mobile).to_be_focused()
        else:
            button.focus();button.press("Enter");expect(button).to_be_focused()
        expect(button).to_have_attribute("aria-pressed", "true")

    def export():
        page.locator("#plan").click()
        with page.expect_download() as downloaded:
            page.locator("#export-plan").click()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "snapshot.json");downloaded.value.save_as(path)
            return json.loads(path.read_text(encoding="utf-8"))

    def wait_count(arr, n):
        for i in range(100):
            if len(arr)>=n:return
            page.wait_for_timeout(20)
        raise AssertionError(f"Only {len(arr)} of {n} expected requests")

    try:
        page.goto(url, wait_until="networkidle")
        total = len(ctx.request.get(url + "/api/catalog").json()["tasks"])
        page.locator("#map").click()
        neutral, context = status()
        assert total == 8
        validate(neutral, context)
        snapshot("neutral")
        # Every combination of real hard controls. No fabricated availability;
        # compare exact current result and proportions against returned JSON.
        combinations = 0
        for sector in ("all","industry","energy","support"):
            change("#sector", sector)
            for minutes in ("15","30","45","60"):
                change("#minutes", minutes)
                for onsite in (False,True):
                    report,source=change("#onsite", onsite, check=True)
                    validate(report,source)
                    combinations += 1
        assert combinations==32
        change("#sector","all");change("#minutes","30");report,source=change("#onsite",False,check=True)
        validate(report,source);choose("solar");validate(report,source);snapshot("filtered-solar")
        # Preferences have their real API effect only on ordering.
        ids_before={t["id"] for t in report["items"]};excluded_before=report["excluded"]
        page.locator("#edit").click()
        with page.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/api/suggest"):
            page.locator("#fields > details").first.locator("summary").click()
            page.locator('[data-topic="energy"]').click()
        revised,source=status();validate(revised,source)
        assert set(t["id"] for t in revised["items"])==ids_before and revised["excluded"]==excluded_before
        assert "Energia" in next(t for t in revised["items"] if t["id"]=="solar")["interests"]
        page.locator("#edit").click();choose("solar")
        snapshot("preferences")
        page.locator("[data-explain=solar]").click()
        expect(page.locator("#dialog")).to_be_visible()
        expect(page.locator("#body")).to_contain_text("nie z wyników prób pracy")
        expect(page.locator("#body")).to_contain_text("Deklarowany poziom")
        page.locator("#close").click()

        # Deliberately hold responses from two different filter updates.
        # Neither the previous exercises nor a late older result stay actionable.
        held=[]
        def hold(route):held.append(route)
        page.route("**/api/suggest", hold)
        page.locator("#sector").select_option("energy");wait_count(held,1)
        expect(panel).to_have_attribute("aria-busy","true")
        assert panel.locator("[data-test],[data-add],[data-map-choice]").count()==0
        page.locator("#sector").select_option("industry");wait_count(held,2)
        assert panel.locator("[data-test],[data-add],[data-map-choice]").count()==0
        held[1].fulfill(response=held[1].fetch())
        expect(ready).to_be_visible()
        current,current_source=status();assert current_source["sector"]=="industry";validate(current,current_source)
        held[0].fulfill(response=held[0].fetch())
        page.wait_for_timeout(120)
        validate(current,current_source)
        page.unroute("**/api/suggest",hold)
        # Malformed response is an error, not fake availability.
        page.route("**/api/suggest",lambda route:route.fulfill(status=200, json={"items":[],"excluded":{"time":-1,"site":0}}))
        page.locator("#sector").select_option("energy")
        expect(page.locator("#pm-retry-suggest")).to_be_visible()
        assert panel.locator("[data-map-choice],[data-test],[data-add]").count()==0
        page.unroute("**/api/suggest")
        page.locator("#pm-retry-suggest").click()
        report,source=status();validate(report,source)
        choose("solar");preplan=export()
        assert preplan["entries"]=={} and preplan["history"]["attempts"]==[]
        page.locator("#map").click();expect(panel.locator(".pm-inspector")).to_be_visible()
        choose("solar");panel.locator("[data-add=solar]").click()
        expect(page.locator("#myplan")).to_be_visible()
        after=export();assert set(after["entries"])=={"solar"};assert after["profile"]==preplan["profile"]
        assert after["assessment_draft"]==preplan["assessment_draft"] and after["history"]==preplan["history"]
        page.locator("#map").click();choose("solar")
        expect(panel.locator("[data-add=solar]")).to_have_text("Zobacz w planie")
        expect(panel.locator('[data-map-choice=solar]')).to_have_attribute("aria-label","Analiza produkcji PV, Energetyka, 30 min, w planie")
        panel.locator("[data-add=solar]").click();assert export()["entries"]==after["entries"]

        # A valid imported one-minute limit exposes the empty state. The action
        # only focuses the time control; the user decides whether to change it.
        imported=json.loads(json.dumps(after));imported["profile"]["minutes"]=1
        with tempfile.TemporaryDirectory() as temp:
            source_file=Path(temp,"minute.json");source_file.write_text(json.dumps(imported),encoding="utf-8")
            page.locator("#import-file").set_input_files(str(source_file))
            expect(page.locator("#notice")).to_contain_text("Wczytano")
            page.locator("#map").click();report,source=status();validate(report,source)
            snapshot("empty")
            page.locator('[data-map-adjust="minutes"]').click()
            expect(page.locator("#minutes")).to_be_focused();assert page.locator("#minutes").input_value()=="1"
            report,source=change("#minutes","30");validate(report,source)
        assert not errors and not bad and not foreign, (errors,bad,foreign)
        evidence={"width":width,"filter_combinations": combinations, "late_response_ignored":True, "no_plan_mutation_without_click":True,
                  "errors":errors,"bad_http":bad,"foreign":foreign,"screens":capture_data}
        (folder/f"{width}-wyniki.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
        print(f"{width}: 32 filter combinations + exact API counts/time, stale guard, no accidental add, retry/import, keyboard, contrast/screens passed.",flush=True)
    finally:
        ctx.close()


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--chromium")
    arg.add_argument("--screenshots",type=Path,required=True)
    arg.add_argument("--width",type=int,action="append",choices=[390,768,1440])
    args=arg.parse_args();args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(Path(__file__).resolve().parents[1]) as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in args.width or (1440,390,768):run(browser,base,w,args.screenshots)
        finally:browser.close()
