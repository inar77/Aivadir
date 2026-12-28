# Twój plik planu
W **Moim planie** możesz pobrać własny plik JSON i później go wczytać. Aplikacja nie trzyma kopii na serwerze. Własne zadania nadal mają osobny plik. Pobrany JSON jest czytelny dla osoby mającej do niego dostęp.

- **Ten sam zestaw pytań i zasady oceny:** wznawiasz bieżącą próbę, łącznie z odpowiedziami „Pomiń”. Wcześniejsze, świadomie zapisane podsumowania pozostają w historii.
- **Stary format lub inne pytania:** plan, terminy i historia zostają zachowane; aplikacja nie zgaduje, co w starym zestawie oznaczała odpowiedź „C”. Dawny szkic można zachować przy następnym pobraniu pliku. W menu „Niewznowione szkice” można dobrowolnie usunąć takie szkice bez kasowania planu lub historii.
- **Plik odrzucony lub rezygnacja:** bieżące zadania i wyniki pozostają w karcie. Import pliku nie powinien nadpisać zmiany wprowadzonej już po jego potwierdzeniu. Jeśli jedno pole w tym samym obiekcie JSON pojawiło się dwukrotnie, plik zostanie odrzucony lokalnie, zanim aplikacja poprosi o zastąpienie danych.

## Kontrakt
Wersja 3 ma pola: `version`, `profile`, `entries`, `samples`, `history`, `assessment_draft`, `detached_drafts`. Tylko przy dokładnej zgodności `bank_version` i `method_version` **roboczy** szkic jest podstawą do wznowienia. Dawne zarchiwizowane podsumowanie, jego data lub etykieta nie są źródłem tych wersji. Nierozpoznany identyfikator pytania odłącza cały szkic; nie łączymy wyników z różnych banków. Wersje 1 i 2 nadal przyjmują dotychczasowe poprawne pliki. Ich nieoznaczone odpowiedzi pozostają odłączone nawet wtedy, gdy wszystkie identyfikatory pasują do dzisiejszych.

Podczas dobrowolnego importu tylko bieżący, lokalnie sprawdzony szkic może trafić z potwierdzanym profilem i planem do `POST /api/plan/restore-v3`. Zestawu UUID, odłączonych odpowiedzi i historii pliku nie wysyłamy w tym żądaniu. Dawny endpoint jest dostępny dla starszych klientów; do walidacji całego prywatnego pliku nowa aplikacja go nie używa. Stare, jawnie pominięte odpowiedzi są zachowane jako klucz o wartości null; zupełnie pusta kopia bez powiązania z historią nie zużywa miejsca w archiwum. Można zachować do czterech odłączonych szkiców. Gdy zabrakłoby miejsca, wczytywanie jest odrzucane: nie usuwamy automatycznie żadnego szkicu.

Próby zaczęte w karcie przypinają obie wersje z zestawu pytań rzeczywiście pokazanego przy odpowiedzi, a nie z ostatniego raportu czy pliku. Na osobę nie przypada globalny identyfikator. Dane z pliku nie stanowią dowodu kwalifikacji ani tożsamości.

Test w rzeczywistym interfejsie: `python tests/journal_browser.py --chromium /ścieżka/do/chromium`. Testuje v1, v2, v3, obcą rewizję, przekroczenie limitu, anulowanie, błąd lub brak odpowiedzi, równoległą edycję i powrót do historii. Używa wyłącznie danych syntetycznych.
