# Samodzielne mini-projekty rozwojowe (`experiments.v1`)

## Po co osobna biblioteka?

Wcześniejszy katalog 8 zadań, dopasowanie własnego planu, krótkie próby oraz
lab/casebook pozostają bez zmian. Mini-projekty są nowym, dobrowolnym miejscem
na dłuższą pracę, w której użytkownik wytwarza konkretny mały rezultat. Nie
przeliczają dotychczasowych wyników ani nie zapisują się automatycznie do
planu lub dziennika. Każdy materiał zawiera wszystkie syntetyczne dane,
reguły, kroki, kryteria i typy końcowych pól; nie wymaga zewnętrznych usług,
rzeczywistych danych lub sterowania urządzeniami.

| Obszar | ID | Zadanie / artefakt | Orientacyjny czas | Pola |
|---|---|---|---:|---:|
| Analiza danych | `clean-table` | Normalizacja jednostek, duplikaty i konflikty | 45 min | 11 |
| Analiza danych | `event-pairs` | Parowanie zdarzeń i brakujące czasy | 40 min | 6 |
| Analiza danych | `temporal-join` | Powiązanie obserwacji z rewizją zatwierdzoną na dzień | 55 min | 7 |
| Dokładność | `boundary-matrix` | Macierz ścisłych typów i przypadków granicznych | 30 min | 10 |
| Dokładność | `checksum-manifest` | SHA-256 dokładnych bajtów UTF-8 z tabeli | 30 min | 8 |
| Dokładność | `minimal-projection` | Jawna allowlista kolumn, zachowanie 4 wartości i typów | 25 min | 14 |
| Systemy | `counter-reset` | Przyrosty liczników z resetami i lukami | 35 min | 9 |
| Systemy | `workflow-trace` | Przebieg maszyny stanów fikcyjnego dokumentu | 45 min | 10 |
| Systemy | `idempotent-log` | Rozróżnienie pierwszego zapisu, ponowienia i konfliktu | 50 min | 11 |
| Planowanie | `dependency-dag` | Najwcześniejsze starty/końce i ścieżka krytyczna | 60 min | 14 |
| Planowanie | `batch-size` | Porównanie czasu i ograniczeń dla rozmiaru partii | 35 min | 6 |
| Planowanie | `allocation-rounding` | Dokładny podział proporcjonalny metodą największych reszt | 45 min | 9 |
| Dokumentacja | `document-diff` | Zmiany po stabilnych ID zamiast pozycji | 45 min | 8 |
| Dokumentacja | `test-traceability` | Mapa wymagań/testów, braków i osieroconych testów | 50 min | 6 |
| Dokumentacja | `three-way-merge` | Mapa bezkonfliktowych i sprzecznych zmian | 55 min | 8 |

15 projektów, 137 weryfikowalnych pól. Metoda lokalnego Pythona jest dostępna
we wszystkich, część można rozwiązać ręcznie lub w arkuszu. Czasy są
orientacyjne, nie obietnicą wykonania ani miarą zdolności. Zadania nie są
psychometrią, certyfikacją kompetencji, oceną zatrudnienia lub przydziałem ról.

## HTTP

Nowy router, bez zmiany dawnych ścieżek, schematów i wyników:

| Ścieżka | Zwraca | Dodatkowe błędy |
|---|---|---|
| `GET /api/experiments` | `ExperimentCatalog` | — |
| `GET /api/experiments/{id}` | `ExperimentDetail` | 404, 422 |
| `POST /api/experiments/fit` | `FitReport` | 413, 422 |
| `POST /api/experiments/{id}/check` | `ArtifactReport` | 404, 409, 413, 422 |

`200` odpowiedzi są w pełni ujęte w OpenAPI. 404/409/413 to `Problem`
(`{"detail":"…"}`), 422 to `InvalidInput` (stałe komunikaty i publiczne
źródło błędu bez echa nieznanego pola lub wartości). Wszystkie dziedziczą
`Cache-Control: no-store`; brak cookies i zapisu użytkownika. Pozostałe
ograniczenia HTTP mogą wynikać z dotychczasowego middleware/transportu.

### 1. Katalog i dane szczegółowe

Katalog ma `version`, `focus:[{id,label}]`, `methods:[{id,label}]`,
`items`, `note`. Każde `item` ma dokładnie `{id,title,focus,minutes,methods,deliverable,brief}`.
Identyfikatory obszaru `diagnosis`, `precision`, `systems`, `planning`,
`handover`; metody `paper`, `spreadsheet`, `python`. Kolejność jest stałą,
autorską kolejnością, nie rankingiem.

