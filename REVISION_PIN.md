# Przypięcie banku i metody do próby

Bezpieczne wczytanie pliku v3 to połowa historii. Jeśli po jego wczytaniu serwer wdroży nową wersję, same indeksy odpowiedzi nie wskazują już bezpiecznie opcji. Dlatego cztery istniejące trasy przyjmujące surowe `AssessmentAnswers` mają opcjonalny pin. Obydwa zgodne numery są weryfikowane podczas **tego samego żądania, zanim walidator użyje identyfikatorów dzisiejszych pytań i zanim silnik obliczy wynik**. W standardowej instancji aplikacji katalog jest niemutowalny przez cykl życia jej procesu.

## Kontrakt

Trasy HTTP:
- `POST /api/assessment`;
- `POST /api/development` (zachowuje dotychczasowe opcjonalne `focus_id`);
- `POST /api/career-exploration`;
- `POST /api/custom/match` (również używa surowych prób jako danych źródłowych do własnych zadań, zachowuje pole `board`).

W każdej dodajemy do istniejącego JSON **opcjonalną parę pól najwyższego poziomu**:

```json
{
  "bank_version": "work-samples.v2",
  "method_version": "evidence.v2"
}
```

Wartości zawsze pobieramy z `GET /api/assessment` i **utrwalamy w chwili rozpoczęcia nowej próby**; przy odzyskaniu v3 zachowujemy wersję oryginalnego aktywnego szkicu zaakceptowanego przez `/api/plan/restore-v3`. Nie zastępuj wersji starego szkicu najnowszym numerem po odpowiedzi 409. Nie pobieraj tych wersji z raportu rozwoju: `development.method_version = development.v1` opisuje inny algorytm, nie rewizję sposobu kodowania i liczenia prób. Szkic pozbawiony pochodzenia nie jest aktywnym szkicem.

| Dane w żądaniu | Odpowiedź |
| --- | --- |
| Brak obu pól | Stary kompatybilny kontrakt, bez gwarancji pochodzenia indeksów. |
| Obie zgodne wersje i zgodna pieczęć kodu | Identyczna odpowiedź jak dotychczas po walidacji danych. |
| Obie poprawne składniowo, któraś inna lub kod bez zgodnej pieczęci | Stały 409, bez interpretacji indeksów; także jeśli stary ID pytania nie występuje już w obecnym banku. |
| Jedna wersja, null, liczba, boolean, zbyt długi lub obcy format | 422, brak oceny. |
| Bieżące wersje, nieznane ID lub wadliwa odpowiedź | 422, brak oceny. |
| Ponad 512 KiB | Istniejące 413 przed analizą JSON. |

Stały konflikt:

```json
{"code":"assessment_revision_mismatch","detail":"Zestaw prób się zmienił. Zachowaj szkic bez oceny i rozpocznij nową próbę."}
```

Nie powtarzamy wersji klienta, danych profilu, pytań ani odpowiedzi w błędzie. Nie zapisujemy stanu. `Cache-Control: no-store`; brak sesji. Format odpowiedzi, ranking wyłącznie ćwiczeń rozwojowych, wersje osobnych raportów i bank pozostają takie jak dotychczas. Nie dodajemy pól wersji do niezwiązanych tras `/api/plan/restore`, `/api/custom/restore`, `/api/tasks/{key}/check`, `/api/practice`, `/api/learning-progress`, `/api/study-week`.

## Obecny klient WWW

`static/revision-client.js` dodaje obie wersje do czterech powyższych żądań. Przy osobistych odpowiedziach pochodzą z aktywnego szkicu, nie z etykiety wcześniejszego raportu ani po prostu z najnowszego katalogu. Dla pustej próby lub jawnego przykładu używana jest rewizja bieżącego zestawu. Historia, daty i lokalne identyfikatory nie są częścią tej pary.

Po `409` aplikacja nie ponawia wyliczenia na nowym zestawie, nie zmienia znaczenia surowych indeksów ani nie oblicza nowego wyniku. Szkic z oryginalnymi wersjami pozostaje w karcie na potrzeby eksportu: w **Moim planie** pobierz kopię, odśwież kartę i wczytaj plik. Jeżeli bank wczytanej aplikacji jest już inny, import zachowa stare odpowiedzi wśród niewznowionych szkiców; plan i zapisane podsumowania pozostaną osobne. Gdy limit archiwum jest pełny, import odmawia zastąpienia danych zamiast je przycinać. Żaden zapis nie stanowi dowodu kwalifikacji człowieka.

`tests/test_revision_pin.py` sprawdza kontrakt serwera. `tests/revision_client_browser.py` testuje poprawne przypięcie w czterech trasach oraz rzeczywisty `409` w ścieżkach zawodowych po zmianie wersji w syntetycznym żądaniu. Kontrakt pozostaje kompatybilny ze starymi klientami: **żądanie bez obu pól nie chroni przed ponowną interpretacją indeksów innej wersji**. To ograniczenie starszego sposobu wywołania, nie gwarancja dotycząca jego danych.
