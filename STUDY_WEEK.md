# Czy mój plan mieści się w tygodniu?

Wybierz zapisane ćwiczenia i podaj tyle minut, ile rzeczywiście możesz im poświęcić w wybranych dniach. Jedna data wystarczy do zaplanowania pojedynczej sesji; w całym podglądzie może być do siedmiu dat mieszczących się w siedmiu kolejnych dniach kalendarzowych. Brak podanej daty nie oznacza dostępności. Zero to jawnie podany zerowy budżet. Nie określamy godzin rozpoczęcia, przerw ani czasu dojazdu.

Przykład: masz wolne 45 minut w pierwszym dniu i 30 w drugim. Analiza linii trwa 30 min, instrukcja 45 min. Jeśli zaczniemy od linii w pierwszym dniu, długie ćwiczenie się nie zmieści. Podgląd proponuje *instrukcję pierwszego dnia i linię drugiego*, dzięki czemu jest miejsce na oba.

**Zasady:**
- Tylko wybrane przez Ciebie zadania z katalogu, najwięcej osiem. Czas i potrzeba stanowiska pochodzą z katalogu, nie z dowolnego tekstu. Zadania już ukończone są wymienione osobno, bez zajmowania czasu.
- Całe ćwiczenie mieści się w jednym dniu. Zadania wymagające stanowiska mogą wejść tylko w dni, dla których zadeklarowano taki dostęp. Termin obejmuje podaną datę; po tej dacie nie umieszczamy zadania w proponowanej sesji.
- Propozycja mieści **największą liczbę** wybranych ćwiczeń. Przy równej liczbie preferuje zestaw z bliższymi terminami, następnie stałą kolejność katalogu. Dla tego zestawu wybiera wcześniejszy dostępny dzień najpierw dla wyższych priorytetów. Dwie krótkie czynności mogą zatem wyprzedzić jedną długą. Możesz zmienić wybór i porównać inną konfigurację.
- Nic nie jest automatycznie zapisane, przeniesione ani zaliczone. To plan **Twojej nauki**, nie grafik pracowników ani rezerwacja rzeczywistego stanowiska.

## API

`POST /api/study-week` przyjmuje wyłącznie minimalny wybór, bez profilu, historii, notatek, danych osób lub pełnego dziennika. Serwer nie widzi Twojego planu inaczej niż przez przekazane pozycje i nie utrwala zgłoszenia. Daty mają format `YYYY-MM-DD`, bez godziny i strefy czasowej.

```json
{
  "entries": [
    {"id":"line", "done":false, "due":"2026-12-29"},
    {"id":"guide", "done":false, "due":null}
  ],
  "days": [
    {"date":"2026-12-28", "minutes":45, "onsite":false},
    {"date":"2026-12-29", "minutes":30, "onsite":false}
  ]
}
```

`entries[].duty` jest opcjonalną flagą z istniejącego planu: zachowuje jego alternatywną, autorską nazwę zadania bez przesyłania tekstu użytkownika. Nie zmienia terminów, dostępności ani priorytetu. `onsite` domyślnie oznacza *nie zadeklarowano*. Każdy budżet ma 0–480 minut; identyfikatory zadań i daty muszą być unikalne.

Odpowiedź `study-week.v1` zawiera chronologiczne `days` z listą zadań oraz czasem wykorzystanym/wolnym dla każdego dnia, `completed_ids`, `conflicts` i sumy w `summary`. Każde wybrane zadanie figuruje **raz**: w przydzielonym dniu, liście ukończonych albo konfliktach.

| Powód konfliktu | Wyjaśnienie |
| --- | --- |
| `before_window` | Termin wypada przed pierwszą wybraną datą. Nie oznacza automatycznie „spóźnione dziś”. |
| `onsite_unavailable` | Do tego ćwiczenia potrzebne jest stanowisko, bez zadeklarowanego dostępu w dozwolone dni. |
| `no_minutes` | We wszystkich pasujących dniach zadeklarowano 0 minut. |
| `short_day` | Żaden pasujący budżet sam nie wystarczy na niepodzielną sesję. |
| `capacity_taken` | Zadanie samo zmieściłoby się w dniu, ale w tej propozycji miejsce zajęły inne wybrane ćwiczenia. |

Gdy istnieje pasujący dzień, `best_day` wskazuje najmniejszy brak wolnego czasu w **tej konkretnej propozycji**. `extra_minutes` to dokładnie czas zadania minus wolne minuty w tym dniu; `related_ids` to zaplanowane tam zadania. To **nie** nakaz wydłużenia pracy ani twierdzenie o minimalnym koszcie po przetasowaniu całego tygodnia. Dla terminu przed oknem lub braku stanowiska zwracamy null zamiast sugerować fikcyjne minuty.

Dla ośmiu ćwiczeń dokładne rozwiązanie jest małe: w każdej dacie przechowujemy najlepsze rozmieszczenie dla danego podzbioru wykonanych zadań. Testy publicznego kontraktu zawierają niezależne, bezpośrednie sprawdzenie kombinacji dat dla 240 syntetycznych planów: `python -m unittest discover -s tests -p test_study_week.py -v`.