Detail ma `version`, `item` (identyczny jak w katalogu), `sources`, `steps`,
`fields`, `criteria`, `note`. Tabela źródłowa jest `{title,columns,rows}`;
komórki to int, str, bool albo `null`. Interfejs musi rozróżniać np. `2` i
`"2"`, `false` i `0` oraz `null` i pusty łańcuch. W projekcie SHA ważne są
pełne bajty UTF-8 (nie obcięty tekst, w tym dokładne łamania linii).

Każde pole ma `{id,label,kind,nullable,minimum,maximum,choices}`:

- `integer` — ścisła liczba całkowita w zadanym `minimum`/`maximum`, nie bool.
- `boolean` — tylko JSON true/false.
- `token` — dokładnie jedna z `choices` (bez normalizacji liter).
- `digest` — dokładnie 64 małe znaki szesnastkowe, obliczane przez użytkownika
  lokalnie, np. z dostarczonego tekstu; nie przegląd plików lub wykonanie kodu.
- `null` — jawne znaczenie braku/nierozstrzygalności tylko dla `nullable`.
  Brak takiego klucza oznacza brak przesłanej wartości, nie odpowiedź `null`.

Klucz rozwiązania i wskazówki do pól są wyłącznie w module serwera; publiczny
katalog i detail nie zwracają `expected` ani klucza odpowiedzi. Samo ćwiczenie
nie jest tajnym egzaminem, bo reguły i dane potrzebne do wyliczenia wyniku są
jawne.

### 2. Dopasowanie warunków

Żądanie (wszystkie trzy pola obowiązkowe):

```json
{"minutes":45,"methods":["python"],"focus":["planning"]}
```

- `minutes`: całkowite 0–480 lub `null` (nie podano). 0 oznacza jawny brak
  dostępnego czasu, a nie brak danych.
- `methods`: bez powtórzeń, 0–3 znane ID; `null` = nie podano metody;
  `[]` = żadna z wymienionych metod nie jest dostępna.
- `focus`: bez powtórzeń, 0–5 znanych ID; `[]` = brak filtra (nie brak zdolności).

Wynik ma `version, rows, note`. Każdy z wszystkich 15 projektów dostaje:
`id, fits_conditions, time_fits, method_fits, common_methods, focus_matches,
focus_filter_applied, focus_fits, time_shortfall_minutes, blockers, unknown`.
`time_fits` i `method_fits` są trójstanowe; `null` nie jest wynikiem negatywnym.
`focus_matches` i `common_methods` to listy faktycznych ID. `focus_fits=true`
bez filtra; przy konkretnym filtrze wystarczy przecięcie. Brak czasu daje
konkretną różnicę minut, nie wynik punktowy. `blockers` to jawne sprzeczności
`time`,`method`,`focus`; `unknown` to niepodane `time`,`method`. Pole
`fits_conditions=true` oznacza **wyłącznie brak znanego blokera**, nie
potwierdzenie kompletnej dostępności. UI musi rozróżnić przypadek
`fits_conditions=true` z niepustym `unknown` od potwierdzonego zestawu
warunków. Nie wolno obliczać tu wskaźnika predyspozycji, rankingu ani ukrywać
niezgodnych projektów bez możliwości przejrzenia użytkownikowi.

### 3. Sprawdzanie własnego artefaktu

```json
{"version":"experiments.v1","values":{"r01-status":"accepted","total-mg":23000}}
```

Żądanie zawiera tylko `version` i `values`; nie zawiera profilu, historii,
identyfikatora osoby, załącznika ani kodu. Maksymalnie 32 klucze z rozpoznanym
ID pola (1–48 znaków ASCII), wartości tylko ścisłe int w globalnym zakresie
±1 mln, bool, ograniczony token/digest (1–64 znaki ASCII) lub `null`. Rozpoznane
pola sprawdzane są następnie względem ich ściśle zadeklarowanego rodzaju.
Nieznane klucze, niedozwolone typy i nieprawidłowa wartość odrzucają całe
żądanie 422. Poprawne syntaktycznie starsze piny odpowiedzi są odrzucane 409
przed interpretacją pól; w przypadku nieznanego projektu 404 (zgodnie z
lookup). Niepoprawna struktura całego JSON może dać 422 jeszcze przed pinem.

`ArtifactReport={version,id,checks,note}`, `checks[]` pozostaje w kolejności
pól detail:

- `missing` — nie było klucza; `expected:null`; nie ujawniamy odpowiedzi.
- `match` — ścisła zgodność z referencją dla **przesłanego pola**.
- `review` — poprawny rodzaj danych, lecz inna wartość niż referencja.

