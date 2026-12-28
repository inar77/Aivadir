"""Opcjonalny E2E: python tests/browser_flow.py (Playwright + Chromium)."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen


@contextmanager
def local_server():
    # Keep the test local, even if the user's current shell points to a different deploy.
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host",
                           "127.0.0.1", "--port", str(port), "--no-access-log"], cwd=root) as process:
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Lokalny serwer nie uruchomił się.")
                try:
                    with urlopen(f"{url}/api/health", timeout=1) as response:
                        if json.load(response) == {"status": "ok"}:
                            break
                except (TimeoutError, URLError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Lokalny serwer nie odpowiedział na czas.")
            yield url
        finally:
            process.terminate()


def exercise_browser(browser, base_url, width, download_dir, screenshots):
    from playwright.sync_api import expect

    errors, requests, nonlocal_requests = [], [], []
    saved_path = download_dir / f"plan-{width}.json"
    context = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(12000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("dialog", lambda dialog: dialog.accept())

    def observe(request):
        if request.url.startswith("http") and urlsplit(request.url).netloc != urlsplit(base_url).netloc:
            nonlocal_requests.append(request.url)
        if request.method == "POST":
            requests.append((urlsplit(request.url).path, request.post_data_json))

    page.on("request", observe)

    def layout(label):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), label
        if screenshots:
            page.screenshot(path=str(screenshots / f"{width}-{label}.png"), full_page=True)

    def export():
        with page.expect_download() as downloaded:
            page.get_by_role("button", name="Pobierz plik").click()
        downloaded.value.save_as(saved_path)
        return json.loads(saved_path.read_text(encoding="utf-8"))

    try:
        page.goto(base_url, wait_until="networkidle")
        page.get_by_role("button", name="Przykładowy wynik").click()
        expect(page.get_by_text("Raport przykładowy", exact=True)).to_be_visible()
        assert page.locator("[data-action-save]").count() == 0
        page.get_by_role("button", name="Pracownia", exact=True).click()
        page.get_by_role("button", name="Otwórz próbę: kontrola wymiaru").click()
        expect(page.get_by_role("radio", name="C", exact=True)).to_be_visible()
        layout("proba")
        # Cz. C przekracza zakres tolerancji, a żadna odpowiedź nie została
        # jeszcze udzielona, dopóki użytkownik nie wybierze opcji.
        page.get_by_role("radio", name="C", exact=True).check()
        page.get_by_role("button", name="Podsumuj teraz").click()
        page.get_by_text("Sprawdź rozwiązania prób", exact=False).click()
        expect(page.get_by_text("Trafna odpowiedź: C", exact=True)).to_be_visible()
        page.get_by_role("button", name="Zapisz tę próbę w historii").click()
        expect(page.get_by_role("button", name="Zapisano w historii")).to_be_disabled()
        layout("raport")
        page.locator("[data-assign]:visible").first.click()
        expect(page.get_by_role("heading", name="Historia prób")).to_be_visible()
        expect(page.locator("#plan-summary")).to_contain_text("0 z 1")
        page.locator("[data-toggle]").click()
        expect(page.locator("#plan-summary")).to_contain_text("1 z 1")
        original = export()
        assert original["version"] == 3 and len(original["entries"]) == 1
        attempt, = original["history"]["attempts"]
        assert sum(row["correct"] for row in attempt["skills"]) == 1
        assert sum(row["attempted"] for row in attempt["skills"]) == 1
        assert not context.cookies()

        # Odświeżenie naprawdę kasuje dane w pamięci, a import własnego pliku
        # odtwarza plan i historyczny wynik bez przesłania archiwum do API.
        page.reload(wait_until="networkidle")
        page.locator("#plan").click()
        empty = export()
        assert not empty["entries"] and not empty["history"]["attempts"]
        saved_path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        page.locator("#import-file").set_input_files(saved_path)
        expect(page.locator("#notice")).to_contain_text("Wczytano")
        restored = export()
        assert original == restored

        # Ponowne otwarcie tego samego wyniku nie powiela archiwalnego wpisu;
        # świadome rozpoczęcie następnej próby tworzy osobny zapis.
        page.get_by_role("link", name="Aivadir, strona główna", exact=True).click()
        expect(page.locator("#count")).to_have_text("1")  # logo nie może skasować pracy w RAM
        page.get_by_role("button", name="Mój wynik", exact=True).click()
        expect(page.get_by_role("button", name="Zapisano w historii")).to_be_disabled()

        # Uzupełnienie użytecznej próby ma być odróżniane od ponownego
        # wyświetlenia identycznego raportu: nic nie nadpisuje starej migawki.
        page.get_by_role("button", name="Pracownia", exact=True).click()
        page.get_by_role("button", name="Otwórz próbę: kontrola wymiaru").click()
        page.get_by_role("button", name="Dalej").click()
        page.get_by_role("radio").first.check()
        page.get_by_role("button", name="Podsumuj teraz").click()
        page.get_by_role("button", name="Zapisz aktualne podsumowanie", exact=True).click()
        page.locator("#plan").click()
        accumulated = export()["history"]["attempts"]
        assert len(accumulated) == 2 and accumulated[0] == attempt
        assert sum(row["attempted"] for row in accumulated[1]["skills"]) == 2
        page.get_by_role("button", name="Pracownia", exact=True).click()
        page.get_by_role("button", name="Mój wynik", exact=True).click()
        page.get_by_role("button", name="Nowa próba", exact=True).click()
        page.get_by_role("button", name="Wstęp", exact=True).click()
        page.get_by_role("button", name="Otwórz próbę: kontrola wymiaru").click()
        page.get_by_role("radio", name="A", exact=True).check()
        page.get_by_role("button", name="Podsumuj teraz").click()
        page.get_by_text("Sprawdź rozwiązania prób", exact=False).click()
        expect(page.get_by_text("Do przećwiczenia: A", exact=True)).to_be_visible()
        page.get_by_role("button", name="Zapisz tę próbę w historii").click()
        page.locator("#plan").click()
        revised = export()
        revised_attempts = revised["history"]["attempts"]
        assert len(revised_attempts) == 3 and revised_attempts[:2] == accumulated
        assert len({a["attempt_id"] for a in revised_attempts}) == 3
        assert sum(row["correct"] for row in revised_attempts[-1]["skills"]) == 0
        layout("plan")

        # Pełna ścieżka: pojedynczy mocny samoopis i pominięte ćwiczenia
        # nie mogą utworzyć wyniku ani kolejnego wpisu historii.
        page.get_by_role("button", name="Pracownia", exact=True).click()
        page.get_by_role("button", name="Mój wynik", exact=True).click()
        page.get_by_role("button", name="Nowa próba", exact=True).click()
        step_count = int(page.locator("progress").get_attribute("max"))
        page.locator("[data-assessment=advance]").click()  # ustawienia
        page.get_by_role("radio").last.check()              # jeden samoopis
        page.locator("[data-assessment=advance]").click()
        for _ in range(step_count - 2):
            page.get_by_role("button", name="Pomiń", exact=True).click()
        expect(page.get_by_role("heading", name="Nie ma jeszcze wyników prób.")).to_be_visible()
        assert page.locator("[data-action-save], [data-assign]").count() == 0
        assert page.evaluate("localStorage.length + sessionStorage.length") == 0
        assert all("history" not in payload for _, payload in requests if isinstance(payload, dict))
        assert any(path == "/api/plan/restore-v3" for path, _ in requests)
        assert not nonlocal_requests, nonlocal_requests
        assert not errors, errors
        print(f"OK {width}px: próbka → raport → historia → plan → eksport → odświeżenie → import", flush=True)
    finally:
        context.close()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Opcjonalna ścieżka do lokalnego Chromium.")
    parser.add_argument("--screenshots", type=Path, help="Opcjonalny katalog na zrzuty; bez danych rzeczywistych.")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp, local_server() as base_url, sync_playwright() as pw:
        if args.screenshots:
            args.screenshots.mkdir(parents=True, exist_ok=True)
        browser = pw.chromium.launch(executable_path=args.chromium or None)
        try:
            for test_width in (390, 1440):
                exercise_browser(browser, base_url, test_width, Path(temp), args.screenshots)
        finally:
            browser.close()
