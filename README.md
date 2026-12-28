# Aivadir

**Od próbki pracy do ćwiczenia, które chcesz wypróbować.** Aivadir to polskojęzyczna aplikacja do samodzielnej pracy. Na przykład porównujesz czasy trzech etapów linii, wskazujesz, gdzie zacząć obserwację, a w raporcie widzisz zarówno uzasadnienie odpowiedzi, jak i ćwiczenie, które możesz dodać do własnego planu.

Nie potrzebujesz konta, klucza API ani płatnego modelu. Rekomendacje obliczają jawne reguły w Pythonie, a nie zewnętrzny model AI. **To nie jest test psychometryczny, certyfikat, narzędzie do rekrutacji ani do przydzielania pracowników do stanowisk.**

## Uruchomienie lokalne

Wymagany jest **Python 3.10+** (sprawdzone na Pythonie 3.12). Z katalogu repozytorium:

```bash
python -m venv .venv
```

Aktywuj środowisko: w PowerShellu wpisz `.\.venv\Scripts\Activate.ps1`, a w macOS/Linux `source .venv/bin/activate`. Następnie:

```bash
python -m pip install -r requirements.txt
python main.py
```

Otwórz **[http://127.0.0.1:3000](http://127.0.0.1:3000)**. Skrypt nasłuchuje tylko na tym komputerze. Główny interfejs korzysta wyłącznie z lokalnych plików HTML, CSS i JavaScript; nie ma etapu budowania w Node.js. Do pracy bez przeglądarki służy `python -m assess_cli`; opcja `--save moj-plan.json` zapisuje nowy plik planu i nie nadpisuje istniejącego.

## Co wypróbować

Pracownia łączy pięć wybieralnych obszarów z rzeczywistymi wynikami prób i kierunkami rozwoju z silnika Python. Wybór obszaru aktualizuje panel zadania; domyślnie pierwszeństwo ma faktycznie wypróbowany obszar, także jeśli odpowiadające mu zadanie już jest w planie. W centralnej przestrzeni wyświetlana jest rzeczywista trzyetapowa ścieżka z kryteriami dla dokładnie wybranego zadania, zweryfikowana przez API z `focus_id`. Ilustrowane etapy przełączają aktualną instrukcję i kryterium; pełną treść można rozwinąć. Nawigacja nie zapisuje wykonania ani wyniku. Dodanie do planu wymaga decyzji użytkownika. W stanie pustym można rozpocząć próbę lub zapoznać się z niepotwierdzoną propozycją, bez fikcyjnego wyniku. Następne zadanie w planie, własne zadania i ostatni zapis historii są w bocznym rejestrze.


**Kierunek rozwoju** jest punktem wyjścia. Wybierz obszar, cel i dostępny czas, ewentualnie opisz sposób pracy. Python proponuje konkretne zadania i wskazuje podstawę propozycji: wyniki wykonanych prób, obszar do doskonalenia albo eksploracja na podstawie deklaracji. Interaktywna mapa pokazuje wyłącznie dostępne kierunki oraz proporcje poprawnych, nietrafionych i pominiętych prób z odpowiedniego obszaru. Nie jest oceną osobowości. Wybierz na niej zadanie, aby otworzyć jego ścieżkę: poznanie metody, wykonanie zadania, zastosowanie jej w innym przykładzie. Każdy krok ma konkretne kryterium wykonania. Samodzielnie wybierasz zadanie i dodajesz je do planu. Nie jest ono przypisywane automatycznie.


1. **Rozwiąż próbki pracy.** Zacznij od „Kontroli wymiaru” na stronie głównej, wybierz obszar albo przejdź pełną ścieżkę z ustawieniami czasu i warunków. Możesz pominąć zarówno samoopis, jak i dowolne zadanie. Bank zawiera 20 krótkich prób: rozpoznawanie przyczyn, dokładność, planowanie, przekazywanie informacji i myślenie techniczne.
2. **Sprawdź, skąd bierze się propozycja.** Raport rozdziela liczbę poprawnych odpowiedzi, liczbę faktycznie rozwiązanych zadań i liczbę wszystkich dostępnych prób. Jeden trafny wybór na jedną wykonaną próbę to nie to samo co cztery trafne na cztery dostępne. Pominięcie nie liczy się jako błąd; sam opis siebie nie potwierdza wyniku.
3. **Zaplanuj własny eksperyment.** Wybierz ćwiczenie, obejrzyj kryterium ukończenia i ustaw termin. „Ukończone” to Twoje oznaczenie, a nie wynik egzaminu. Mapa zadań działa również bez wykonywania oceny.
4. **Zachowaj plan tylko, jeśli chcesz.** Pod własnym raportem kliknij „Zapisz tę próbę w historii”. Dopiero „Pobierz plik” w zakładce „Mój plan” zachowa dziennik po zamknięciu karty. Ten sam plik możesz później wczytać. W sekcji planu dostępny jest także wydruk. Zwykłe odświeżenie lub zamknięcie karty usuwa niezapisany stan.

Pozostałe widoki mają tę samą organizację: wybieralny obszar lub zadanie, szczegół aktualnego kroku, pełne informacje na żądanie. Mapa zadań i Mój plan zachowują świadomy wybór i dane, wraz z bezpośrednimi przejściami do właściwego zadania. Raport prób pokazuje rzeczywiste trafne, błędne i niewypełnione odpowiedzi; wybór obszaru nie zmienia oceny.

## Ścieżki zawodowe do samodzielnej eksploracji

Zakładka „Ścieżki zawodowe” łączy 7 obszarów pracy z 14 przykładami ról i codziennymi czynnościami. Wybierz dowolny obszar, zobacz konkretne wyniki związanych z nim prób, osobno zadeklarowane zainteresowania i preferencje, a następnie zdecyduj, czy wypróbować jedno z istniejących ćwiczeń. Czas, branża i dostępność na miejscu wpływają wyłącznie na wykonalność ćwiczenia. Każdy użytkownik widzi tę samą listę ścieżek, w tej samej kolejności. Nie ma rankingu zawodów, oceny przydatności do zatrudnienia ani wskaźnika predyspozycji osobowościowych. Nazwy ról są przykładami, a pokazywane umiejętności nie wyczerpują rzeczywistych wymagań zawodowych.

Silnik `career_exploration.py` używa istniejącego banku prób i katalogu zadań. `POST /api/career-exploration` przyjmuje `AssessmentRequest` i zwraca wersjonowany raport `career.v1`; nie zapisuje danych ani nie zmienia wcześniejszych ocen lub planów. Plan jest aktualizowany przez świadomy wybór użytkownika w interfejsie.

## Laboratorium praktyczne

Otwórz zakładkę Laboratorium i wybierz scenariusz. Przeanalizuj dane, sprawdź odpowiedź, przeczytaj uzasadnienie i wypróbuj inny wariant. Pięć ćwiczeń ma po trzy warianty (łącznie 15). Stanowisko domyślnie pokazuje schemat danych źródłowych (wykres, oś czasu lub rejestr), a tabela pozostaje dostępna jednym kliknięciem; wizualizacje nie zawierają obliczonych rozwiązań. Wszystkie dane są przykładowe. Ćwiczenia w laboratorium nie zmieniają raportu kompetencji, historii ani rekomendacji. Nie są egzaminem. Wynik sprawdzany jest przez osobny moduł Pythona; nie wymaga konta lub rejestrowania danych.

## Własne zadania

Zakładka „Własne zadania” pozwala zdefiniować własne zadanie, opisać oczekiwany rezultat, wybrać wymagane obszary i warunki. Python porównuje je z bieżącym profilem i wynikami prób; pokazuje uzasadnienie oraz ewentualne ograniczenia czasu, branży i miejsca. Samoopis nie jest dowodem kompetencji. Użytkownik sam przenosi zadanie do realizacji i oznacza wykonanie. Na liście wybiera wiersz, by w panelu szczegółów zobaczyć pełny opis, kryterium ukończenia, rzeczywiste wyniki wymaganych prób i ograniczenia; filtr nie zmienia zapisanych statusów.

Tablica własnych zadań jest osobna od przykładowego planu i historii prób. Jej osobny eksport JSON zawiera tylko zadania, warunki i ich statusy, bez profilu ani odpowiedzi. Jest niezaszyfrowany; nie wpisuj danych osobowych lub poufnych. Tablica istnieje w pamięci karty do odświeżenia/zamknięcia; zachowaj plik, jeśli chcesz przywrócić pracę. Podczas dopasowania treść zadań i profil trafiają do API tej samej aplikacji; aplikacja nie zapisuje ich na serwerze. Import wymaga jawnego wyboru pliku. To osobiste wsparcie rozwoju, a nie automatyczny przydział pracowników czy narzędzie rekrutacji.

## Jak powstaje wynik

W raporcie najpierw działają ograniczenia: branża, dostępny czas i możliwość pracy na miejscu. Wśród możliwych ćwiczeń aplikacja odróżnia temat poparty próbką pracy, temat do przećwiczenia i niepoznany obszar. Do propozycji dołącza uzasadnienie i następny krok. Nie tworzy rankingu osób, nie porównuje z normą populacyjną i nie wylicza „procentu zgodności z zawodem”. Pokrycie oznacza wyłącznie udział rozwiązanych prób z bieżącego zestawu. Każdy raport wskazuje wersję banku i metody.

**Mapa zadań** to osobna ścieżka: porządkuje ćwiczenia według dobrowolnie podanych ustawień. Wagi (umiejętności 4, zainteresowania 3, cel 2, preferencje 1) są założeniem projektu, a nie skalą walidowaną naukowo. Nie stosuje się ich do obliczania poprawności odpowiedzi.

## Dane i prywatność

- Aplikacja nie zakłada kont, nie ustawia ciasteczka sesji i nie prowadzi bazy profili. Bieżące ustawienia i odpowiedzi trafiają do API tej samej aplikacji w celu obliczenia raportu, sprawdzenia zadania lub walidacji planu. Brak trwałego zapisu na serwerze **nie oznacza**, że żadne dane nie są wysyłane.
- Historia mieści 40 dobrowolnie zapisanych podsumowań. Ponowne otwarcie tego samego wyniku nie dodaje wpisu; po wykonaniu dalszych zadań możesz zachować kolejne podsumowanie bez nadpisywania poprzedniego. Archiwalny wpis zawiera datę, wersje zestawu i metody oraz zbiorcze liczby dla umiejętności, bez pojedynczych odpowiedzi. Interfejs przeglądarkowy przy imporcie sprawdza archiwum lokalnie i nie wysyła go do API. Sam pobrany plik zawiera jednak również profil, plan i **bieżące** odpowiedzi, niezależnie od archiwalnych podsumowań. To **niezaszyfrowany** JSON. Nie udostępniaj pliku, jeśli nie chcesz ujawnić tych informacji.
- Obecna wersja eksportu WWW to v2; import obsługuje także plany v1 (w tym z CLI). Limit importu: 512 KiB. Wyniku sprzed zmiany reguły lub banku nie należy traktować jak pomiaru poprawy w identycznych warunkach.
- Przy uruchomieniu na cudzym serwerze jego operator i infrastruktura mogą rejestrować ruch. Ustawienia logowania, TLS i retencję należy sprawdzić osobno. Lokalny `python main.py` wyłącza log dostępu Uvicorna.

## Gdzie jest kod

| Plik | Odpowiedzialność |
|---|---|
| `assessment_catalog.py`, `assessment.py` | Próby i wymagania, interpretacja odpowiedzi, wersjonowane uzasadnienia propozycji |
| `catalog.py`, `engine.py` | Katalog ćwiczeń oraz propozycje mapy na podstawie profilu |
| `planner.py`, `history.py` | Walidacja planu i formatu archiwalnych podsumowań, terminy i liczba otwartych zadań |
| `custom_tasks.py` | Walidacja własnego katalogu, dobór według wymagań i jawnych dowodów, filtrowanie |
| `development.py` | Reguły doboru kierunków, zadań i trzech etapów osobistego rozwoju |
| `career_exploration.py` | Przykładowe ścieżki zawodowe, powiązane wyniki prób i dobrowolne ćwiczenia |
| `practice_lab.py` | Scenariusze laboratoryjne, warianty i sprawdzanie odpowiedzi, niezależne od raportu |
| `main.py`, `api_privacy.py` | HTTP, pliki statyczne, limity i obsługa błędów bez zwracania przesłanych danych |
| `static/` | Interfejs przeglądarkowy: kwestionariusz, mapa, plan i historia |
| `assess_cli.py` | Tryb terminalowy korzystający z tego samego silnika oceny |
| `tests/` | Testy domenowe i regresje przepływu API |

**API lokalne:** [dokumentacja](http://127.0.0.1:3000/docs) (jej interfejs korzysta z CDN), [schemat JSON](http://127.0.0.1:3000/openapi.json), [status](http://127.0.0.1:3000/api/health). `GET /api/assessment` udostępnia pytania bez klucza; `POST /api/assessment` zwraca raport. `POST /api/development` przyjmuje ten sam profil i odpowiedzi jak raport, a opcjonalne `?focus_id=<id>` pozwala wybrać ścieżkę innego dostępnego zadania. Reguła development.v1 nie zmienia wcześniejszych wyników i nie nadaje uprawnień zawodowych. `POST /api/custom/match` dopasowuje zadania z tablicy do bieżącego profilu i odpowiedzi, `POST /api/custom/restore` sprawdza samą kopię tablicy. Laboratorium korzysta z `GET /api/practice`, `GET /api/practice/{id}?variant=0` oraz `POST /api/practice/{id}/check` z wersją zestawu i identyfikatorem wariantu. Zakładki mapy i planu korzystają z `/api/suggest`, `/api/tasks/{key}/check`, `/api/plan/restore` i `/api/plan/summary?today=YYYY-MM-DD`.

## Testy

```bash
python -m unittest discover -s tests -v
```

Opcjonalny test prawdziwego przepływu w Chromium (390 i 1440 px, również eksport i odtworzenie w nowym widoku):

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/browser_flow.py
python tests/practice_browser.py
python tests/development_browser.py
python tests/visual_map_browser.py
python tests/custom_browser.py
python tests/workspace_browser.py --checkout . --screenshots ./zrzuty-pracowni
python tests/cross_segment_browser.py --checkout . --screenshots ./zrzuty-przejsc
python tests/segments_capture.py --checkout . --screenshots ./zrzuty-segmentow
```

Do porównania palety na rzeczywistych ekranach służy opcjonalny test `python -m pip install pillow`, a następnie `python tests/theme_browser.py --checkout . --screenshots ./zrzuty-motywu`. Sprawdza reprezentatywne kolory tekstu i zapisuje zrzuty; nie stanowi pełnego audytu dostępności.

Skrypt sam podnosi i zamyka serwer lokalny. Możesz wskazać istniejącą przeglądarkę (`--chromium ŚCIEŻKA`) lub zachować zrzuty (`--screenshots ./zrzuty`).

Testy korzystają z danych syntetycznych. Obejmują m.in. demonstracyjny przepływ **pytania → trafna i nietrafna odpowiedź → uzasadnienie → własny plan → import → podsumowanie**, brak awansu z samego samoopisu oraz ochronę treści żądań w komunikatach błędów.

**Granice interpretacji:** zadania mają ustalony klucz i można je powtarzać. Wzrost liczby poprawnych odpowiedzi może oznaczać znajomość pytań. Do decyzji rozwojowej dołącz rzeczywistą próbę działania, rozmowę i własną ocenę; wynik nie służy do wydawania orzeczeń o osobowości, zatrudnieniu lub uprawnieniach.