Każdy wynik zawiera `id,state,detail,expected`; `expected` dla przesłanych pól
jest faktyczną referencją (również może być `null` dla ćwiczenia z lukami),
a `detail` uzasadnia wynik regułą ćwiczenia. Nie zwracamy sum punktów, procentu
osobowości ani zaliczenia/kompetencji. Wyniku nie gromadzimy automatycznie.
Uzupełnienie poprawnych pól nie dowodzi sposobu rozwiązania: użytkownik może
np. skopiować referencję. Ta informacja służy wyłącznie jego nauce.

## Implementacja i kompatybilność

`experiment_content.py`: immutable dataclasses (tuple, frozen), autorskie
reguły i fikcyjne tabele. `experiments.py`: ścisłe modele `BoundedRecord`,
router i czyste deterministyczne przeliczenia. Zbiór jest sprawdzany na starcie:
unikalne ID, liczba pól, spójność kolumn, dopasowanie referencji do rodzaju
pola. Limit z globalnego middleware pozostaje 512 KiB, z osobnymi małymi
limitami kolekcji. Backend nie przyjmuje swobodnego tekstu, kodu lub pliku,
nie uruchamia żadnego programu użytkownika, nie komunikuje się z zewnętrznym
modelem, nie wykonuje operacji na urządzeniach i nie zapamiętuje odpowiedzi.

Rewizja `experiments.v1` ma odrębną pieczęć SHA-256
`4f971153df81848df35fcfe1363707de9907058cc922a0f3b7ce9991512cacd0`
kanonicznej, uporządkowanej reprezentacji treści, kluczy, pól, kryteriów i
referencji. Zmiana treści/znaczenia wymaga jawnego bumpu wersji i osobnej
pieczęci, nie nadpisania istniejącej. Przy niepotwierdzonej wersji check
zwraca 409 bez interpretacji. Stary bank prób/wersje pozostają nienaruszone.

Podłączenie do `main.py` to dwa nowe wiersze (import routera, include_router).
Żaden poprzedni moduł, frontend, CLI, nowy solver, plik planu lub historia
nie jest zmieniany w tej kopii. Nie ma nowej zależności runtime.

## Weryfikacja (lokalna, syntetyczna)

- `python -B -m unittest discover -s tests -q` — **245/245** (w tym 9 nowych
  grup testów). Oracle wyprowadza odpowiedzi wyłącznie z publicznych źródeł,
  dla wszystkich 15 projektów, sprawdza poprawne/błędne/brakujące odpowiedzi,
  rozróżnia null/false/0, powtórzenia i weryfikację niezmiennego detail.
- Niezależny reviewer odtworzył z publicznych tabel 15/15 projektów,
  137/137 pól pełnego artefaktu, 137 izolowanych zmian błędnych i braków,
  307 nieprawidłowych typów; 90 kombinacji fit × 15 wierszy oraz 8 błędnych
  żądań fit. Wskazał brak jednego pola `kind-value` w początkowej wersji
  minimal-projection; dodano je, ponownie sprawdził cały zestaw.
- `docs/experiments/http-verification.json` — 87 żądań do rzeczywistego
  lokalnego Uvicorn, 80×200, 3×422, 2×404, 1×409, 1×413; rzeczywiste JSON
  walidowane z OpenAPI JSON Schema Draft 2020-12. Włączając dokładne 512 KiB
  i przekroczenie limitu o bajt. Zestaw 15/137 pól; stare 8 zadań i pieczęć
  banku działają. Brak produkcyjnego SLA / wyniku testu obciążenia.
- Porównanie z `wave6-frozen`: **177 poprzednich odpowiedzi HTTP byte-identical**,
  20 ścieżek OpenAPI i 71 wcześniejszych schematów bez różnic. SHA-256
  deterministycznego zestawu par żądanie/odpowiedź: `4974239b7523305741f9bb666c9df5b5d046d9822f909706a066bc57e89144e6`.
  Obejmuje legacy i pinned assessment/development/career/custom, wszystkie
  warianty practice v1/v2 i casebook edition 1–3, restore v1/v2/v3,
  study-week, progress, katalog, health i starsze endpointy.

Publiczne fixture: `docs/experiments/public-catalog.json` i `public-details.json`.
`api-examples.json` zawiera odpowiedź POST dla przykładowego artefaktu —
to dokumentacja deweloperska, **nie asset frontendowy**. UI ma pobierać GET,
a odpowiedzi referencyjne dopiero po świadomym wysłaniu właściwego pola.

Ograniczenia: przeglądarka i ostateczny interfejs realizowane niezależnie;
w tym etapie warstwa Python + kontrakt. Testy na używanym Pythonie 3.12,
nie potwierdzono każdego wspieranego interpretera ani hostingu. Nie są to
realne zadania zawodowe ani potwierdzenie wyników wykorzystania produktu
przez rzeczywistych użytkowników. Bez push, merge lub wdrożenia.
