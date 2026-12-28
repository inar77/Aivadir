# R6 — odporność starszych API na duże niepoprawne obiekty

**Decyzja:** zastosować niewielką, zgodną wstecznie kontrolę istniejących ograniczeń struktury również na starszych ścieżkach. Baza z R5 i kolejnymi testami: 204/204 testów; po R6: **212/212**. Nie zmieniano banku, kluczy poprawnych odpowiedzi, oceny, wersji metody, interfejsu użytkownika ani danych. Brak push/merge/deployment.

## Problem potwierdzony

ASGI limit 512 KiB działał prawidłowo. Jednak JSON z 25 tys. obcych pól mieści się w około 364 kB i generował dziesiątki tysięcy błędów walidacji. Przy `/api/plan/summary` model jest unią, więc oba warianty powtarzały pracę. W skutku poprawne bezpieczeństwo komunikatu 422 nie zapobiegało niepotrzebnej pracy i alokacjom w procesie. Dotyczyło to również dużych map niepoprawnych odpowiedzi, pól profilu, pozycji planu i historii.

Wczesna walidacja w tym etapie reużywa `bounded_record.py` z R5. Odrzuca **tylko** kształty już wykluczone przez `extra=forbid`, istniejące `max_length` albo obowiązujący warunek dokładnego zbioru umiejętności profilu. Następnie standardowy walidator Pydantic nadal sprawdza poprawne rozmiarowo dane, wartości, konkretne ID, daty i reguły domenowe.

- `engine.Profile`, `planner.PlanEntry`, `Journal`, `PlanSummaryRequest`, `history._Record`, `custom_tasks._Record`, `practice_lab.PracticeAnswer`, `main.Answer`: wcześniejsze ścisłe modele zachowują definicje pól i typów; używają wcześniejszego `BoundedRecord`.
- `revision_pin.PinnedAssessmentRequest`: **najpierw** istniejąca weryfikacja obecności i poprawności pary pinów oraz 409 dla obcej rewizji, **dopiero potem** preflight struktury. Stara rewizja nie otrzymuje 422 tylko dlatego, że ma nieistniejące już ID lub tysiące obcych pól. Nigdy nie następuje wyliczenie wyniku w takim przypadku.
- `guard_assessment_shape()` stosuje istniejące pole/limit `AssessmentAnswers` z zewnątrz. Wywoływany w `PinnedAssessmentRequest` i `Journal`. Nie zmieniono kodu źródłowego `AssessmentAnswers`, `assessment.py` ani sum banku/metody; nie trzeba bumpować rewizji, ponieważ nie zmienił się sens żadnej wcześniej akceptowanej odpowiedzi.
- Stary klient bez pinów nadal działa zgodnie z kontraktem. Brak jednego lub obu pól wewnątrz `answers` może w dalszym ciągu oznaczać pusty słownik (stary `AssessmentAnswers`), a nie błąd v3. `assessment=null`, brak `assessment`, v1/v2 i stare archiwum pozostają akceptowane. Wczesny limit nie uzupełnia ani nie ocenia brakujących danych.

## Wyniki kompatybilności

Dziesięć kompletnych odpowiedzi JSON dla poprawnych syntetycznych żądań **identyczne bajt w bajt** w reprezentacji kanonicznie uporządkowanego JSON przed i po. Ich kanoniczny wspólny SHA-256: `bdf1dd6bdeb8ff066daf52c03b6875dc2454b804560fcc1ff9baf0b59cdee5a1`. Całe wygenerowane OpenAPI przed i po: dokładnie ten sam obiekt JSON, także schematy, pola i ścieżki. `assessment.py` SHA-256 `5d715df2f842f819107fceb1d42a542850701d55aa7b92dee5509291c7de1c05` (identyczny). `verify_revision()` i `sealed_revision()` nadal true; sumy banku i metody bez zmian.

Sprawdzone drogi HTTP:

