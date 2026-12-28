"""Actual responsive navigation checks; no backend substitutions."""
from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from browser_flow import local_server

TABS = ("assessment-tab", "development-tab", "career-tab", "lab", "map", "plan", "custom-tab")
PANELS = ("assessment", "development-workspace", "career-workspace", "lab-workspace",
          "results", "myplan", "custom-workspace")


def check(browser, url, width, screenshots):
    context = browser.new_context(viewport={"width": width, "height": 900}, locale="pl-PL")
    page = context.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: foreign.append(request.url)
            if request.url.startswith("http") and urlsplit(request.url).netloc != urlsplit(url).netloc else None)
    try:
        page.goto(url)
        expect(page.locator("#assessment h2").first).to_be_visible(timeout=12000)
        actual = page.locator("nav > button:not(#help)").evaluate_all("(nodes)=>nodes.map(n=>n.id)")
        assert actual == list(TABS), (width, actual)
        positions = page.locator("nav > button:not(#help)").evaluate_all(
            "(nodes)=>nodes.map(n=>{const r=n.getBoundingClientRect();return [n.id,r.x,r.y,r.width,r.height]})")
        ordered = sorted(positions, key=lambda x:(round(x[2]),round(x[1])))
        assert [x[0] for x in ordered] == list(TABS), (width, ordered)
        for id, x, y, w, h in positions:
            assert x >= 0 and x + w <= width + 1 and w > 24 and h >= (44 if width <= 1050 else 35), (width, id, x,y,w,h)
        # Native keyboard focus from the brand should follow the visible main sections.
        page.locator("nav .brand").focus()
        for id in TABS:
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement.id") == id, (width, id)
        # Each main action opens its actual panel and a single current-page marker.
        for id, panel in zip(TABS, PANELS):
            page.locator("#" + id).click()
            expect(page.locator("#" + panel)).to_be_visible(timeout=12000)
            expect(page.locator("#" + id)).to_have_attribute("aria-current", "page")
            assert page.locator('nav button[aria-current="page"]').count() == 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, id)
        page.locator("#assessment-tab").click()
        expect(page.locator("#assessment")).to_be_visible()
        if screenshots:
            page.screenshot(path=str(screenshots / f"nav-{width}.png"), animations="disabled")
        assert not errors, errors
        assert not foreign, foreign
        print(f"{width}px: 7/7 sekcji, kolejność i cele kliknięcia, brak przepełnienia i błędów", flush=True)
    finally:
        context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with local_server() as base, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in (320,390,768,1024,1440,1920):
                check(browser, base, width, args.screenshots)
        finally:
            browser.close()
