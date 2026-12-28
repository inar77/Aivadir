# Wznawianie planu bez przeliczania starych odpowiedzi

Próby zapisują indeks opcji. Indeks ma sens tylko wraz z dokładnym zestawem pytań i metodą. Wcześniejszy plik v1/v2 nie zapisywał wersji szkicu; pozycji „1” z tego pliku nie wolno uznać za odpowiedź z dzisiejszego banku, nawet jeśli ID i historia wyglądają znajomo. **Nigdy nie oceniamy takiego szkicu.** Zachowujemy plan, historię istniejących podsumowań i oddzielony lokalny szkic. Ten ostatni nie jest nowym wynikiem i nie wchodzi do rekomendacji.

## Lokalny plik v3

Istniejące `profile`, `entries`, `samples` (stan ćwiczeń) i `history` pozostają. Format `history.version=1` nie zmienia się. W pliku nie ma top-level `assessment`. Zamiast niego:

```json
{
  "assessment_draft": {
    "encoding": "choice-index.v1",
    "bank_version": "work-samples.v2",
    "method_version": "evidence.v2",
    "answers": {"behavior": {"diagnosis": null}, "samples": {"cycle": 1}},
    "saved_snapshot_id": null
  },
  "detached_drafts": []
}
```

`assessment_draft` może być null, zatem ukończone podsumowania i plan istnieją bez aktywnego szkicu. W `detached_drafts` ten sam kształt przechowuje starsze dane, także `bank_version` i `method_version` równe **oba** null (dawny format bez wersji). W tym miejscu zapisane indeksy są tylko archiwalne. Nawet przy powrocie do wcześniejszego banku odłączony szkic nie aktywuje się sam. `saved_snapshot_id` to jedynie lokalna wskazówka; nie dowód pochodzenia danych. Aktywne `history.active_attempt_id` musi być równe `assessment_draft.saved_snapshot_id` (albo null w obu polach); aktywny link do podsumowania innej wersji zostaje wyzerowany, a sam wpis historii pozostaje.

Identyfikatory pytań: 1–40 znaków `^[a-z0-9][a-z0-9_-]*$`, z wykluczeniem `constructor`, `prototype`, `__proto__`. Dla obecnego kodowania, `behavior` ma wartości całkowite 0–3 lub null, `samples` 0–2 lub null; oba pola to obiekty, maksymalnie po 128 różnych ID. Wersje składają się z 1–40 znaków `[a-zA-Z0-9._-]`. `detached_drafts` mieści do 4 szkiców. Gdy import wymaga kolejnego miejsca, nie zastępuj bieżącego planu ani nie wyrzucaj starego wpisu; poproś o zachowanie oryginalnego pliku. Zachowuj jawne klucze z null i odłączone szkice. Nie stwarzaj wpisu dla naprawdę pustych map w v1/v2 bez wskaźnika historii. Granica całego pliku 512 KiB. Błędne typy, dodatkowe pola i niepełne rewizje v3 są błędami struktury, nie powodem do zgadywania. Formaty przyszłe lub obce: zachowaj plik do późniejszego importu.

Referencyjna implementacja Python: `parse_local_journal(bytes)` czyta plik, wewnętrznie wywołuje `upgrade_local_journal(data)` i zwraca `LocalRestoreResult`. Przy niezgodnej rewizji, brakującym ID albo szkicu v1/v2: plan i zapisane podsumowania są zachowane, surowe odpowiedzi stają się nieaktywne. Historyczne `active_attempt_id` wyzerowane, snapshoty bez przeliczenia. Dotychczasowe pliki v1/v2 i polecenie CLI `--save` zachowują swój format. Oddzielna opcja `--save-v3 PLIK` pozwala wznowić **nowe** odpowiedzi wykonywane w terminalu; nigdy nie przypisuje dzisiejszej wersji starym plikom. Plik v3 nie jest akceptowany przez dawną trasę HTTP i odwrotnie. Silnik nie oblicza ocen podczas wznawiania. Oryginał argumentu nie jest modyfikowany; błędny import nie daje stanu do zastosowania.

## Nowy kontrakt HTTP

`POST /api/plan/restore-v3`. Minimalna projekcja modelu `RestoreV3Request` różni się od lokalnego pliku:

```json
{
  "version": 3,
  "profile": {"skills":{"analysis":null,"tech":null,"detail":null,"planning":null,"communication":null,"writing":null},"topics":[],"goal":"explore","sector":"all","style":[null,null,null],"minutes":30,"onsite":false},
  "entries": {"line":{"done":false,"due":"2026-12-29"}},
  "samples": {},
  "assessment_draft": null
}
```

Pole `assessment_draft` jest wymagane, lecz może być null. Przy wysłaniu obecnego szkicu zawiera tylko `encoding`, `bank_version`, `method_version`, `answers`, **bez** `saved_snapshot_id`. W żadnym przypadku nie wysyłaj `history`, `detached_drafts`, starego unversioned `assessment`, nazw plików, dat archiwum, odłączonych UUID ani notatek. Nie wysyłaj odpowiedzi z nieznanej rewizji lub nieznanym identyfikatorem; waliduj na podstawie aktualnego, pobranego `/api/assessment` i wyślij null. Browser może użyć lokalnego odpowiednika `project_restore`. Serwer sam weryfikuje aktywny kandydat, nawet jeśli klient się pomyli i wyśle nieaktualny szkic.