1. `/api/assessment`
2. `/api/development`
3. `/api/career-exploration`
4. `/api/custom/match`
5. `/api/custom/restore`
6. `/api/suggest`
7. `/api/plan/restore`
8. `/api/plan/summary?today=2026-12-28`
9. `/api/tasks/line/check`
10. `/api/practice/diagnosis-delay/check`

Na czterech trasach biorących raw `AssessmentAnswers` poprawna para pinów odpowiada identycznie jak dawne żądanie bez pinu. Nieaktualna para, nawet z wielką wadliwą odpowiedzią i obcymi polami, nadal ma 409 (stały kod `assessment_revision_mismatch`, bez echa danych); syntetyczne spies funkcji scoringu wykazały brak wywołań. Poprawna para, ale niepoprawny typ, pole/ID lub przekroczony limit struktury ma 422. Nie naruszono istniejących 413 i `Cache-Control: no-store`; brak cookies.

## Testy dodatkowe

- 23 duże, już niepoprawne kształty od ok. 200 KB do 464 KB, po jednym błędzie Pydantic w modelach (unia planu może zwrócić dokładnie dwa, po jednym na wariant). Publiczny wynik 422 bez powtórzenia zadanego klucza ani wartości. Wielkie mapy odpowiedzi testowane w `assessment`, `development`, `career` i `custom` oraz w dawnym `Journal`.
- 400 mutacji typów w dziesięciu ścieżkach, deterministyczny seed 882001, syntetyczny marker. 200 dla wciąż poprawnego kształtu albo bezpieczna 422; brak 500 i echa markera.
- Wszystkie 10 tras przy poprawnym 512 KiB, za dużym o bajt, niepoprawnym polu Unicode do 512 KiB, niepoprawnym polu +1 bajt, zagnieżdżeniu 2000. Zachowane odpowiednio 200, 413, 422, 413, 422.
- Legalne maksimum własnych zadań (40 z maksymalną długością Unicode tekstów) i v2 z 40 snapshotami po 8 obszarów, komplet obecnych raw kluczy z null: zachowane bez utraty treści.
- Rzeczywiste `python -m assess_cli --save <tymczasowy-plik>`; stary format v1 zgodny ze starym `/api/plan/restore` i `Journal`. Nie zmieniono CLI.
- Rzeczywisty lokalny Uvicorn/HTTP (nie tylko bezpośrednie wywołania funkcji): `/`, GET questionnaire, 10 dobrych żądań identycznych z bazą, 10 dużych niepoprawnych 422, 4 przypięte zgodne 200 i 4 stare 409. Brak sesji i echo.

## Lokalny benchmark, nie test produkcyjny

Reprodukcja: `python scripts/bench_legacy_quality.py --quick --snapshot /tmp/legacy-output.json` (domyślnie bez `--quick` 12 pomiarów na przypadek). Przed poprawką ten sam skrypt w kopii R5. Dwa wywołania rozgrzewające, trzy pomiary sekwencyjne TestClient na kształt w szybkim trybie, osobne pojedyncze wywołanie ze śledzeniem `tracemalloc`. Python 3.12.16, Linux x86_64. Czas zależy od obciążenia maszyny, liczby nie są gwarancją wydajności. Szczyt to śledzona pamięć alokacji Pythona, nie RSS procesu. Pełne surowe pomiary wszystkich 23 kształtów i metadane w `docs/legacy-quality/before.json`, `after.json`, `exact-equality.json`.

