# Dane własnych zadań w Aivadir

**Dopasowanie nie potrzebuje treści.** Aplikacja porównuje pięć obszarów ćwiczeń z wymaganiami zadania, warunkami i preferencjami. Przeglądarka zachowuje tytuł, opis, kryterium ukończenia i lokalne wyszukiwanie. Do pierwszoplanowego API tej samej aplikacji wysyła tylko wznowione bieżące odpowiedzi, bieżące deklaracje, ich wersje i wymagania własnych zadań. Nie przesyła zapisanych podsumowań ani notatki z Teczki. Nie wywołuje dopasowań dla pustej tablicy.

**Archiwizacja to osobny wybór.** „Pobierz” tworzy zwykły nieszyfrowany plik JSON zawierający pełną tablicę. Przy wczytywaniu aplikacja sprawdza jego kształt i limity w przeglądarce. Wybranie pliku nie jest zgodą na transmisję: po oddzielnym potwierdzeniu całe zadania (w tym tytuły, opisy i kryteria) wysyłane są do osobnego walidatora własnego API; nie zawierają profilu ani historii prób. Anulowanie lub format niepoprawny lokalnie nie powoduje wywołania. Serwer odrzucający plik, opuszczenie widoku albo rozpoczęcie późniejszej edycji nie daje staremu importowi prawa zamienić tablicę.

## Dwa kompatybilne kontrakty

- `POST /api/custom/match`: profil, odpowiedzi do ćwiczeń, opcjonalna spójna para wersji i `board`. Aktualny interfejs wysyła `board.version: "custom.requirements.v1"` i `tasks`. Każde zadanie ma dokładnie osiem pól: `id, skill_id, secondary_skill_ids, sector, minutes, onsite, topics, status`. Identyfikator jest identyfikatorem zadania służącym do połączenia odpowiedzi z wierszem, nie identyfikatorem próby ani osoby.
- Pierwsze wydanie API nadal przyjmuje pełne `board.version: 1` z trzema polami tekstowymi i zwraca taką samą odpowiedź. To utrzymanie zgodności, nie zachęta do wysyłania opisów przez nowych klientów.
- `POST /api/custom/restore`: wyłącznie cały plik `version: 1`, bez profilu. Plik minimalny bez tekstu nie jest poprawną kopią zapasową. Schemat zapisu i raport dopasowania pozostają bez zmian.
- Brak zgodności przypiętej wersji oceny: 409 przed analizą zagnieżdżonej tablicy; nieprawidłowa zawartość przy aktualnych wersjach: 422. Walidacja ma ten sam ścisły typ, limit 40 zadań i te same domenowe warunki dla obu formatów.

To opis użycia aplikacji, nie gwarancja dotycząca polityki logów dowolnego reverse proxy, serwera produkcyjnego czy rozszerzeń użytkownika.
