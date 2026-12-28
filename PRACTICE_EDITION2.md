# Krótkie Laboratorium — jawna edycja 2

Laboratorium praktyczne → Krótkie ćwiczenia. Pięć niezależnych ćwiczeń po trzy warianty, dane fikcyjne. Uczestnik rozwiązuje je dobrowolnie; nie są pomiarem osobowości, talentu, przydatności do stanowiska ani wynikami dodawanymi do osobistego raportu. Teczki robocze i bank ocen `work-samples.v2` z pieczęcią pozostają oddzielne i niezmienione.

## Dlaczego nowa rewizja

- **Diagnoza (wariant 3):** o kolejnej obserwacji decyduje suma zmian dwóch partii, a nie pojedynczy najwyższy odczyt. Nowe dane zawierają także okres szybszy niż odniesienie.
- **Dokładność (wariant 3):** nowy zestaw ma odchylenie ujemne poza zakresem, a inny dokładnie na granicy dodatniej; poprawna ocena wymaga uwzględnienia znaku i granic.
- **Planowanie (wariant 3):** długie okno nie zawsze wystarcza: materiał jest gotowy później lub kończy się czas odbioru. Jedno okno pasuje dokładnie.
- **Przekazanie (3 warianty):** wszystkie propozycje są podobnie zredagowane, zawierają rzeczowe fakty, podmiot, termin i działanie. Błędy odnoszą się do przedwczesnego potwierdzenia stanu, niezatwierdzonego projektu albo niepotwierdzonego oznaczenia; nie wystarczy wskazać najdłuższej notatki.
- **Kolejka (3 warianty):** błędne opcje odpowiadają rzeczywistym typowym błędom rachunkowym: zatrzymaniu na stanie pośrednim albo odjęciu niezrealizowanego limitu odbioru. Nie wybiera się wniosku na podstawie kolejności odpowiedzi; żadna z pięciu nowych rodzin nie układa poprawnych pozycji w prosty cykl trzech różnych miejsc.

Nie dodano rodzin ani rekordów osobowych. Wszystkie stare rodziny, warianty, opcje i komentarze nadal są dostępne bez zmiany. Warianty 1–2 pierwszych trzech rodzin pozostają identyczne merytorycznie także w nowej rewizji.

## Publiczny kontrakt

| Żądanie | Starszy `practice-v1` | Nowy `practice-v2` |
|---|---|---|
| `GET /api/practice` | domyślnie lub `?edition=1` | `?edition=2` |
| `GET /api/practice/{id}?variant=0` | domyślnie albo `&edition=1` | `&edition=2` |
| `POST /api/practice/{id}/check` | domyślnie albo `?edition=1` + `version: practice-v1` | `?edition=2` + `version: practice-v2` |

Przykład nowej odpowiedzi do ćwiczenia (struktura, bez podawania gotowego klucza):

```json
{"variant": 0, "choice": 0, "version": "practice-v2"}
```

Wybór to rzeczywisty indeks opcji 0–2 w arkuszu otrzymanej rewizji. Niezgodność edycji z `version` zwraca stały **409** (`{"detail": "Ta wersja odpowiedzi nie pasuje do edycji ćwiczenia."}`) przed obliczeniem i bez ujawnienia klucza. 422 oznacza niepoprawne parametry lub format; 404 — nieznaną rodzinę; 413 — treść powyżej istniejącego limitu. API nie zapisuje odpowiedzi ani stanu teczki. Stary klient dalej korzysta z domyślnych endpointów. Zmiana treści, danych, kolejności lub klucza w przyszłości wymaga odrębnej rewizji, nie zastąpienia istniejącej.

## Migracja interfejsu

Nowy klient rozpoczyna pusty zestaw od `edition=2`. Starszy serwer może ignorować nowy parametr i zwrócić v1; jeśli odrzuca go 404/422, klient pobiera domyślny katalog. Po otrzymaniu znanego katalogu przypina jego rewizję do wszystkich GET i POST. Odpowiedź o innej wersji nie renderuje wyniku i nie przechodzi automatycznie do starszej edycji. Użytkownik może świadomie ponownie wczytać poprzednio wybrane ćwiczenie i wariant w aktualnym zestawie; wyboru odpowiedzi nie przenosi się, a wcześniejszy GET/POST nie może zmienić późniejszego widoku. Tylko chwilowa awaria transportu pozwala ponowić identyczną próbę z zachowanym wyborem. W przypadku v1 w nowym UI widoczna jest dyskretna informacja o starszej edycji.

Do świadomego podglądu starych wariantów lub historycznej regresji w nowym UI: `/?practice-edition=1`. Dawny plik JS nie potrzebuje tego parametru. Nie zmieniamy konfiguracji, profilu, historii ani wyboru drogi rozwoju użytkownika. Ćwiczenie z własnego planu nadal otwiera tę samą rodzinę, a nie przypadkową inną.

## Sprawdzenie

```sh
python -m unittest discover -s tests -p 'test_practice*.py' -v
python tests/practice_edition_compat.py --baseline /zamrożone/źródła/wave5
python tests/practice_browser.py --chromium /ścieżka/do/chromium
python tests/practice_edition2_browser.py --chromium /ścieżka/do/chromium --shots /tymczasowy/katalog --baseline /zamrożone/źródła/wave5
```

Testy porównują całe HTTP starej rewizji, niezależnie rozwiązują wszystkie nowe dane, sprawdzają niewłaściwe rewizje, realną przeglądarkę oraz zgodność krzyżową starego/nowego klienta i serwera. Test społeczności użytkowników, fizycznych urządzeń, Safari/Firefox i czytników ekranu jest poza tym prototypem. Nie obiecujemy bezpieczeństwa zamkniętego egzaminu: komentarz i klucz są jawne po przesłaniu odpowiedzi.
