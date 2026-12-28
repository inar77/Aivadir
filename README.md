# Aivadir

**Od próbki pracy do ćwiczenia, które chcesz wypróbować.** Aivadir to polskojęzyczna aplikacja do samodzielnej pracy. Na przykład porównujesz czasy trzech etapów linii, wskazujesz, gdzie zacząć obserwację, a w raporcie widzisz zarówno uzasadnienie odpowiedzi, jak i ćwiczenie, które możesz dodać do własnego planu.

Nie potrzebujesz konta, klucza API ani płatnego modelu. Rekomendacje obliczają jawne reguły w Pythonie, a nie zewnętrzny model AI. **To nie jest test psychometryczny, certyfikat, narzędzie do rekrutacji ani do przydzielania pracowników do stanowisk.**

## Uruchomienie lokalne

Wymagany jest **Python 3.10+** do uruchomienia aplikacji; opcjonalne narzędzia testowe wymagają **Python 3.11+**. Całość sprawdzono na Pythonie 3.12. Z katalogu repozytorium:

```bash
python -m venv .venv
```

Aktywuj środowisko: w PowerShellu wpisz `.\.venv\Scripts\Activate.ps1`, a w macOS/Linux `source .venv/bin/activate`. Jeśli PowerShell nie pozwala uruchomić skryptu aktywacji, możesz bez niej użyć `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` i `.\.venv\Scripts\python.exe main.py`. Następnie w aktywowanym środowisku:

```bash
python -m pip install -r requirements.txt
python main.py
```

