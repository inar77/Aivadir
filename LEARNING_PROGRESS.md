# Porównanie dwóch zapisów

Dwa kliknięcia „Zapisz tę próbę w historii” mogą zachować także **częściowe** wyniki.
Zestawienie ma odpowiedzieć na dwie różne rzeczy:

- **Czy rozwiązałem więcej zadań?** Dla tego samego obszaru i obsługiwanej wersji można porównać liczbę odpowiedzi. Wynik może spaść, jeśli drugi zapis dotyczy nowej, krótszej próby.
- **Czy więcej odpowiedzi było trafnych na tych samych zadaniach?** Zapis historyczny nie zawiera identyfikatorów pytań. Równie liczne niepełne zbiory mogą dotyczyć zupełnie innych przykładów. Różnicę trafnych odpowiedzi pokazujemy tylko wtedy, gdy oba zapisy obejmują **wszystkie** próby w tym obszarze, z obecnego banku i przy tej samej metodzie.

Przykład: poprzednio 1 trafna na 2 wykonane, teraz 3 trafne na 3 wykonane, bank zawiera 4. Możemy powiedzieć „o jedną odpowiedź więcej”, **nie** „poprawa o dwa punkty”. Przy 2/4 i 3/4, jeżeli w obu zapisach **wykonano 4/4**, różnica wynosi +1 trafna odpowiedź. To opis tych ćwiczeń, nie pewność opanowania umiejętności; ponowne rozwiązanie znanego przykładu nie jest niezależnym sprawdzianem.

## Dobrowolne, minimalne dane

`POST /api/learning-progress` nie zapisuje danych i nie modyfikuje innych raportów ani planu. Interfejs powinien uruchomić porównanie **po wyraźnej decyzji użytkownika**, nie przy imporcie, otwarciu historii ani w tle. Dwa wybrane wpisy redukuje do identyfikatorów **znanych obszarów**, wersji banku/metody i liczników. Nie wysyła pełnego dziennika, dat, identyfikatorów prób, zapisanych etykiet, surowych odpowiedzi ani profilu. Stare, nieznane obszary pozostają w archiwum; nie są zamieniane na zera. Numery wersji i liczniki pochodzą z przekazanych podsumowań, a nie z certyfikowanej weryfikacji wpisu.

Minimalne ciało z przykładowym jednym obszarem:

```json
{
  "previous": {
    "bank_version": "work-samples.v2",
    "method_version": "evidence.v2",
    "skills": [{"id":"precision", "attempted":2, "correct":1, "total":4}]
  },
  "current": {
    "bank_version": "work-samples.v2",
    "method_version": "evidence.v2",
    "skills": [{"id":"precision", "attempted":3, "correct":3, "total":4}]
  }
}
```

W odpowiedzi `progress.v1` pole `rows` zawiera pięć obszarów w stałej kolejności. Dla przykładu powyżej w wierszu `precision` zachodzi `comparison="partial"`, `delta_attempted=1`, `delta_correct=null`. **Null to nie zero**; jeśli istnieje wiersz z `attempted=0`, rzeczywiście nic w tym obszarze nie rozwiązywano. Brak podsumowania i brak obszaru w dostarczonym zapisie są wyraźnie rozróżniane.

| Kod porównania | Co można stwierdzić |
| --- | --- |
| `no_current` | Nie wybrano bieżącego zapisu. Brak różnic. |
| `no_baseline` | Jeden zgodny zapis; widać liczby, nie zmianę w czasie. |
| `version_mismatch` | Wybrane wpisy mają różne wersje banku lub metody. |
| `unsupported_version` | Wersja nie jest obecnie obsługiwana, nawet jeśli oba wpisy podają tę samą. |
| `scope_mismatch` | W którymś zapisie brakuje obszaru lub liczność całego banku dla obszaru się nie zgadza. |
| `partial` | Jedna lub obie próby niepełne. Wolno porównać tylko liczbę wykonanych zadań. |
| `comparable` | Oba wpisy pełne w danym obszarze przy aktualnym banku i metodzie. Różnica trafnych jest obliczalna. |

`next_step` nie jest stopniem, oceną predyspozycji ani kwalifikacją. Brak aktualnych danych prowadzi do próby w bieżącym zestawie, gdy zapis zawiera nietrafną odpowiedź, proponujemy ćwiczenie z tego obszaru w Laboratorium. Dla częściowego zapisu z samymi trafnymi odpowiedziami sugerujemy dalszą próbę; dla pełnego poprawnego wyniku można zastosować metodę w innym przykładzie. Archiwalna poprawność nie zmienia zachowanych odpowiedzi. Wybór nadal należy do osoby uczącej się.

Klient może opcjonalnie jawnie przesłać **wyłącznie** identyfikatory i stany katalogowych zadań w `plan` (np. `{"quality":"planned"}`) oraz ograniczenia `conditions` (np. `{"sector":"industry","minutes":30,"onsite":false}`). Tylko przy pełnym poprawnym wyniku i znanych warunkach można przejść do istniejącego, otwartego, dostępnego zadania planu. Nie wybieramy zadań ukończonych; bez warunków nie zgadujemy, gdzie lub jak długo użytkownik może ćwiczyć. Użytkownik, który nie chce udostępnić planu, nadal otrzyma pełne zestawienie i dalszą próbę/ćwiczenie. Domyślne minimalne wywołanie nie obejmuje ani planu, ani warunków.

Testy: `python -m unittest discover -s tests -p test_learning_progress.py -v`.

W interfejsie pierwotny tekst nieznanej wersji pozostaje lokalnie; serwer dostaje anonimowe oznaczenie zachowujące zgodność lub różnicę między wybranymi wersjami. Różnych zapisów o równej dacie nie przedstawiamy jako chronologicznego postępu.