Odpowiedź zawiera znormalizowane standardowe pola profilu i planu, `assessment_draft` oraz `draft_status`:

| Status | Co robi serwer | Co robi klient |
| --- | --- | --- |
| `empty` | brak kandydata, draft null | plan bez aktywnego szkicu |
| `ready` | dokładna bieżąca, zapieczętowana rewizja i poprawne ID oraz opcje; zwraca kandydata | możesz wznowić go po przetworzeniu całego pliku |
| `version_mismatch` | inna rewizja lub niezgodna pieczęć; zwraca draft null | zachowaj kandydat jako odłączony, nie oceniaj ani nie przesyłaj do oceny |
| `question_mismatch` | we właściwej rewizji jest obcy identyfikator; zwraca draft null, nie częściowy | zachowaj całość odłączoną, nie filtruj pojedynczych odpowiedzi |

Błędy strukturalne/typów zwracają stałe 422 bez odbicia danych, większe niż 512 KiB: 413; `Cache-Control: no-store`; brak sesji. Nawet obcy, poprawny strukturalnie szkic wysłany przez klienta nie jest odsyłany ani oceniany. `ready` oznacza zgodność strukturalną, nie zweryfikowaną poprawność odpowiedzi, autorstwo czy certyfikat.

## Pieczęcie rewizji

`journal_seal.py` przypina obecne ID banku do SHA-256 kanonicznej, uporządkowanej treści (pytań, kolejności ID i opcji, kluczy, opisów, odpowiedzi samoopisu). Wersję metody wiąże z kanonicznymi regułami AST z `assessment.py` oraz ograniczeniami opcji, etykietami/wiedzą o zadaniach. To wewnętrzna kontrola zgodności, nie podpis pliku użytkownika. Przy zmianie sensu danych lub wyniku należy nadać **nową wersję**, zweryfikować nową treść, dodać jej osobną pieczęć i odpowiednio zmienić testy. Nie należy po prostu nadpisywać starej sumy. Testy wykrywają niezmieniony numer po przestawieniu opcji, zmianie klucza lub zmianie reguły; same spacje/komentarze nie wpływają na AST. W razie braku źródła lub niezgodności przy starcie trasa nie zezwala na automatyczne wznowienie. Wersje źródłowo testowane pełnym runtime: Python 3.12.16; zgodność kanonicznej reprezentacji reguł porównana dodatkowo w Pythonie 3.13.5, bez zależności aplikacji na 3.13. Nieweryfikowane 3.10/3.11.

## Jak działa import w obecnym interfejsie

„Mój plan → Wczytaj plik” czyta JSON lokalnie. Gdy w karcie są już własne dane, zastąpienie wymaga potwierdzenia. Przeglądarka porównuje schemat, aktywny szkic i aktualne dane `/api/assessment`; odłącza cały szkic bez rozpoznanej wersji lub pytania. Nie wysyła go ani archiwalnych podsumowań do walidacji HTTP. Dopiero po prawidłowej odpowiedzi `/api/plan/restore-v3` zmienia bieżący plan, profil i historię. Błąd, upływ limitu czasu, przerwanie lub zmiana pracy w trakcie nie zastępują dotychczasowych danych. Nie ma automatycznego kasowania odłączonych szkiców.

„Pobierz plik” zapisuje v3. Do własnego szkicu przypisana jest para wersji użyta przy udzielaniu odpowiedzi lub przy prawidłowym wznowieniu. W czterech wywołaniach, które interpretują surowe indeksy, klient WWW przesyła tę parę; odpowiedź `409` nie powoduje przełączenia szkicu na nowszy bank. Szczegóły: [przypięcie banku i metody](REVISION_PIN.md). Mechanizm nie wersjonuje osobnych wyników minićwiczeń katalogowych (`samples`); przy zmianie znaczenia ich ID konieczne są osobne reguły.

Terminal: `python -m assess_cli --save-v3 NOWY_PLIK.json` zapisuje nową sesję w tym samym formacie, bez tworzenia migawki wyniku. Dotychczasowe `--save NOWY_PLIK.json` nadal tworzy v1: w WWW odzyskasz plan, zaś dawne surowe odpowiedzi pozostaną nieaktywne. Obie opcje nie nadpisują pliku. To niezaszyfrowane dane do własnego użytku.

[Instrukcja użytkownika](docs/przenoszenie-planu.md). Weryfikacja: `tests/test_journal_v3.py`, `tests/journal_browser.py`, `tests/cli_journal_browser.py` i `tests/revision_client_browser.py`. Używają syntetycznych danych; nie potwierdzają działania na każdym urządzeniu ani gotowości do wdrożenia.