Otwórz **[http://127.0.0.1:3000](http://127.0.0.1:3000)**. Skrypt nasłuchuje tylko na tym komputerze. Główny interfejs korzysta wyłącznie z lokalnych plików HTML, CSS i JavaScript; nie ma etapu budowania w Node.js. Do pracy bez przeglądarki służy `python -m assess_cli`. Jeśli chcesz **wznowić terminalowe odpowiedzi w WWW**, użyj `python -m assess_cli --save-v3 moj-plan.json`, a potem „Mój plan → Wczytaj plik”. Dotychczasowe `--save moj-plan.json` nadal zapisuje plik v1: w WWW odzyskasz plan, zaś odpowiedzi bez wersji pozostaną nieaktywne. Obie opcje tworzą nowy plik i nie nadpisują istniejącego. Plik jest lokalny i niezaszyfrowany; samo pobranie nie tworzy wpisu historii.

## Co wypróbować

Pracownia łączy pięć wybieralnych obszarów z rzeczywistymi wynikami prób i kierunkami rozwoju z silnika Python. Wybór obszaru aktualizuje panel zadania; domyślnie pierwszeństwo ma faktycznie wypróbowany obszar, także jeśli odpowiadające mu zadanie już jest w planie. W centralnej przestrzeni wyświetlana jest rzeczywista trzyetapowa ścieżka z kryteriami dla dokładnie wybranego zadania, zweryfikowana przez API z `focus_id`. Ilustrowane etapy przełączają aktualną instrukcję i kryterium; pełną treść można rozwinąć. Nawigacja nie zapisuje wykonania ani wyniku. Dodanie do planu wymaga decyzji użytkownika. W stanie pustym można rozpocząć próbę lub zapoznać się z niepotwierdzoną propozycją, bez fikcyjnego wyniku. Następne zadanie w planie, własne zadania i ostatni zapis historii są w bocznym rejestrze.


**Kierunek rozwoju** jest punktem wyjścia. Wybierz obszar, cel i dostępny czas, ewentualnie opisz sposób pracy. Python proponuje konkretne zadania i wskazuje podstawę propozycji: wyniki wykonanych prób, obszar do doskonalenia albo eksploracja na podstawie deklaracji. Interaktywna mapa pokazuje wyłącznie dostępne kierunki oraz proporcje poprawnych, nietrafionych i pominiętych prób z odpowiedniego obszaru. Nie jest oceną osobowości. Wybierz na niej zadanie, aby otworzyć jego ścieżkę: poznanie metody, wykonanie zadania, zastosowanie jej w innym przykładzie. Każdy krok ma konkretne kryterium wykonania. Samodzielnie wybierasz zadanie i dodajesz je do planu. Nie jest ono przypisywane automatycznie.


1. **Rozwiąż próbki pracy.** Zacznij od „Kontroli wymiaru” na stronie głównej, wybierz obszar albo przejdź pełną ścieżkę z ustawieniami czasu i warunków. Możesz pominąć zarówno samoopis, jak i dowolne zadanie. Bank zawiera 20 krótkich prób: rozpoznawanie przyczyn, dokładność, planowanie, przekazywanie informacji i myślenie techniczne.
2. **Sprawdź, skąd bierze się propozycja.** Raport rozdziela liczbę poprawnych odpowiedzi, liczbę faktycznie rozwiązanych zadań i liczbę wszystkich dostępnych prób. Jeden trafny wybór na jedną wykonaną próbę to nie to samo co cztery trafne na cztery dostępne. Pominięcie nie liczy się jako błąd; sam opis siebie nie potwierdza wyniku.
3. **Zaplanuj własny eksperyment.** Wybierz ćwiczenie, obejrzyj kryterium ukończenia i ustaw termin. „Ukończone” to Twoje oznaczenie, a nie wynik egzaminu. Mapa zadań działa również bez wykonywania oceny.
4. **Zachowaj plan tylko, jeśli chcesz.** Pod własnym raportem kliknij „Zapisz tę próbę w historii”. Dopiero „Pobierz plik” w zakładce „Mój plan” zachowa dziennik po zamknięciu karty. Ten sam plik możesz później wczytać. W sekcji planu dostępny jest także wydruk samych zadań i kryteriów, bez historii, odpowiedzi ani osobnej tablicy. [Dokumentacja wydruku](PRINT_PLAN.md). Odświeżenie lub zamknięcie karty usuwa stan lokalny. Przy rzeczywistych zmianach od ostatniej wczytanej lub potwierdzonej kopii przeglądarka dostaje żądanie ostrzeżenia przed opuszczeniem strony. Po pobraniu sprawdź najnowszy plik i wybierz **„Potwierdź zapis ostatniej kopii”**; dopiero wtedy aplikacja uznaje daną migawkę za zabezpieczoną. Kliknięcie nie zabezpiecza zmian powstałych po pobraniu. Przeglądarka nie potwierdza aplikacji zapisu na dysku i nie zawsze może pokazać ostrzeżenie (np. na telefonie po zamknięciu procesu).

Pozostałe widoki mają tę samą organizację: wybieralny obszar lub zadanie, szczegół aktualnego kroku, pełne informacje na żądanie. Mapa zadań i Mój plan zachowują świadomy wybór i dane, wraz z bezpośrednimi przejściami do właściwego zadania. Raport prób pokazuje rzeczywiste trafne, błędne i niewypełnione odpowiedzi; wybór obszaru nie zmienia oceny.

## Ścieżki zawodowe do samodzielnej eksploracji

Zakładka „Ścieżki zawodowe” łączy 7 obszarów pracy z 14 przykładami ról i codziennymi czynnościami. Wybierz dowolny obszar, zobacz konkretne wyniki związanych z nim prób, osobno zadeklarowane zainteresowania i preferencje, a następnie zdecyduj, czy wypróbować jedno z istniejących ćwiczeń. Czas, branża i dostępność na miejscu wpływają wyłącznie na wykonalność ćwiczenia. Każdy użytkownik widzi tę samą listę ścieżek, w tej samej kolejności. Nie ma rankingu zawodów, oceny przydatności do zatrudnienia ani wskaźnika predyspozycji osobowościowych. Nazwy ról są przykładami, a pokazywane umiejętności nie wyczerpują rzeczywistych wymagań zawodowych.

Silnik `career_exploration.py` używa istniejącego banku prób i katalogu zadań. `POST /api/career-exploration` przyjmuje `AssessmentRequest` i zwraca wersjonowany raport `career.v1`; nie zapisuje danych ani nie zmienia wcześniejszych ocen lub planów. Plan jest aktualizowany przez świadomy wybór użytkownika w interfejsie. Możesz również zestawić dwie wybrane ścieżki: zobaczyć czynności, warunki ćwiczeń i zakres prób obok siebie, bez rankingu zawodów i osób.

## Laboratorium praktyczne

Otwórz zakładkę Laboratorium i wybierz scenariusz. Przeanalizuj dane, sprawdź odpowiedź, przeczytaj uzasadnienie i wypróbuj inny wariant. Pięć ćwiczeń ma po trzy warianty (łącznie 15). Stanowisko domyślnie pokazuje schemat danych źródłowych (wykres, oś czasu lub rejestr), a tabela pozostaje dostępna jednym kliknięciem; wizualizacje nie zawierają obliczonych rozwiązań. Wszystkie dane są przykładowe. Ćwiczenia w laboratorium nie zmieniają raportu kompetencji, historii ani rekomendacji. Nie są egzaminem. Wynik sprawdzany jest przez osobny moduł Pythona; nie wymaga konta lub rejestrowania danych. Po samodzielnej odpowiedzi cztery rodziny ćwiczeń pokazują także graficzne omówienie rachunku z danych źródłowych. [Omówienia wizualne](PRACTICE_VISUAL_REVIEW.md). Nowe krótkie ćwiczenia mają jawne wydanie 2, z mniej przewidywalnymi odpowiedziami; poprzednia rewizja jest nadal dostępna. [Opis rewizji](PRACTICE_EDITION2.md).

**Teczki robocze** (pięć scenariuszy po trzy warianty, 15 nowych ćwiczeń) są drugim trybem laboratorium: wybierz źródłowy wiersz, wykonaj własny rachunek, wybierz uzasadniony wniosek. Python sprawdza każdą z tych czynności oddzielnie. Stare 15 wariantów zachowano. Szczegóły kontraktu i scenariuszy: [CASEBOOK.md](CASEBOOK.md).

**Projekty** to trzeci tryb Laboratorium: 15 samodzielnych, fikcyjnych mini-projektów (25–60 min), m.in. porządkowanie danych, testowanie API, algorytmy i porównywanie dokumentów. Wybierz temat oraz jawne warunki (czas, dostępna metoda). Pobierz publiczne źródła do Pythona albo opracuj je w arkuszu lub na papierze. Samodzielnie wpisujesz lub lokalnie wczytujesz mały artefakt JSON, a osobnym kliknięciem prosisz Python o sprawdzenie konkretnych pól. Aplikacja nie wykonuje przesłanego kodu ani nie zapisuje wyników. Z jawnie wybranego obszaru w Kierunku rozwoju można przejść do odpowiedniej grupy Projektów bez przekazywania profilu lub odpowiedzi. Brak podanych warunków nie oznacza potwierdzonej wykonalności. Wynik nie ocenia człowieka i nie wpływa na plan, historię lub raport prób. W dwóch projektach można dodatkowo rozwinąć schemat jawnych zależności albo dozwolonych stanów, bez obliczania rozwiązania. [API](EXPERIMENTS.md) · [interfejs](EXPERIMENTS_UI.md) · [samodzielna praca w Pythonie](PROJECT_STARTER.md).

## Porównanie własnych prób

W zakładce Mój plan → Historia prób wybierz dwa wcześniej zapisane podsumowania i świadomie uruchom porównanie. Widok objaśnia liczby i następny krok osobno dla każdego obszaru. Różnicę trafnych odpowiedzi pokazuje tylko przy pełnych zestawach tej samej obsługiwanej wersji. Brak danych nie jest zerem, a różnica nie jest pomiarem zdolności zawodowych. Do API trafiają wyłącznie minimalne liczniki i oznaczenia wersji po decyzji użytkownika. Więcej: [LEARNING_PROGRESS.md](LEARNING_PROGRESS.md).

## Propozycja tygodnia nauki

W Moim planie wybierz konkretne ćwiczenia i wpisz rzeczywistą liczbę dostępnych minut oraz informację o stanowisku dla poszczególnych dni. Python szuka wykonalnego rozmieszczenia całych ćwiczeń, z uwzględnieniem terminów. Gdy coś się nie mieści, widzisz konkretną przyczynę. Diagram jest podglądem; nie zmienia planu, nie zapisuje terminów ani nie rezerwuje stanowiska. Z dnia można przejść do konkretnego ćwiczenia bez utraty porównania rozkładów. Zmiana rzeczywistego terminu lub statusu wygasza nieaktualną propozycję. Szczegóły: [STUDY_WEEK.md](STUDY_WEEK.md).

## Własne zadania

Zakładka „Własne zadania” pozwala zdefiniować własne zadanie, opisać oczekiwany rezultat, wybrać wymagane obszary i warunki. Python porównuje je z bieżącym profilem i wynikami prób; pokazuje uzasadnienie oraz ewentualne ograniczenia czasu, branży i miejsca. Samoopis nie jest dowodem kompetencji. Użytkownik sam przenosi zadanie do realizacji i oznacza wykonanie. Na liście wybiera wiersz, by w panelu szczegółów zobaczyć pełny opis, kryterium ukończenia, rzeczywiste wyniki wymaganych prób i ograniczenia; filtr nie zmienia zapisanych statusów. Możesz przenieść zadanie myszą, klawiaturą lub dotykiem; decyzja zawsze wymaga potwierdzenia.

Tablica własnych zadań jest osobna od przykładowego planu i historii prób. Jej osobny eksport JSON zawiera tylko zadania, warunki i ich statusy, bez profilu ani odpowiedzi. Jest niezaszyfrowany; nie wpisuj danych osobowych lub poufnych. Tablica istnieje w pamięci karty do odświeżenia/zamknięcia; zachowaj osobny plik, jeśli chcesz przywrócić pracę, i potwierdź zapis ostatniej kopii po sprawdzeniu pliku. Kopia planu nie zastępuje kopii tablicy, a ostrzeżenie przed opuszczeniem strony nie jest zapisem danych. Do dopasowania przeglądarka wysyła na własne API identyfikatory, warunki i statusy zadań oraz bieżący profil i odpowiedzi. Nie wysyła tytułów, opisów ani kryteriów ukończenia. Import to oddzielna czynność: plik jest najpierw sprawdzany w przeglądarce. Dopiero po potwierdzeniu pełna tablica (również jej tekst) trafia do walidacji na własnym API, bez profilu i historii. Anulowanie niczego nie wysyła. To osobiste wsparcie rozwoju, a nie automatyczny przydział pracowników czy narzędzie rekrutacji.

## Jak powstaje wynik

W raporcie najpierw działają ograniczenia: branża, dostępny czas i możliwość pracy na miejscu. Wśród możliwych ćwiczeń aplikacja odróżnia temat poparty próbką pracy, temat do przećwiczenia i niepoznany obszar. Do propozycji dołącza uzasadnienie i następny krok. Nie tworzy rankingu osób, nie porównuje z normą populacyjną i nie wylicza „procentu zgodności z zawodem”. Pokrycie oznacza wyłącznie udział rozwiązanych prób z bieżącego zestawu. Każdy raport wskazuje wersję banku i metody.

**Mapa zadań** to osobna ścieżka: porządkuje ćwiczenia według dobrowolnie podanych ustawień. Wagi (umiejętności 4, zainteresowania 3, cel 2, preferencje 1) są założeniem projektu, a nie skalą walidowaną naukowo. Nie stosuje się ich do obliczania poprawności odpowiedzi.

## Nawigacja

Adres strony może kończyć się jednym z siedmiu stałych fragmentów: `#pracownia`, `#kierunek`, `#zawody`, `#laboratorium`, `#mapa`, `#plan` lub `#wlasne`. Wstecz/Dalej w przeglądarce poruszają się pomiędzy głównymi zakładkami, nie pytaniami i przełącznikami wewnątrz nich. Przejście nie zapisuje próby ani nie kończy zadania; ścieżka czasami od nowa pobiera aktualny wynik z posiadanych odpowiedzi. Jeśli otwarte okno edytora lub wczytywany plik mogłyby utracić niezapisane zmiany, zmiana zakładki przez historię wymaga potwierdzenia. Niezapisany brudnopis teczki lub tymczasowy wybór ćwiczenia w Laboratorium nie jest dziennikiem prób: powrót do modułu ponawia jego zwykły widok. Odświeżenie otwiera tę samą zakładkę, ale zaczyna bez danych osobistych z poprzedniego dokumentu. Plan i dziennik przenosi się plikiem planu, a własne zadania — osobną kopią tablicy. Aplikacja nie umieszcza w adresie i historii przeglądarki odpowiedzi, treści zadań, terminów ani identyfikatorów prób. Przycisk Wstecz na pierwszej zakładce dokumentu może opuścić stronę, jak w każdej witrynie.

## Dane i prywatność

- Aplikacja nie zakłada kont, nie ustawia ciasteczka sesji i nie prowadzi bazy profili. Bieżące ustawienia i odpowiedzi trafiają do API tej samej aplikacji w celu obliczenia raportu, sprawdzenia zadania lub walidacji planu. Brak trwałego zapisu na serwerze **nie oznacza**, że żadne dane nie są wysyłane.
- Historia mieści 40 dobrowolnie zapisanych podsumowań. Ponowne otwarcie tego samego wyniku nie dodaje wpisu; po wykonaniu dalszych zadań możesz zachować kolejne podsumowanie bez nadpisywania poprzedniego. Archiwalny wpis zawiera datę, wersje zestawu i metody oraz zbiorcze liczby dla umiejętności, bez pojedynczych odpowiedzi. Interfejs przeglądarkowy przy imporcie sprawdza archiwum lokalnie i nie wysyła go do API. Sam pobrany plik zawiera jednak również profil, plan i **bieżące** odpowiedzi, niezależnie od archiwalnych podsumowań. To **niezaszyfrowany** JSON. Nie udostępniaj pliku, jeśli nie chcesz ujawnić tych informacji.
- Obecna wersja eksportu WWW to v3; import odzyskuje również plany v1 (w tym z CLI) i v2. Stare niewersjonowane odpowiedzi pozostają w oddzielnym, nieaktywnym szkicu lokalnym, bez ponownego przeliczenia. Bieżące odpowiedzi są przypięte do wersji banku i metody; jeśli rewizja się zmieni, serwer odrzuca ocenę zamiast interpretować stare indeksy. [Dokumentacja przenoszenia planu](docs/przenoszenie-planu.md). Limit importu: 512 KiB. Wyniku sprzed zmiany reguły lub banku nie należy traktować jak pomiaru poprawy w identycznych warunkach.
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
| `practice_lab.py`, `casebook.py` | Krótkie i wieloetapowe scenariusze laboratoryjne, niezależne od raportu |
| `learning_progress.py` | Porównanie wybranych zapisów i jawny kolejny krok |
| `study_week.py` | Deterministyczna propozycja harmonogramu jawnie wybranych własnych ćwiczeń ([kontrakt API](STUDY_WEEK.md)) |
| `main.py`, `api_privacy.py` | HTTP, pliki statyczne, limity i obsługa błędów bez zwracania przesłanych danych |
| `static/` | Interfejs przeglądarkowy: kwestionariusz, mapa, plan i historia |
| `assess_cli.py` | Tryb terminalowy korzystający z tego samego silnika oceny |
| `tests/` | Testy domenowe i regresje przepływu API |

**API lokalne:** [dokumentacja](http://127.0.0.1:3000/docs) (jej interfejs korzysta z CDN), [schemat JSON](http://127.0.0.1:3000/openapi.json), [status](http://127.0.0.1:3000/api/health). `GET /api/assessment` udostępnia pytania bez klucza; `POST /api/assessment` zwraca raport. `POST /api/development` przyjmuje ten sam profil i odpowiedzi jak raport, a opcjonalne `?focus_id=<id>` pozwala wybrać ścieżkę innego dostępnego zadania. Reguła development.v1 nie zmienia wcześniejszych wyników i nie nadaje uprawnień zawodowych. `POST /api/custom/match` dopasowuje zadania z tablicy do bieżącego profilu i odpowiedzi, `POST /api/custom/restore` sprawdza samą kopię tablicy. Laboratorium korzysta z `GET /api/practice`, `GET /api/practice/{id}?variant=0` oraz `POST /api/practice/{id}/check` z wersją zestawu i identyfikatorem wariantu. Podsumowanie planu przyjmuje minimalne `{entries}` (starszy pełny format zapytania nadal działa), a daty muszą mieć format RRRR-MM-DD. Mapa korzysta z `/api/suggest` i `/api/tasks/{key}/check`; Mój plan z `/api/plan/summary?today=YYYY-MM-DD`. Podczas jawnego importu obecny interfejs wysyła minimalny model do `/api/plan/restore-v3`, a nie cały plik. `/api/plan/restore` pozostaje zgodne ze starszymi klientami.

## Testy

```bash
python -m unittest discover -s tests -v
```

Opcjonalny test prawdziwego przepływu w Chromium (390 i 1440 px, również eksport i odtworzenie w nowym widoku):

```bash
python -m pip install -r requirements-dev.txt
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

Do porównania palety na rzeczywistych ekranach służy opcjonalny test (Pillow z `requirements-dev.txt`), a następnie `python tests/theme_browser.py --checkout . --screenshots ./zrzuty-motywu`. Sprawdza reprezentatywne kolory tekstu i zapisuje zrzuty; nie stanowi pełnego audytu dostępności.

Skrypt sam podnosi i zamyka serwer lokalny. Możesz wskazać istniejącą przeglądarkę (`--chromium "ŚCIEŻKA DO PLIKU"`; użyj cudzysłowów przy ścieżkach ze spacjami) lub zachować zrzuty (`--screenshots ./zrzuty`).

Testy korzystają z danych syntetycznych. Obejmują m.in. demonstracyjny przepływ **pytania → trafna i nietrafna odpowiedź → uzasadnienie → własny plan → import → podsumowanie**, brak awansu z samego samoopisu oraz ochronę treści żądań w komunikatach błędów.

**Granice interpretacji:** zadania mają ustalony klucz i można je powtarzać. Wzrost liczby poprawnych odpowiedzi może oznaczać znajomość pytań. Do decyzji rozwojowej dołącz rzeczywistą próbę działania, rozmowę i własną ocenę; wynik nie służy do wydawania orzeczeń o osobowości, zatrudnieniu lub uprawnieniach.

### Jedna komenda weryfikacyjna

`python scripts/verify.py` uruchamia testy jednostkowe i API oraz kontrolę składni i testy JavaScript (sprawdzony lokalnie Node.js 24, również wybrany w konfiguracji CI). Zwrot niezerowy oznacza niepowodzenie przynajmniej jednej kontroli. Opcjonalnie `python scripts/verify.py --browser --artifacts ./zrzuty-regresji` uruchamia też zestaw utrzymywanych testów Chromium (wymaga Playwright z zainstalowanym Chromium oraz Pillow i pypdf) i zapisuje jawny raport JSON. `--chromium ŚCIEŻKA` pozwala wskazać lokalną przeglądarkę. Dane testowe są syntetyczne. Skrypt nie publikuje kodu ani wyników.

Workflow `Quality checks` wykonuje pierwszy wariant po przyszłym push lub pull request; nie wdraża aplikacji i nie wymaga sekretów. Wykonanie na GitHub Actions należy zweryfikować osobno po publikacji.

Pełną regresję Chromium można też świadomie uruchomić w **Actions → Chromium regression (manual) → Run workflow**, gdy definicja workflow znajdzie się w repozytorium i Actions są dostępne. Nie uruchamia się ona po push ani pull request; wybór uruchomienia należy do Ciebie, ponieważ może zużyć minuty GitHub Actions. Używa Pythona 3.12, Node.js 24 i Chromium zarządzanego przez Playwright. Limit całego zadania to 60 minut. Syntetyczne zrzuty i raport `verification.json` są dostępne jako artefakt `aivadir-chromium-proof` przez 3 dni (również wyniki częściowe po błędzie, jeśli powstały). Nie potrzebuje sekretów, prywatnych plików planu ani wdrożenia. Workflow sprawdzono statycznie i zweryfikowano polecenia lokalnie; nie uruchamiano go na GitHub Actions.
