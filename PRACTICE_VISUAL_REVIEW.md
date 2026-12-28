# Krótkie laboratorium: omówienie obrazowe

Krótkie ćwiczenie pozostaje zadaniem na fikcyjnych danych. Uczestnik najpierw sam podejmuje decyzję. Po jej wysłaniu widzi poprawny tok rozumowania w odniesieniu do **tych samych danych, które dostał w zadaniu**. Nie jest to pomiar predyspozycji ani element profilu, historii ocen, doboru ról, zatrudnienia lub rekomendacji.

## Co wyjaśniają ilustracje

| Rodzina ćwiczenia | Omówienie po odpowiedzi |
| --- | --- |
| Diagnoza opóźnień | Dwie podpisane zmiany względem odniesienia, ich suma, wspólna skala ze znakiem i poprawne maksimum. |
| Kontrola masy | Odchylenie netto od planu, przedział z uwzględnieniem obu granic, odrębne kształty znacznika wewnątrz/poza zakresem. Przy wyborze uczestnika pozostaje konkretne obliczenie. |
| Planowanie okna | Jedna oś czasu dla trzech okien, rzeczywisty moment rozpoczęcia/końca, ograniczenia i część pracy wypadająca poza limitem; widoczne przypadki z zerowym zapasem. |
| Bilans kolejki | Każdy okres rozpoczyna się od rzeczywistego stanu poprzedniego, odebrane paczki i pozostałe są rozdzielone; kreskowany niewykorzystany limit nie jest przenoszony. |
| Przekazanie informacji | Pozostaje dotychczasowe uzasadnienie tekstowe. Rysunek nie dodawałby tu wyjaśnienia. |

Ilustracje są lokalnymi SVG; wszystkie dane liczbowe i warunki pozostają dostępne jako zwykły tekst. Całe istniejące uzasadnienie można otworzyć klawiaturą w natywnym rozwinięciu. Powtórzenie ćwiczenia usuwa poprzednie omówienie wraz z odpowiedzią. W zadaniu nie ma nowych wskazówek ani klucza.

## API i kompatybilność

Nowa opcja wyłącznie na żądaniu sprawdzenia, nie na GET źródła:

```http
POST /api/practice/diagnosis-delay/check?edition=2&review=1
Content-Type: application/json

{"version":"practice-v2","variant":0,"choice":1}
```

Otrzymujemy cały dotychczasowy rezultat oraz pole `review` o typie `null` lub następującej strukturze (skrócony szkic, nie kompletna odpowiedź API):

```json
{
  "revision": "practice-review.v1",
  "practice_version": "practice-v2",
  "id": "diagnosis-delay",
  "variant": 0,
  "choice": 1,
  "correct_choice": 1,
  "data": {"kind": "diagnosis", "rows": []}
}
```

Powyżej `rows` są pominięte dla skrótu; rzeczywisty schemat przewiduje 3 elementy o jawnych polach. Dyskryminator `data.kind` rozpoznaje `diagnosis`, `precision`, `planning`, `systems`. Python oblicza omówienie z istniejącego opublikowanego arkusza i porównuje jego klucz z dotychczasowym wynikiem. Nie oblicza powtórnie oceny użytkownika. JS niezależnie sprawdza poprawność powiązania wersji, wariantu, wyboru i rozwiązania ze źródłem; błędna ilustracja nie jest wyświetlana.

- Ominięcie `review` lub `review=0` zachowuje dotychczasowy kontrakt bajtowo, w obu edycjach; stary interfejs nie wymaga zmian.
- `review=1` obsługuje obie edycje archiwalne, ale nowy interfejs domyślnie optuje tylko dla czterech liczbowych rodzin v2. `?practice-review=0` w adresie aplikacji testowo wymusza stary, tekstowy przebieg.
- Nieobsługiwane źródło lub jakościowa rodzina zwraca `review:null` i zachowuje kanoniczne wyjaśnienie. Stary serwer również może zwrócić sam tekst. Błąd całego żądania umożliwia dobrowolne „Sprawdź tekstowo” z tym samym wariantem, wersją i wyborem; bez automatycznego ponowienia.
- Nieprawidłowa wartość `review`, wielokrotne `review`, lub powtórzona `edition` przy jednoznacznym opt-in dają stałe, niesensytywne 422. Rozbieżność poprawnych, pojedynczych wersji ciała/edycji nadal daje istniejące 409 (bez wyniku). Nieznane ID pozostaje 404.
- Brak nowych transferów zewnętrznych, zapisu, śledzenia, modyfikacji banku, oceny lub historii. W ćwiczeniach nie ma rzeczywistych danych osobowych ani operacyjnych porad. API jest funkcją wyjaśniającą, nie mechanizmem zabezpieczenia egzaminu: dotychczasowy endpoint po wysłaniu dowolnej odpowiedzi zwracał klucz, i ta semantyka nie została zmieniona.

## Weryfikacja

```bash
python -B -m unittest discover -s tests -q
python -B tests/practice_visual_compat.py --baseline ../wave6-frozen
python -B tests/practice_visual_browser.py --chromium /tmp/chromium --shots proof --baseline ../wave6-frozen
python -B tests/practice_edition2_browser.py --chromium /tmp/chromium --baseline ../wave5-frozen
python -B tests/practice_browser.py --chromium /tmp/chromium
```

Przegląd techniczny na lokalnym Chromium, nie empiryczne badanie nauki z uczestnikami ani audyt pełnej WCAG. Kontrast tytułu sprawdza rzeczywisty CSS; SVG są dekoracją dostępnościową tylko w tym sensie, że obliczenia są równocześnie przekazywane w tekstowych etykietach. Nie sprawdzono fizycznego telefonu, Safari ani czytnika ekranu. Nie wdrażano na serwer publiczny.
