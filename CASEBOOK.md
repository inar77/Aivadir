# Teczki robocze

**Laboratorium → Teczki robocze.** Wybierz wiersz w arkuszu źródłowym, wpisz własny wynik, a potem wskaż wniosek uzasadniony danymi. Wszystkie dane są fikcyjne. To trening dla samej osoby ćwiczącej, nie ocena predyspozycji do pracy.

| Teczka | Co robisz |
| --- | --- |
| Odbiór trzech zestawów | Odliczasz opakowanie, porównujesz masę netto z planem i odróżniasz obserwację od domysłu. |
| Okno w pracowni | Na osi znajdujesz ciągłe okno między gotowością próbki, dostępnością sali i odbiorem. Liczysz także zapas ujemny lub zerowy. |
| Nakład małej drukarni | Uwzględniasz dostawę i wcześniejsze rezerwacje. Wskazujesz największy niedobór wobec nowego zamówienia. |
| Ruch arkuszy na tacach | Odtwarzasz stan po każdym wpisie. Chwilowe przepełnienie może zniknąć przed końcem obserwacji. |
| Kontrola załączników | Porównujesz zatwierdzony rejestr z dostawą. Duplikat ani inny numer wydania nie zastępują brakującego pliku. |

Pięć teczek po trzy warianty daje 15 zestawów danych. Jeden błędny wybór nie przekreśla poprawnego obliczenia dla wybranego wiersza. Python rozpatruje osobno wybór, obliczenie i wniosek. Po wysłaniu widzisz, które czynności odpowiadają danym, a po rozwinięciu wyjaśnienia także rachunek oparty na danych z Twojego wariantu; przy całkowicie zgodnym rozwiązaniu wyjaśnienia pojawiają się od razu. Wariant można powtórzyć od początku. Można wrócić do wcześniejszego etapu przed wysyłką; zmiana wybranego wiersza unieważnia dalsze odpowiedzi.

## Jak pracować z arkuszem

- Wskaż rekord w samej tabeli lub na osi. Możesz kliknąć wiersz albo użyć Tab, strzałek i spacji. Po cofnięciu do pierwszego kroku fokus wraca do zaznaczonego rekordu.
- W „Kontroli załączników” kliknięcie materiału z rejestru zaznacza **wszystkie** jego kwity, także inne wydania. Nie wybiera odpowiedzi. Porównaj ich wersje samodzielnie.
- W opcjonalnym **Brudnopisie** każdy wiersz ma własne pole robocze. Nie liczymy wpisanych działań i nie przesyłamy ich do serwera, profilu ani eksportu. Notatki znikają po rozpoczęciu następnej próby, opuszczeniu widoku lub odświeżeniu strony.

## Poprawa rozumowania

- Wynik niepełny pokazuje konkretne czynności, a nie ocenę użytkownika. Jeśli zachowano poprawny rachunek dla niewłaściwego rekordu, jest on wyraźnie tak opisany.
- Wybierz **Wróć do wyboru / obliczenia / wniosku**, aby rozpocząć poprawę od pierwszej czynności wymagającej ponownego spojrzenia, zachowując wpisane wartości i brudnopis. Zmiana rekordu usuwa zależne odpowiedzi; żadna spodziewana odpowiedź nie jest wstawiana automatycznie.
- **Pokaż pełne wyjaśnienie** jest dostępne od razu po ocenie odpowiedzi. Po powrocie do edycji możesz również rozwinąć wyjaśnienie poprzedniej próby. To dobrowolny trening, nie zamknięty egzamin: API już zwróciło komentarz i klucz. Każde świadome ponowne wysłanie trafia do Pythona w dotychczasowym formacie; żaden wynik nie jest zapisywany.

## Edycja 3 (casebook.v2)

Dwie rodziny zaawansowane otrzymały nowe, równorzędne wnioski. Pozostałe trzy rodziny mają tę samą treść. W trzecim wariancie ruchu stan przekracza pojemność dopiero po ostatnim wpisie, a dwie inne tace jedynie dochodzą do pojemności. W trzecim wariancie rejestru pojawiają się trzy rzeczywiste braki w innym zeszycie. Pozycja poprawnego rekordu i notatki nie tworzy prostego cyklu a/b/c w tych dwóch rodzinach. Wszystkie starsze arkusze i odpowiedzi v1 zachowano.

Nowa notatka ruchu wymaga wskazania pierwszego zapisanego momentu przekroczenia. Wszystkie trzy opcje mają odrębne godziny i tę samą długość, bez podawania stanu końcowego, który mógłby zdradzić wybór. Stan końcowy i jego znaczenie objaśnia serwer po ocenie. Porównanie rejestru nie podaje numeru wydania ani nie powtarza tej samej liczby pozycji we wszystkich trzech notatkach; jedna niepoprawna notatka ma taką samą liczbę materiałów jak poprawna. Żadna odpowiedź oparta na najczęściej wymienionych materiałach nie daje klucza. Są to ćwiczenia, nie chroniony egzamin — klucz i komentarz otrzymuje się po świadomym przesłaniu.

