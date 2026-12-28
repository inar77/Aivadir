"""Public UI activity uses pinned payloads; a real API 409 cannot relabel a draft."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from browser_flow import local_server

ROUTES={"/api/assessment","/api/development","/api/career-exploration","/api/custom/match"}


def exercise(browser, url, width, screenshots):
    ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,locale="pl-PL")
    page=ctx.new_page()
    seen, errors = [], []
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("request",lambda r: seen.append((urlsplit(r.url).path,r.post_data_json))
            if r.method=="POST" and urlsplit(r.url).path in ROUTES else None)
    def export():
        page.locator("#plan").click()
        with page.expect_download() as downloaded: page.locator("#export-plan").click()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan.json";downloaded.value.save_as(p);return json.loads(p.read_text())
    def normal(path, action):
        with page.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path==path) as pending:
            action()
        response=pending.value
        assert response.status==200,response.text()
        payload=response.request.post_data_json
        assert payload["bank_version"]==bank["bank_version"] and payload["method_version"]==bank["method_version"],payload
    try:
        page.goto(url,wait_until="networkidle")
        bank=page.request.get(url+"/api/assessment").json()
        page.get_by_role("button",name="Otwórz próbę: kontrola wymiaru").click()
        page.get_by_role("radio",name="C",exact=True).check()
        normal("/api/assessment",lambda:page.get_by_role("button",name="Podsumuj teraz").click())
        expect(page.get_by_text("Twój raport",exact=True)).to_be_visible()
        page.get_by_role("button",name="Zapisz tę próbę w historii").click()
        normal("/api/development",lambda:page.locator("#development-tab").click())
        expect(page.locator("#development-workspace .development-focus")).to_be_visible()
        normal("/api/career-exploration",lambda:page.locator("#career-tab").click())
        expect(page.locator("#career-detail")).to_be_visible()
        page.locator("#custom-tab").click()
        page.locator("#custom-create").click()
        page.locator("#custom-title").fill("Test syntetyczny")
        page.locator("#custom-description").fill("Własna próba obliczeń z tabeli")
        page.locator("#custom-success").fill("Porównane trzy wartości")
        page.locator("#custom-skill").select_option("precision")
        normal("/api/custom/match",lambda:page.locator("#custom-save").click())
        expect(page.locator(".custom-task")).to_be_visible()
        original=export();draft=original["assessment_draft"]
        assert original["version"]==3 and draft["bank_version"]==bank["bank_version"]
        assert draft["answers"]["samples"]["limits"]==2
        # Simulate the same old browser request arriving at a changed deployment:
        # only alter the network pin, let the actual local Python endpoint reject it.
        def stale(route):
            if route.request.method!="POST":
                route.continue_();return
            body=route.request.post_data_json
            assert body["bank_version"]==bank["bank_version"]
            assert body["method_version"]==bank["method_version"]
            body["bank_version"]="synthetic-retired-bank.v1"
            route.continue_(post_data=json.dumps(body),headers={**route.request.headers,"content-type":"application/json"})
        page.route("**/api/career-exploration",stale)
        with page.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/api/career-exploration") as pending:
            page.locator("#career-tab").click()
        assert pending.value.status==409,pending.value.text()
        expect(page.locator("#career-workspace")).to_contain_text("Zestaw prób się zmienił")
        assert page.locator("#career-detail").count()==0
        if screenshots:
            page.screenshot(path=str(screenshots/f"pin-conflict-{width}.png"),animations="disabled")
        assert export()==original,"Conflict silently replaced or erased the draft"
        page.unroute("**/api/career-exploration",stale)
        for route,payload in seen:
            assert {"bank_version","method_version"}<=payload.keys(),(route,payload)
        assert ROUTES<={r for r,_ in seen}
        assert not errors,errors
        print(f"{width}px: 4/4 API pinned, actual 409, exported v3 unchanged",flush=True)
    finally:
        ctx.close()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--chromium");p.add_argument("--screenshots",type=Path);args=p.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with local_server() as base,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for w in (390,768,1440):exercise(browser,base,w,args.screenshots)
        finally:browser.close()
