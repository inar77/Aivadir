# Aivadir: architektura i granice danych

Aivadir działa lokalnie jako aplikacja FastAPI z interfejsem HTML/CSS/JavaScript. Nie potrzebuje zewnętrznego modelu AI. Serwer liczy raporty na żądanie; nie prowadzi kont, rejestru pracowników ani bazy osobistych wyników.

## Przepływy

| Wejście użytkownika | Obliczenie w Pythonie | Wynik w przeglądarce |
| --- | --- | --- |
| Pracownia, odpowiedzi na próbki | assessment.py, assessment_catalog.py | Trafne, nietrafne i pominięte odpowiedzi; pełne wyjaśnienie |
| Kierunek rozwoju | development.py | Zadania do dobrowolnego wypróbowania, kolejne kroki i kryteria |
| Ścieżki zawodowe | career_exploration.py | Te same przykłady ról dla wszystkich, związane ćwiczenia i warunki |
| Laboratorium / Teczki | practice_lab.py / casebook.py | Oddzielna informacja zwrotna, bez zmieniania raportu |
| Własny plan | planner.py | Terminy, kolejność i zakres pracy, brak automatycznego zaliczenia |
| Porównanie prób | learning_progress.py | Liczniki z dwóch jawnie wybranych zapisów, następny krok |
| Propozycja tygodnia | study_week.py | Możliwe rozmieszczenie wybranych zadań w jawnie podanych budżetach dni |
| Własne zadania | custom_tasks.py | Warunki i dowody na podstawie prób; decyzja o działaniu należy do użytkownika |

## Odpowiedzialność modułów

- **Katalogi** przechowują autorskie przykłady, identyfikatory, jednostki i wersje. Publiczne pytania nie zawierają kluczy; wykonanie przykładu nie stanowi formalnego egzaminu.
- **Reguły domenowe** są oddzielone od renderowania, można je wywoływać bez przeglądarki i testować na danych syntetycznych. Zapisane liczniki są opisem odpowiedzi, nie uwierzytelnionym pomiarem zdolności.
- **Granica HTTP** waliduje strukturę, ogranicza ciało żądania do 512 KiB, nie powtarza przesłanych pól/wartości w błędach walidacji. Minimalne endpointy nie potrzebują całego dziennika.
- **JavaScript** odpowiada za nawigację, świadomy wybór użytkownika, diagramy, walidację odpowiedzi serwera i anulowanie nieaktualnych żądań. Nie jest ostatecznym kluczem odpowiedzi.
- **Pamięć karty / plik JSON**: plan i historia pozostają lokalne; odświeżenie niezapisanego stanu może go utracić. Importowany plik jest edytowalny; nie stanowi niepodrabialnego certyfikatu. Plik eksportu nie jest szyfrowany.

## Weryfikacja

`python scripts/verify.py` sprawdza testy Pythona i składnię JS bez publikacji. Wariant z `--browser --artifacts ./zrzuty-regresji` uruchamia scenariusze rzeczywistej aplikacji na lokalnym serwerze. Wyniki testów dotyczą zdefiniowanych scenariuszy; nie potwierdzają gotowości do wdrożenia komercyjnego, trafności psychometrycznej, zgodności WCAG ani testów fizycznych urządzeń.

Wymagania przed udostępnieniem aplikacji na serwerze: analiza operatora i logów, TLS, testy przeglądarek i dostępności oraz świadomy przegląd formatu eksportu. Brak logowania i brak serwerowego zapisu nie oznaczają braku przesyłania danych.