| Kształt | Bajty | Mediana ms przed → po | Peak KiB przed → po |
| --- | ---: | ---: | ---: |
| Plan summary, 25k obcych pól, unia dwóch modeli | 363 944 | **139,452 → 12,986** | **48 750,4 → 4102,3** |
| Assessment, 25k niepoprawnych wartości raw answers | 439 143 | **95,034 → 4,861** | **23 907,3 → 4250,0** |
| Development, ta sama mapa | 439 143 | 90,361 → 4,462 | 23 906,9 → 4250,4 |
| Career exploration, ta sama mapa | 439 143 | 102,557 → 4,449 | 23 906,8 → 4248,1 |
| Custom match, ta sama mapa i tablica | 439 448 | 94,998 → 8,279 | 23 908,6 → 4677,4 |
| Suggest, nadmiar pól skills | 463 999 | 101,419 → 3,921 | 23 539,1 → 4294,7 |
| Custom restore, nadmiar pól w zadaniu | 364 186 | 115,080 → 8,722 | 23 979,8 → 4456,3 |
| Plan restore v1, nadmiar raw odpowiedzi | 464 235 | 115,373 → 4,970 | 23 931,8 → 4297,3 |
| Plan restore v1, nadmiar pozycji planu | 439 247 | 118,332 → 3,858 | 24 713,5 → 4250,4 |
| Plan restore v2, obce pola w historii | 364 626 | 94,664 → 4,145 | 25 155,7 → 4107,3 |
| Task check, nadmiar pól | 363 902 | 50,880 → 5,688 | 23 197,1 → 4099,6 |
| Practice check, nadmiar pól | 363 938 | 65,702 → 5,321 | 23 197,2 → 4101,9 |
| Custom board, 20k niepoprawnych elementów listy | 200 023 | 6,614 → 8,518 | 4184,2 → 4184,2 |

Ostatni przypadek już był szybko odrzucany przez limit kolekcji Pydantic, więc wczesna kontrola nie daje zmniejszenia śledzonych alokacji. Nie ukrywam tego wyniku. Największa stwierdzona korzyść dotyczy unii planu: ok. 92% mniej śledzonej pamięci dla tego kształtu. Duży payload nadal wymaga parsowania i kilku MiB alokacji. Nie określano przepustowości produkcyjnej ani limitu współbieżności.

## Co pozostało

- Nie ma gwarancji odporności na DoS. Pomiar ogranicza się do pojedynczego żądania, bez reverse-proxy, współbieżnego obciążenia, rate limits, autoryzacji infrastruktury i konfiguracji hostingu. Następnym krokiem do pilotażu jest pomiar RSS/CPU w izolowanej konfiguracji docelowej z realistyczną liczbą równoczesnych żądań oraz ocena limitów na warstwie proxy.
- Nie rozszerzaliśmy walidacji parsera JSON. Nieprawidłowo powtórzone nazwy pól są rozstrzygane przez standardowy parser HTTP/JS regułą ostatniej wartości; Python `parse_local_journal` lokalnie wykrywa duplikaty. Zwykłe eksporty nie zawierają duplikatów. Ocena ujednolicenia tej polityki to osobny temat, bo modyfikacja parsera może mieć wpływ na starsze klienty.
- Niezależnie od preflight, dawny API bez pinów nie gwarantuje prawidłowej rewizji indeksów; jest celowo zachowany zgodnie wstecznie. Brak podpisu/poświadczenia pochodzenia historycznych klas, brak kwalifikacji do pracy. Nie potwierdzono żadnego wdrożenia ani pomiarów na innych interpreterach czy urządzeniach.

## Integracja

`legacy-quality.patch` dotyka 7 istniejących plików (`engine.py`, `revision_pin.py`, `planner.py`, `history.py`, `custom_tasks.py`, `practice_lab.py`, `main.py` — w ostatnim tylko typ żądania starego `tasks/check` i import). Wymaga `bounded_record.py` już dostarczonego przez R5. Nowe: `tests/test_legacy_quality.py`, `scripts/bench_legacy_quality.py`, ten raport i JSON-y pomiarów. Nie podmieniaj całej kopii i nie dotykaj `assessment.py`; sklej minimalny diff. Powtórz `python -m unittest discover -s tests -q` po integracji. Brak zmian UI, scoringu, banku i publicznego formatu.
