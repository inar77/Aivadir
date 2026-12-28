"""Porównanie własnych zapisów przez publiczny interfejs. Tylko fikcyjne dane.
python tests/progress_browser.py [--chromium ŚCIEŻKA] [--screenshots KATALOG]
"""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from browser_flow import local_server
from playwright.sync_api import expect, sync_playwright

SKILLS = ("diagnosis", "precision", "planning", "handover", "systems")
BANK, METHOD = "work-samples.v2", "evidence.v2"
PATH = "/api/learning-progress"
EARLIER = [(4, 2), (1, 1), (4, 4), (0, 0), (1, 0)]
LATER = [(4, 4), (3, 2), (4, 3), (0, 0), (2, 0)]


def record(n, counts, bank=BANK, method=METHOD):
    return {"attempt_id": str(UUID(int=n, version=4)), "saved_at": f"2026-12-{n:02d}T09:00:00.000Z",
            "bank_version": bank, "method_version": method,
            "skills": [{"id": key, "label": "Archiwalny opis " + key, "attempted": attempted, "correct": correct, "total": 4}
                       for key, (attempted, correct) in zip(SKILLS, counts)]}


def public_export(page):
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Pobierz plik").click()
    return json.loads(Path(downloaded.value.path()).read_text(encoding="utf-8"))


def public_import(page, archive):
    previous_history = page.locator("#history-section").element_handle()
    with page.expect_response(lambda r: r.request.method == "POST" and urlsplit(r.url).path == "/api/plan/restore-v3"):
        page.locator("#import-file").set_input_files({
            "name": "moje-podsumowania.json", "mimeType": "application/json",
            "buffer": json.dumps(archive, ensure_ascii=False).encode("utf-8")})
    # Repeated successful imports have the same notice. Wait for the actual
    # replacement render, not a notification left over from the previous one.
    page.wait_for_function("(old) => !old.isConnected", arg=previous_history)
    previous_history.dispose()
    expect(page.locator("#notice")).to_contain_text("Wczytano")


def pick(page, a, b):
    if page.locator("[data-progress-open]").is_visible():
        page.locator("[data-progress-open]").click()
    elif page.locator("[data-progress-change]").is_visible():
        page.locator("[data-progress-change]").click()
    page.locator("[data-progress-before]").select_option(str(a))
    page.locator("[data-progress-after]").select_option(str(b))


def send(page):
    page.locator("[data-progress-submit]").click()
    expect(page.locator("[data-progress-result]")).to_be_visible()


def select_skill(page, id):
    if page.locator("[data-progress-mobile]").is_visible():
        page.locator("[data-progress-mobile]").select_option(id)
    else:
        page.locator(f'[data-progress-skill="{id}"]').click()
    expect(page.locator(f'[data-progress-detail="{id}"]')).to_be_visible()


def screenshot(page, path, width, name):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"nadmiar szerokości: {name}"
    root = page.locator("[data-progress]")
    assert root.evaluate("e => e.scrollWidth <= e.clientWidth+1"), name
    if path:
        root.scroll_into_view_if_needed()
        root.screenshot(path=str(path / f"{width}-porownanie-{name}.png"))