## Zakres i kontrakt

- Niezależny moduł: dotychczasowe 5 krótkich ćwiczeń po 3 warianty działa dalej. Teczki nie modyfikują profilu, historii prób, mapy ani planu. Brak trwałego zapisu odpowiedzi: opuszczenie teczki lub odświeżenie rozpoczyna nową próbę. Nie ma logowania, telemetryki ani rankingu.
- Python: `casebook.py`. Ten sam fikcyjny wariant jest zawsze odtwarzalny. Źródła i klucz są rozdzielone; endpoint GET nie zwraca oczekiwanych odpowiedzi. Szablony UI i lokalne rysunki: `static/casebook.js`, `static/casebook.css`.
- `GET /api/casebook` (lub `?edition=1`) nadal wylicza oryginalny katalog 3 teczek / 9 wariantów. Rozszerzenie jest jawne: `GET /api/casebook?edition=2` dodaje `flow` i `documents` w wersji `casebook.v1`. `GET /api/casebook?edition=3` zwraca pięć rodzin w wersji `casebook.v2`. Wcześniejsze oba katalogi zachowują dokładnie swoje odpowiedzi.
- `GET /api/casebook/{weigh|schedule|edition|flow|documents}?variant=0..2` daje źródła i pytania. Nie zmieniono formatu próby `casebook.v1`, istniejących danych, ID ani kluczy. Dla nowej wersji dołącz `&edition=3`, a otrzymasz `version: 'casebook.v2'`. Domyślna i jawna edycja 1–2 pozostają odpowiedziami v1. Dla przepływów dostajesz stan otwarcia i podpisane zmiany netto; dla zeszytów numer wydania, wymagane kody i kwity w formacie `kod:wydanie`.
- `POST /api/casebook/{id}/check`: pola `version` (= `casebook.v1` domyślnie lub z `?edition=1/2`), `variant` (0–2), `row_id` (`a`/`b`/`c`), `value` (liczba całkowita od −9999 do 9999) i `decision_id` (`n1`/`n2`/`n3`). Dla nowej wersji przesyłaj `POST /api/casebook/{id}/check?edition=3` z `version: 'casebook.v2'`, pozostałe pola bez zmian. Niezgodność edycji i wersji zwraca 409 **przed oceną odpowiedzi**, bez ujawniania klucza. Klient odrzuca odpowiedź dotyczącą innego wariantu, wyboru lub rewizji. Każdy z trzech kroków dostaje komentarz; nie generujemy punktacji personalnej.
- To pomoc do samodzielnej nauki, nie sprawdzian uniemożliwiający odczyt klucza przez wielokrotne żądania ani psychometrycznie zweryfikowany test. Brak synchronizacji postępów. Przeglądarkowe testy automatyczne dotyczą Chromium, nie fizycznego telefonu.

### Migracja klienta

Nowy interfejs zaczyna od negocjacji `edition=3`. Jeżeli wcześniejszy serwer odrzuca nieznaną edycję (404/422), tylko nowa, pusta próba korzysta z katalogu `edition=2`. Starszy serwer ignorujący ten parametr może bezpośrednio zwrócić znaną wersję `casebook.v1`. Zawsze wczytujemy i zatwierdzamy kartę w otrzymanej rewizji, z kontrolą wersji każdego GET i POST. Sprzeczna wersja lub 409 wymaga świadomego rozpoczęcia arkusza od nowa; odpowiedzi nie są przenoszone ani automatycznie wysyłane ponownie w innej wersji. Nie ma możliwości zapisania/dopisywania prób do historii.

Poprzedni klient nadal działa z niezmienionym edycją 1/2 i domyślnymi endpointami v1. Dla świadomego lokalnego podglądu poprzedniej edycji nowym interfejsem użyj `/?casebook-edition=2`. Testy historycznego UI przechodzą przez ten tryb, ich pierwotne oczekiwane odpowiedzi pozostają identyczne.

## Sprawdzenie lokalne

W katalogu aplikacji po zainstalowaniu istniejących zależności:

```sh
python -m unittest discover -s tests -p 'test_casebook*.py' -v
python tests/casebook_browser.py --chromium /ścieżka/do/chromium --shots /tymczasowy/katalog
python tests/casebook_workbench_browser.py --chromium /ścieżka/do/chromium --shots /tymczasowy/katalog
python tests/casebook_feedback_browser.py --chromium /ścieżka/do/chromium --shots /tymczasowy/katalog
python tests/casebook_edition3_browser.py --chromium /ścieżka/do/chromium --shots /tymczasowy/katalog --baseline /zamrożone/źródła/v1
python tests/casebook_edition_compat.py --baseline /zamrożone/źródła/v1
```

W teczce dokumentowej kompletny słownik (pola `facts` o etykietach `Kod M`, `Kod O` itd.) pochodzi z Pythona. Słownik pozwala rozwiązać ćwiczenie wyłącznie na podstawie publicznego arkusza, również bez interfejsu. W widoku graficznym każdy kwit ma już pełną nazwę; same kody z legendą można rozwinąć.
