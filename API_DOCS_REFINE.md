# Uściślenie OpenAPI — patch wyłącznie dokumentacyjny

QA migawka 219/219 po R6+CLI v3 wykazała, że publiczne schema kilku odpowiedzi nie opisywały wykonywanego już zachowania. Ten wydzielony patch poprawia opis, nie cykl obliczania wyników, serializację, requesty, bank, UI, ocenę czy dane. Po zmianie 224/224 unit.

## Uzupełnienia

- `GET /api/casebook` — ten sam wspólny `InvalidInput` (422), który faktycznie zwraca aplikacja.
- `GET /api/casebook/{case_id}` — `InvalidInput` 422 i `Problem` 404.
- `POST /api/casebook/{case_id}/check` — `InvalidInput` 422, `Problem` 404 oraz istniejąca obsługa 413 dla zbyt dużego body. Nie dodano 409 do starego endpointu, ponieważ na tej migawce jeszcze go nie zwraca; ewentualny edition3 opisze własny realny 409 osobno.
- `POST /api/tasks/{key}/check` — opisano faktyczny dawny 404.
- `GET /api/assessment` — konkretny opis publicznego zestawu, wariantów, capabilities i dokładnych rewizji, bez pola z kluczem odpowiedzi. `POST /api/assessment` — konkretny opis istniejących liczników, dobrowolnych ćwiczeń rozwojowych, wymagań, review, pokrycia i wersji. Wynik nadal nie ocenia osób ani uprawnień zawodowych.

Wspólne modele `Problem`, `InputIssue`, `InvalidInput` i `WRITE_ERRORS` przeniesiono bez zmian do samodzielnego modułu `api_contract.py`. `main.py` importuje (i nadal udostępnia) dotychczasowe symbole, `casebook.py` importuje ten sam kontrakt. Nowy moduł nie importuje `main`, `casebook`, `assessment` ani logiki domenowej: brak nowego cyklu importów. Typy opisujące odpowiedź assessment są używane wyłącznie w `responses={200: {"model": ...}}`; na obu rzeczywistych trasach `response_model=None` i `response_field is None`. Nie dodano runtime walidacji odpowiedzi, filtrowania, konwersji ani problematycznej zmiany OpenAPI requestów. Logika `assessment.py` i pieczęcie bez zmiany.

## Dowody

W wydzielonej kopii przed poprawką pobrano 92 pełne odpowiedzi HTTP (public questionnaire, 24 raporty assessment w rozmaitych profilach/pinach, istniejące casebook i trzy decyzje w 15 wariantach, wybrane błędy). Po zmianie każde z 92 wywołań miało identyczny status i **odpowiedź bajt w bajt**. Wspólny SHA kanonicznie uporządkowanego JSON pakietu z metadanymi żądania i surowymi bajtami: `bb958c3ff171599a5c1c94e5c8fcc9d6ecfed5b324ae448effb9b97341dbd3d3` przed i po. Zewnętrzny Draft202012Validator: 93 walidacje schema względem aktualnej odpowiedzi (92 + 413) zaliczone. Pięć nowych metod testowych: schemat 200/404/413/422, brak runtime response model, zgodność typów z 44 przykładami raportu, brak klucza w GET, zachowanie dawnych symboli i pieczęci. Wynik całej kopii: 224/224. `docs/api-docs-refine/equality.json` i `unit.log` zawierają skrót dowodowy.

Ta dokumentacja opisuje bieżącą strukturę API i jego syntetyczne ćwiczenia. Nie deklaruje psychometrycznej walidacji, wydajności produkcyjnej ani poprawności autorstwa importowanego pliku. Zmiana sensu danych lub nowych wariantów w edition3 wymaga zwykłej aktualizacji ich faktycznego schematu i testów; nie kopiować `casebook.py` w całości z tej migawki po rozszerzeniu. Nie zmieniano serializacji i związku danych z metodą oceny.

## Integracja

- Dodać `api_contract.py` i `tests/test_api_docs.py`.
- Minimalny `api-docs-refine.patch` dotyka jedynie importu/wspólnego metadata oraz dekoratorów w `main.py`, importu i trzech dekoratorów w `casebook.py`. Z kolejną wersją edition3 scalić jedynie metadata response: 422, 404, 413 tam, gdzie rzeczywiście występują; osobna deklaracja 409 jeśli edition3 ją wprowadza. Zachować nowe sygnatury i endpointy wypływające z innej rundy.
- `assessment.py` i `journal_seal.py` pozostawić nietknięte. Nie kopiować całej aplikacji, nie nadpisywać wyników innych specjalistów. Powtórzyć testy na ostatecznej integracji. Brak push/deploy.