def exercise(browser, url, width, screenshots):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
    page = ctx.new_page()
    page.set_default_timeout(6500)
    errors, requests, nonlocal_requests = [], [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.accept())

    def observe(request):
        parsed = urlsplit(request.url)
        if parsed.scheme.startswith("http") and parsed.netloc != urlsplit(url).netloc:
            nonlocal_requests.append(request.url)
        if request.method == "POST" and parsed.path == PATH:
            requests.append(request.post_data_json)

    page.on("request", observe)
    try:
        page.goto(url, wait_until="networkidle")
        page.locator("#plan").click()
        archive = public_export(page)
        assert not archive["history"]["attempts"]
        expect(page.locator("[data-progress]")).to_have_count(0)
        first = record(1, EARLIER)
        second = record(2, LATER)
        # This locally imported label and retired archive ID must not leave the browser.
        for rec in (first, second):
            rec["skills"].append({"id": "retired-local", "label": "Nazwa prywatna", "attempted": 1, "correct": 1, "total": 2})
        old_a, old_b = record(3, EARLIER, bank="work-samples.v1"), record(4, LATER, bank="work-samples.v1")
        changed_scope = record(5, LATER)
        changed_scope["skills"][0]["total"] = 6
        changed_scope["skills"] = changed_scope["skills"][:-1]
        archive["history"]["attempts"] = [first]
        public_import(page, archive)
        expect(page.locator("[data-progress]")).to_contain_text("Po zapisaniu drugiego")
        expect(page.locator("[data-progress-open]")).to_have_count(0)
        archive["history"]["attempts"] = [first, second, old_a, old_b, changed_scope]
        public_import(page, archive)
        assert not requests
        page.locator("[data-progress-open]").click()
        expect(page.locator("[data-progress-before]")).to_have_value("")
        expect(page.locator("[data-progress-after]")).to_be_disabled()
        expect(page.locator("[data-progress-submit]")).to_be_disabled()
        # First confirm is deliberate; no network from import, opening, selecting or cancel.
        pick(page, 0, 1)
        assert not requests
        screenshot(page, screenshots, width, "wybor")
        page.locator("[data-progress-picker]").get_by_role("button", name="Zamknij").click()
        assert not requests
        pick(page, 0, 1)
        send(page)
        assert len(requests) == 1
        data = requests[0]
        assert set(data) == {"previous", "current"}
        for k, expected_rec in (("previous", first), ("current", second)):
            source = data[k]
            assert set(source) == {"bank_version", "method_version", "skills"}
            assert source["bank_version"] == BANK and source["method_version"] == METHOD
            assert [r["id"] for r in source["skills"]] == list(SKILLS)
            assert all(set(r) == {"id", "attempted", "correct", "total"} for r in source["skills"])
            assert source["skills"] == [{k:v for k,v in row.items() if k != "label"} for row in expected_rec["skills"][:-1]]

        panel = page.locator("[data-progress-detail]")
        expect(panel.locator("figcaption")).to_have_text("Trafne odpowiedziRóżnica: +2")
        expect(panel.locator(".pg-value")).to_have_text(["2","4"])
        screenshot(page, screenshots, width, "pelny")
        panel.get_by_text("Dane i sposób odczytu").click()
        expect(panel.locator("dd")).to_have_text(["Wykonane: 4 z 4 · trafne: 2", "Wykonane: 4 z 4 · trafne: 4"])
        select_skill(page, "precision")
        expect(panel.locator("figcaption")).to_have_text("Wykonane próbyRóżnica: +2")
        expect(panel.locator(".pg-value")).to_have_text(["1","3"])
        expect(panel).to_contain_text("nie trafność")
        screenshot(page, screenshots, width, "czesciowy")
        select_skill(page, "planning")
        expect(panel.locator("figcaption")).to_contain_text("−1")
        select_skill(page, "handover")
        expect(panel.locator("[data-progress-unanswered]")).to_contain_text("Brak odpowiedzi w obu zapisach")
        expect(panel.locator(".pg-axis")).to_have_count(0)
        expect(panel).to_contain_text("To nie jest wynik 0 punktów")
        assert len(requests) == 1
        # The next action opens on a concrete exercise, through public JS, no answers injected.
        select_skill(page, "diagnosis")
        panel.locator('[data-progress-next="diagnosis-delay"]').click()
        expect(page.locator('#practice-select')).to_have_value("diagnosis-delay")
        expect(page.locator('#practice-variant')).to_have_value("0")
        page.locator("#plan").click()
        assert public_export(page)["history"] == archive["history"]

        pick(page, 1, 2); send(page)
        assert requests[-1]["current"]["bank_version"] not in (BANK,"work-samples.v1")  # old tokens are anonymized
        expect(panel).to_contain_text("Różne wersje zapisów")
        expect(panel.locator(".pg-axis")).to_have_count(0)
        screenshot(page, screenshots, width, "nieporownywalny")
        panel.locator('[data-progress-next="diagnosis"]').click()
        expect(page.locator("#assessment")).to_be_visible()
        expect(page.get_by_role("radio").first).to_be_visible()
        page.locator("#plan").click()
        pick(page, 2, 3); send(page)
        expect(panel).to_contain_text("Wcześniejszy zestaw")
        expect(panel.locator(".pg-axis")).to_have_count(0)
        pick(page, 1, 4); send(page)
        expect(panel).to_contain_text("Inny zakres prób")
        select_skill(page, "systems")
        panel.get_by_text("Dane i sposób odczytu").click()
        expect(panel.locator("dd").last).to_have_text("Brak obszaru w zapisie")
        assert len(requests) == 4

        def bad_response(route):
            res = route.fetch()
            wrong = res.json()
            wrong["rows"][0]["delta_correct"] = 99
            route.fulfill(status=200, json=wrong)

        page.route("**" + PATH, bad_response)
        pick(page, 0, 1)
        page.locator("[data-progress-submit]").click()
        expect(page.locator("[data-progress] [role=status]")).to_contain_text("Nie udało się potwierdzić")
        expect(page.locator("[data-progress-result]")).to_have_count(0)
        page.unroute("**" + PATH, bad_response)
        send(page)
        assert len(requests) == 6
        # Fresh explicit choice is required when the previous calculation is abandoned.
        held = []
        page.route("**" + PATH, lambda route: held.append(route))
        pick(page, 0, 1)
        page.locator("[data-progress-submit]").click()
        expect(page.locator("[data-progress] [role=status]")).to_contain_text("Porównuję")
        page.locator("#assessment-tab").click()
        expect(page.locator("#myplan")).to_be_hidden()
        page.wait_for_function("document.querySelector('#myplan').hidden")
        assert len(held) == 1
        held[0].fulfill(status=200, json={})
        page.unroute("**" + PATH)
        page.locator("#plan").click()
        expect(page.locator("[data-progress-open]")).to_be_visible()
        expect(page.locator("[data-progress-result]")).to_have_count(0)
        assert len(requests) == 7
        assert public_export(page)["history"] == archive["history"]  # transitions didn't change learner records
        # Editable archive: same timestamp and arbitrary old version identifiers
        # are valid, but are neither new chronology nor server-bound free text.
        pair=[record(6, EARLIER, bank="PRIVATE-archive-token", method="PRIVATE-method-token"),
              record(7, LATER, bank="PRIVATE-archive-token", method="PRIVATE-method-token")]
        pair[1]["saved_at"]=pair[0]["saved_at"]
        archive["history"]["attempts"]=pair
        public_import(page,archive)
        pick(page,0,1)
        expect(page.get_by_role("combobox",name="Pierwszy zapis",exact=True)).to_have_value("0")
        expect(page.get_by_role("combobox",name="Drugi zapis",exact=True)).to_have_value("1")
        send(page)
        payload=json.dumps(requests[-1])
        assert "PRIVATE" not in payload and requests[-1]["previous"]["bank_version"]==requests[-1]["current"]["bank_version"]
        panel.get_by_text("Dane i sposób odczytu").click()
        expect(panel).to_contain_text("Czas zapisu jest identyczny")
        assert "Wcześniejszy zestaw" in panel.inner_text()
        pair[1]["method_version"]="OTHER-PRIVATE-method"
        public_import(page,archive)
        pick(page,0,1); send(page)
        payload=json.dumps(requests[-1])
        assert "PRIVATE" not in payload and requests[-1]["previous"]["method_version"]!=requests[-1]["current"]["method_version"]
        expect(panel).to_contain_text("Różne wersje zapisów")
        assert page.evaluate("localStorage.length + sessionStorage.length") == 0
        assert not ctx.cookies() and not errors and not nonlocal_requests, (errors, nonlocal_requests)
        print(f"OK {width}: świadomy wybór → liczniki, zakresy, oba CTA, naprawa odpowiedzi, powrót i prywatność", flush=True)
    finally:
        ctx.close()


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--chromium")
    p.add_argument("--screenshots", type=Path)
    p.add_argument("--width", nargs="+", type=int, default=[390,768,1440])
    args = p.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with local_server() as base, sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=args.chromium or None)
        try:
            for width in args.width:
                exercise(browser, base, width, args.screenshots)
        finally:
            browser.close()
