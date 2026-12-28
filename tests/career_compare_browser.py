"""Voluntary career comparison through the actual app, using the local API and synthetic data.

Run: python tests/career_compare_browser.py --chromium /path/to/chrome --screenshots /tmp/career-compare
The test clicks/uses native controls; it never injects profile state or a report.
"""
import argparse
from itertools import combinations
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
    posts, foreign, bad, errors = [], [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: posts.append(urlsplit(r.url).path) if r.method == "POST" else None)
    page.on("request", lambda r: foreign.append(r.url) if r.url.startswith("http") and urlsplit(r.url).netloc != urlsplit(url).netloc else None)
    page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    page.on("dialog", lambda d: d.accept())
    screenshots = {}
    panel = page.locator("#career-compare-panel")
    choices = [page.locator("#career-compare-0"), page.locator("#career-compare-1")]

    def visit():
        with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/career-exploration") as captured:
            page.locator("#career-tab").click()
        response = captured.value
        assert response.status == 200
        report = response.json()
        expect(page.locator("#career-detail")).to_be_visible()
        return {p["id"]: p for p in report["paths"]}

    def export():
        page.locator("#plan").click()
        with page.expect_download() as downloaded:
            page.locator("#export-plan").click()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "snapshot.json")
            downloaded.value.save_as(path)
            return json.loads(path.read_text(encoding="utf-8"))

    def choose(a, b):
        # A duplicate is not selectable on either side. Use a third real option
        # only when changing between pairs would otherwise temporarily collide.
        if choices[1].input_value() == a:
            choices[1].select_option(next(k for k in bank if k not in {a, b, choices[0].input_value()}))
        choices[0].select_option(a)
        choices[1].select_option(b)
        for side, other in enumerate([b, a]):
            assert choices[side].locator("option:disabled").all_text_contents()
            assert choices[side].locator(f'option[value="{other}"]').evaluate("o=>o.disabled && o.matches(':disabled')")
        expect(choices[1]).to_be_focused()

    def lens(key):
        button = page.locator(f'[data-compare-view="{key}"]')
        button.focus()
        button.press("Enter")
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(button).to_be_focused()

    def keyboard(button):
        button.focus()
        button.press("Enter")

    def snapshot(name):
        page.evaluate("document.fonts.ready")
        page.evaluate("scrollTo(0,0)")
        page.mouse.move(0, 0)
        overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth+1")
        duplicate = page.evaluate("""() => {let ids=[...document.querySelectorAll('[id]')].map(e=>e.id);return ids.filter((id,i)=>ids.indexOf(id)!==i)}""")
        assert not overflow and not duplicate, (width, name, duplicate)
        rect = panel.bounding_box()
        assert rect and rect["width"] > 280
        contrast = page.evaluate(AUDIT_JS)
        assert not contrast, (width, name, contrast)
        page.screenshot(path=str(folder / f"{width}-{name}.png"), full_page=True, animations="disabled")
        screenshots[name] = {"page_width": width, "panel_height": round(rect["height"]), "contrast_flags": contrast}

    def validate_works(a, b, index):
        figures = panel.locator("figure.cc-work")
        assert figures.count() == 2
        for side, pid in enumerate((a, b)):
            figure = figures.nth(side)
            assert figure.get_attribute("data-compare-path") == pid
            assert figure.locator("figcaption").inner_text() == bank[pid]["activities"][index]
            assert figure.locator(".cc-path-head p").inner_text() == bank[pid]["roles"][0]
            art = figure.locator("svg")
            assert art.get_attribute("data-career-art") == pid and art.get_attribute("data-activity-index") == str(index)
            bounds = art.bounding_box()
            assert bounds and bounds["width"] >= 100 and bounds["height"] >= 48, (width, pid, bounds)

    try:
        page.goto(url, wait_until="networkidle")
        # A genuine observed answer, saved history and one planned task act as a
        # tripwire: opening a comparison must not alter any of these.
        page.get_by_role("button", name="Otwórz próbę: kontrola wymiaru").click()
        page.get_by_role("radio", name="C", exact=True).check()
        page.get_by_role("button", name="Podsumuj teraz").click()
        page.get_by_role("button", name="Zapisz tę próbę w historii").click()
        page.locator("[data-assign]:visible").first.click()
        before = export()
        assert len(before["entries"]) == len(before["history"]["attempts"]) == 1

        bank = visit()
        assert len(bank) == 7
        first = next(iter(bank))
        keyboard(page.locator("#career-role-detail summary"))
        keyboard(page.locator("[data-career-activity='2']"))
        keyboard(page.locator("#career-compare-toggle"))
        expect(page.locator(".career-layout")).to_be_hidden()
        expect(panel).to_be_visible()
        assert choices[0].input_value() == first and choices[1].input_value() == ""
        assert panel.locator("[data-compare-example]").count() == 0
        expect(choices[1]).to_be_focused()
        snapshot("wybor")
        after_enter = len(posts)
        # Native choices permit all 21 pairings, neither card sorted by answers.
        pairs_checked = 0
        for a, b in combinations(bank, 2):
            choose(a, b)
            lens("activities")
            for n in range(3):
                control = panel.locator(f'[data-compare-example="{n}"]')
                keyboard(control)
                expect(control).to_be_focused()
                assert panel.locator("[data-compare-example][aria-pressed=true]").count() == 1
                validate_works(a, b, n)
            lens("exercises")
            # Verify returned eligibility/conditions rather than inventing a rating.
            for path_id in (a, b):
                rows = panel.locator(f'[data-compare-path="{path_id}"] li').evaluate_all(
                    """rs=>rs.map(r=>({id:r.dataset.compareExId, eligible:r.dataset.eligible==='true',
                    title:r.querySelector('button span').textContent, origin:r.querySelector('button').dataset.originPath,
                    minutes:r.querySelector('.cc-where b').textContent, location:r.querySelector('.cc-where span').textContent,
                    reason:r.querySelector('.cc-availability').textContent}))""")
                assert len(rows) == len(bank[path_id]["exercises"])
                for row, ex in zip(rows, bank[path_id]["exercises"]):
                    assert row["id"] == ex["id"] and row["origin"] == path_id and row["title"] == ex["title"]
                    assert row["eligible"] == ex["eligible"] and row["minutes"] == str(ex["minutes"]) + " min"
                    assert row["location"] == ("Na miejscu" if ex["onsite"] else "Także zdalnie")
                    assert row["reason"] == ("W Twoich warunkach" if ex["eligible"] else "Poza warunkami: " + " · ".join(ex["blockers"]))
            shared = len({e["id"] for e in bank[a]["exercises"]} & {e["id"] for e in bank[b]["exercises"]})
            assert panel.locator(".cc-overlap").inner_text() == (f"Wspólne ćwiczenia: {shared}." if shared else "Inne ćwiczenia w obu ścieżkach.")
            lens("skills")
            sets = [{s["id"]: s["label"] for s in bank[k]["skills"]} for k in (a, b)]
            rows = panel.locator("tr[data-compare-skill]").evaluate_all(
                """rs=>Object.fromEntries(rs.map(r=>[r.dataset.compareSkill,
                [r.querySelector('[scope=row]').textContent,...[...r.querySelectorAll('td')].map(c=>c.dataset.inCatalog==='true')]]))""")
            assert set(rows) == sets[0].keys() | sets[1].keys()
            for skill, (label, left, right) in rows.items():
                assert label == (sets[0].get(skill) or sets[1][skill])
                assert [left, right] == [skill in s for s in sets]
            pairs_checked += 1
        assert pairs_checked == 21 and len(posts) == after_enter

        # Authored selected comparison: intentionally different work examples.
        choose("quality-control", "energy-monitoring")
        lens("activities")
        snapshot("czynnosci")
        lens("exercises")
        snapshot("cwiczenia")
        lens("skills")
        snapshot("obszary")

        # Cancelling keeps the original path, its open detail and its exact selection.
        keyboard(page.locator("#career-compare-close"))
        expect(panel).to_be_hidden()
        expect(page.locator("#career-compare-toggle")).to_be_focused()
        expect(page.locator("#career-role-detail")).to_have_attribute("open", "")
        expect(page.locator("[data-career-activity='2']")).to_have_attribute("aria-expanded", "true")
        expect(page.locator("#career-detail")).to_have_attribute("data-path-id", first)
        assert len(posts) == after_enter
        # Switching tabs resets the ephemeral pair; exporting proves no plan,
        # history, answers or context changed while all views were inspected.
        assert export() == before
        visit(); keyboard(page.locator("#career-compare-toggle"))
        assert choices[1].input_value() == ""
        choose("quality-control", "energy-monitoring"); lens("exercises")
        unavailable = bank["quality-control"]["exercises"][1]
        assert unavailable["id"] == "bench" and unavailable["eligible"] is False
        keyboard(page.locator('[data-compare-open-ex="bench"][data-origin-path="quality-control"]'))
        expect(panel).to_be_hidden()
        expect(page.locator("#career-detail")).to_have_attribute("data-path-id", "quality-control")
        target = page.locator("#career-practice-detail")
        expect(target).to_have_attribute("data-exercise-id", "bench")
        assert target.locator("[data-career-add]").count() == 0
        expect(page.locator('[data-career-exercise="bench"]')).to_be_focused()
        assert export() == before

        visit(); keyboard(page.locator("#career-compare-toggle"))
        choose("shift-coordination", "logistics-operations"); lens("exercises")
        # The same exercise appears in both paths; follow B specifically.
        keyboard(page.locator('[data-compare-open-ex="stock"][data-origin-path="logistics-operations"]'))
        expect(target).to_have_attribute("data-exercise-id", "stock")
        expect(page.locator("#career-detail")).to_have_attribute("data-path-id", "logistics-operations")
        assert export() == before
        visit(); keyboard(page.locator("#career-compare-toggle"))
        choose("quality-control", "energy-monitoring")
        # The exercise comes only after a deliberate single-path choice.
        keyboard(page.locator('[data-compare-open-path="energy-monitoring"]'))
        expect(page.locator("#career-path-title")).to_be_focused()
        expect(page.locator("#career-detail")).to_have_attribute("data-path-id", "energy-monitoring")
        assert export() == before
        # A new session with a failed public read must not expose stale comparisons.
        page.route("**/api/career-exploration", lambda route: route.abort())
        page.locator("#career-tab").click()
        expect(page.locator("#career-retry")).to_be_visible()
        assert page.locator("#career-compare-toggle").count() == 0
        assert page.locator(".cc-works").count() == 0
        page.unroute("**/api/career-exploration")
        page.locator("#career-retry").click()
        expect(page.locator("#career-compare-toggle")).to_be_visible()
        assert export() == before
        assert not errors and not bad and not foreign, (errors, bad, foreign)
        evidence = {"width": width, "pairs": pairs_checked, "phases": 3, "examples_by_pair": 3,
                    "snapshots_equal": True, "overflow": False, "errors": errors,
                    "unexpected_http": bad, "foreign_requests": foreign, "screens": screenshots}
        (folder/f"{width}-wyniki.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
        print(f"{width}: 21 paired views × 3 real activity examples, exact exercise conditions and scope matrix; explicit/no-write flows, error/retry, focus, contrast and widths passed.", flush=True)
    finally:
        ctx.close()


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--chromium")
    arg.add_argument("--screenshots", type=Path, required=True)
    arg.add_argument("--width", type=int, action="append", choices=[390, 768, 1440])
    args = arg.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    checkout = Path(__file__).resolve().parents[1]
    with serve(checkout) as base, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in args.width or (1440,390,768):
                run(browser, base, w, args.screenshots)
        finally:
            browser.close()
