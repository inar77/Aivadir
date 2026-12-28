# Ograniczony czas pojedynczego żądania Laboratorium

Krótkie Laboratorium i Teczki już unieważniały odpowiedzi po zmianie wariantu lub widoku i blokowały ponowne kliknięcie podczas przesyłania. Nie miały jednak limitu oczekiwania na odpowiedź. Zawieszony serwer, hotspot albo zerwane połączenie bez jawnego FIN mogły utrzymać „Wczytuję”/„Sprawdzam” oraz wyłączone kontrolki aż do porzucenia ćwiczenia. Ten stan odtworzono przed poprawką przez lokalny proxy zatrzymujący odpowiedź z prawdziwego backendu: po 16,5 s nadal nie było możliwości ponowienia aktywnego żądania.

## Zmiana (bez nowego API)

- Każde pojedyncze żądanie GET/POST obu trybów ma własny limit 15 sekund. Limit obejmuje odbiór nagłówków i pełne odczytanie odpowiedzi JSON.
- Ten mechanizm nie anuluje tokenu aktualnego widoku w przypadku upływu czasu; nawigacja nadal anuluje stare żądanie i unieważnia jego renderowanie. Timer jest zwalniany po sukcesie, błędzie lub anulowaniu; listener anulowania jest usuwany.
- Na timeout aktualnego POST pokazujemy jasny błąd, odblokowujemy odpowiedź, zachowujemy wariant, wersję oraz własne zaznaczenia. W teczce pozostają wszystkie trzy etapy. Przy otwieraniu wariantu/katalogu dostępne jest istniejące ręczne ponowienie.
- Użytkownik może ręcznie ponowić identyczne żądanie. Nie ma automatycznego replay, ponawiania POST, zmiany klucza ani edycji. Dla opcjonalnego omówienia krótkiego ćwiczenia pozostaje uprzednio istniejący tekstowy fallback wyłącznie na przycisk. Dotychczasowy konflikt wersji 409/422 nadal wymaga wczytania nowego arkusza, a nie powtórzenia pod inną wersją.
- Sieciowy deadline w przeglądarce nie gwarantuje anulowania już zakończonego działania serwera. Wszystkie te POST są stateless i nie zapisują wyniku, dlatego świadome ręczne ponowienie nie tworzy duplikatu historii. Nie stosować automatycznie tego rozwiązania jako gwarancji idempotencji dowolnej innej operacji zapisującej.

## Dłuższy test odporności (realny upływ czasu)

```bash
python -B tests/lab_deadline_browser.py --chromium /tmp/chromium --out proof/fault-final.json --shots proof/manual
```

`--chromium` pomija się przy zwykłym Chromium zainstalowanym przez Playwright; `/tmp/chromium` to jedynie rzeczywista ścieżka w środowisku testowym. Test używa tylko standardowej biblioteki HTTP dla lokalnego proxy i istniejącego Playwright; nie wymaga żadnego zewnętrznego hosta. Domyślnie oba rozmiary (390/1440), zatrzymywanie odpowiedzi przed nagłówkami i częściowy JSON po prawdziwym HTTP 200. Opcje `--headers-only`, `--body-only`, `--width 390` pozwalają zawęzić rundę. `--baseline-mode --headers-only` w starym checkout odtwarza stan sprzed naprawy. Na lokalnym Chromium pełna runda 390/1440 wraz z testem częściowego body, nawigacji, powtórzeń i opcjonalnych PNG zajęła 86,4 s; mieści się w 180 s lokalnego runnera, ale na wolnym CI należy dobrać odpowiedni limit. Nie integrować do szybkich testów jednostkowych; to świadomie realny 15-sekundowy wait, nie symulowany zegar.

## Granice wniosku

To timeout pojedynczego requestu, nie sztywne 15 sekund całego łańcucha katalog → arkusz. Timer zakładki w tle lub uśpionego urządzenia może być opóźniony przez przeglądarkę/OS. Nie potwierdzono produkcji, fizycznych smartfonów, Safari ani wartości dydaktycznej. Nie dodano scenariuszy, oceny człowieka, telemetrii, historii ani przesyłania prywatnych danych.
