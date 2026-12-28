"""Opt-in browser regression for diagrams, evidence inspection and the task→sample link.
Only fictional, explicitly selected answers reach the real local API. No DOM state injection.
Usage: python tests/worksheet_browser.py --checkout . --chromium /path/to/chromium [--screenshots /tmp/shots]
"""
import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from workspace_browser import serve


def run(browser, url, width, folder):
    ctx = browser.new_context(viewport={"width": width, "height": 900 if width == 1440 else 844}, locale="pl-PL")
    p = ctx.new_page()
    errors, calls, external = [], [], []
    p.on("pageerror", lambda error: errors.append(str(error)))
    p.on("request", lambda r: external.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc != urlsplit(url).netloc else None)
    p.on("request", lambda r: calls.append((r.method, urlsplit(r.url).path)) if r.method == "POST" else None)
    bank = ctx.request.get(url + "/api/assessment").json()["samples"]

    def snap(name, target=None):
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, name, "overflow")
        if not folder:
            return
        if target:
            p.locator(target).evaluate("e => e.scrollIntoView({block:'start'})")
        else:
            p.evaluate("scrollTo(0,0)")
        p.mouse.move(0, 0)
        p.locator("#heading").evaluate("n => { if(document.activeElement instanceof HTMLElement)document.activeElement.blur(); }")
        p.screenshot(path=str(folder / f"{width}-{name}.png"), animations="disabled")

    def home():
        p.get_by_role("link", name="Aivadir, strona główna", exact=True).click()
        expect(p.locator("#workspace-dashboard")).to_be_visible()

    def inspect_source(sample_id):
        sample = bank[sample_id]
        host = p.locator("[data-source-sample]")
        expect(host).to_have_attribute("data-source-sample",sample_id)
        expect(host.locator("#as-diagram")).to_be_visible()
        before = len(calls)
        t = host.locator('[data-source-view="table"]')
        t.focus(); t.press("Enter")
        expect(t).to_be_focused(); expect(t).to_have_attribute("aria-pressed","true")
        expect(host.locator("#as-diagram")).to_be_hidden()
        table = host.get_by_role("table")
        expect(table.locator("thead th")).to_have_text(sample["columns"])
        assert [r.locator("th,td").all_inner_texts() for r in table.locator("tbody tr").all()] == sample["rows"]
        d = host.locator('[data-source-view="diagram"]')
        d.focus(); d.press("Space")
        expect(d).to_have_attribute("aria-pressed","true"); expect(d).to_be_focused()
        for row in sample["rows"]:
            for val in row:
                expect(host.locator("#as-diagram")).to_contain_text(val)
        expect(p.locator(".assessment-option-copy")).to_have_text(sample["choices"])
        assert len(calls)==before
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width,sample_id)

    try:
        p.goto(url, wait_until="networkidle")
        p.get_by_role("button", name="Otwórz próbę: kontrola wymiaru").click()
        inspect_source("limits")
        snap("01-kontrola-wymiaru")
        # A specimen is a real input, not a lesson answer key or decorative image.
        before=len(calls)
        figure=p.locator('[data-answer-figure="0"]');figure.focus();figure.press("Enter")
        expect(p.get_by_role("radio",name="A",exact=True)).to_be_checked()
        expect(figure).to_have_attribute("aria-pressed","true")
        p.locator('[data-source-view="table"]').click()
        p.get_by_role("radio",name="C",exact=True).check()
        p.locator('[data-source-view="diagram"]').click()
        expect(p.locator('[data-answer-figure="2"]')).to_have_attribute("aria-pressed","true")
        expect(figure).to_have_attribute("aria-pressed","false")
        assert len(calls)==before
        p.get_by_role("button", name="Dalej").click()
        expect(p.locator("[data-source-sample]")).to_have_attribute("data-source-sample","units")
        p.get_by_role("radio", name="5 g", exact=True).check()
        with p.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/api/assessment") as rec:
            p.get_by_role("button", name="Podsumuj teraz").click()
        report=rec.value.json()
        assert report["attempted"]==2
        precision=p.locator('[data-report-skill="precision"]');precision.click()
        records={r["id"]:r for r in report["review"]}
        assert records["limits"]["correct"] and not records["units"]["correct"]
        detail=p.locator("#report-skill-detail")
        entries=detail.locator("[data-report-case]")
        assert [b.get_attribute("data-report-case") for b in entries.all()]==[k for k,s in bank.items() if s["skill"]=="precision"]
        before=len(calls)
        for key in ["units","receipt_ledger","limits","units"]:
            btn=detail.locator(f'[data-report-case="{key}"]')
            btn.focus();btn.press("Enter")
            expect(btn).to_be_focused();expect(btn).to_have_attribute("aria-pressed","true")
            expect(detail.locator("[data-report-case][aria-pressed=true]")).to_have_count(1)
            reader=detail.locator("#report-sample-reading")
            expect(reader).to_have_attribute("data-case-id",key);expect(reader).to_contain_text(bank[key]["question"])
            if key in records:
                expect(reader).to_contain_text(records[key]["choice"])
                reader.locator("summary").click();expect(reader.locator(".as-case-explain p")).to_have_text(records[key]["explanation"])
            else:
                expect(reader).to_contain_text("Bez odpowiedzi");expect(reader.locator("details")).to_have_count(0)
        assert before==len(calls)
        snap("02-raport" if width!=390 else "02-raport-detal", "#report-skill-detail" if width==390 else None)
        p.locator("#development-tab").click();unit=p.locator(".development-focus");expect(unit).to_be_visible()
        # If recommendations initially focus elsewhere, choose the actual
        # precision task through its map, never by injecting a focus ID.
        pg=p.locator('.dm-route[data-map-skill="precision"] .dm-node')
        if pg.count():pg.first.click()
        dest=unit.locator("[data-direction-sample]")
        expect(dest.first).to_be_visible()
        sample_ids=[b.get_attribute("data-direction-sample") for b in dest.all()]
        active_direction=p.locator(".dm-route--active").get_attribute("data-map-skill")
        assert sample_ids==[k for k,s in bank.items() if s["skill"]==active_direction]
        assert [b.get_attribute("data-direction-sample") for b in dest.all() if b.locator("i.answered").count()]==[key for key in sample_ids if key in records]
        snap("03-kierunek", ".dev-proof-strip" if width==390 else None)
        focused=unit.get_attribute("data-direction-id")
        p.locator('[data-development-stage="2"]').click()
        next_id=next(i for i in sample_ids if i not in records)
        b=unit.locator(f'[data-direction-sample="{next_id}"]');b.focus();b.press("Enter")
        expect(p.locator("[data-source-sample]")).to_have_attribute("data-source-sample",next_id)
        expect(p.locator('#assessment-tab')).to_have_attribute('aria-current','page')
        expect(p.locator("#assessment input:checked")).to_have_count(0)
        # Re-open the exact selected task *and* stage via the ordinary UI.
        p.locator("[data-return-to-task]").click()
        expect(p.locator(".development-focus")).to_have_attribute("data-direction-id",focused)
        expect(p.locator('[data-development-stage="2"]')).to_have_attribute("aria-selected","true")
        home()
        p.get_by_role("button",name="Otwórz próbę: kontrola wymiaru").click()
        p.get_by_role("button",name="Podsumuj teraz").click()
        expect(p.locator(".report-segment")).to_be_visible()
        # All 20 source views through a real report→domain→exercise path.
        visited = []
        for skill in dict.fromkeys(s["skill"] for s in bank.values()):
            ids = [k for k,s in bank.items() if s["skill"]==skill]
            p.locator(f'[data-report-skill="{skill}"]').click()
            p.locator(f'[data-report-case="{ids[0]}"]').click();p.locator(f'#report-skill-detail [data-quick="{ids[0]}"]').click()
            for sample_id in ids:
                inspect_source(sample_id)
                if width==1440 and sample_id in ("cycle","flow","handover_branch"):snap("04-"+sample_id)
                if sample_id=="cycle":
                    before=len(calls)
                    p.get_by_role("button",name="Wybierz etap: Pobranie").click()
                    expect(p.get_by_role("radio",name="Pobranie",exact=True)).to_be_checked()
                    expect(p.get_by_role("button",name="Wybierz etap: Pobranie")).to_have_attribute("aria-pressed","true")
                    assert len(calls)==before
                visited.append(sample_id)
                p.locator('#assessment [data-assessment="skip"]').click()
            expect(p.locator(".report-segment")).to_be_visible()
        assert set(visited)==set(bank) and len(visited)==len(bank)
        assert not errors and not external,(errors,external)
        print(f"{width}px: {len(visited)} exact bank worksheets; personal review of correct/wrong/unanswered records; matched development→sample link; keyboard, no foreign requests or overflow",flush=True)
    finally:
        ctx.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout",type=Path,required=True)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots",type=Path)
    parser.add_argument("--width",type=int,choices=(390,768,1440),action="append")
    args=parser.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with serve(args.checkout.resolve()) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in args.width or (1440,768,390):run(browser,url,width,args.screenshots)
        finally:browser.close()
