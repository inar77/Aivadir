# Własny projekt w Pythonie · `experiments.v1`

Starter pokazuje jawne, fikcyjne dane z Twojego projektu i tworzy pusty plik rozwiązania. Nie rozwiązuje ćwiczenia, nie punktuje Cię i niczego nie wysyła. To zwykły plik `.py`, którego możesz użyć i który możesz przeczytać lub zmienić w swoim edytorze. Nie wymaga FastAPI, bibliotek dodatkowych, klucza API ani uruchomienia Aivadir przy pracy lokalnej. Python 3.10+ wystarczy.

## Trzy kroki

**1. Pobierz dane i starter.** W Aivadir przejdź do **Laboratorium → Projekty**, wybierz projekt, np. `clean-table`, otwórz **Dane do Pythona / JSON**, kliknij **Pobierz dane JSON** i **Pobierz starter Python (.py)**. Otwórz PowerShell w folderze zawierającym oba pliki. Na Windows (z zainstalowanym Pythonem 3.10 i launcherem `py`):

```powershell
py -3.10 .\project_starter.py inspect .\aivadir-projekt-clean-table.json
```

Jeśli polecenie `py` nie jest dostępne, użyj `python` z zainstalowanym Pythonem 3.10+; na Linux/macOS `python3`, bez prefiksu `.\` przy nazwach plików. Starter wyświetli rzeczywiste wiersze z pobranego projektu, np.:

```text
"Wiersz" | "ID rekordu" | "Wartość" | "Jednostka"
str | str | int/null | str
"r01" | "A" | 12 | "g"
"r04" | "C" | null | "g"
```

To dwa oryginalne odczyty źródłowe, nie rozwiązanie. `0` jest liczbą, `false` jest wartością logiczną, `null` jest brakiem wartości, `""` jest pustym tekstem, `"0"` jest tekstem. `\n` oznacza znak nowego wiersza w rzeczywistym łańcuchu, nie dwa dodatkowe znaki.

**2. Stwórz pusty plik i rozwiąż zadanie po swojemu.**

```powershell
py -3.10 .\project_starter.py new-solution .\aivadir-projekt-clean-table.json .\rozwiazanie.json
```

Powstanie nowy plik, bez nadpisywania wcześniej zapisanej pracy:

```json
{
  "version": "experiments.v1",
  "project_id": "clean-table",
  "values": {}
}
```

Opcjonalnie w osobnym własnym skrypcie `moja_praca.py` możesz wykorzystać dwie proste funkcje startera (oba pliki `.py` w jednym folderze):

```python
from project_starter import load_sources, empty_solution

projekt = load_sources("aivadir-projekt-clean-table.json")
for tabela in projekt["sources"]:
    print(tabela["title"], tabela["columns"])
    for wiersz in tabela["rows"]:
        print(wiersz)

wynik = empty_solution(projekt)
# Tutaj napisz własny algorytm i wyznacz wartości pól.
# ID wymaganych pól oraz ich typy odczytaj z formularza projektu.
# Uzupełnij wynik["values"] własnymi rezultatami albo edytuj plik JSON.
```

To nie jest solver; w pustym `values` nie ma nawet proponowanych odpowiedzi. `load_sources()` zachowuje typy oraz tekst dokładnie (`None` w Pythonie odpowiada `null` w JSON). Po wykonaniu swojego algorytmu możesz ręcznie uzupełnić `rozwiazanie.json` albo zapisać osobny nowy JSON funkcją `json.dump`. Nie zmieniaj `version`/`project_id` i pamiętaj, że brak klucza nie znaczy `0` lub `null`.

**3. Wczytaj własne wartości i świadomie sprawdź.** Wróć do tego samego projektu i otwórz **Wpisz wyniki do weryfikacji → Wklej / wczytaj wynik JSON** (moduł lokalnego importu). Wklej plik do pola **Treść wyniku JSON** albo użyj **Wczytaj plik JSON**, wybierz **Sprawdź format JSON**, a następnie zaakceptuj **Zastąp pola w formularzu**. Dopiero osobny przycisk **Sprawdź wpisane wyniki** wysyła wpisane wartości do sprawdzenia. Wczytanie pustego pliku wyczyści formularz dopiero po Twoim potwierdzeniu. Nie wczytuj kodu programu do aplikacji.

Wersja obecnego importu to `experiments.v1` i dokładna struktura `version/project_id/values`. Import pozostaje lokalny aż do świadomego sprawdzenia. Nie zastępuje walidacji formularza: znane ID pól, typy, ewentualne dozwolone `null`, ograniczenia i lista tokenów pochodzą z danego projektu; limit importu 16 KiB UTF-8 i 32 pola.

## Co robi starter technicznie

- `load_sources(path)` czyta tylko jeden jawnie wybrany zwykły plik UTF-8, bez modyfikacji danych, do 1 MiB. Sprawdza dokładny publiczny wrapper wersji `experiments.v1`, typy i wymiary tabel; odrzuca m.in. duplikaty kluczy, błędne wartości i inne wersje. Nie sprawdza autentyczności pliku przez serwer ani nie zna klucza odpowiedzi.
- `inspect` wypisuje tylko jawne źródła oraz typy kolumn, z zachowaniem rozróżnienia `0/false/null/""/\n` i bez interpretacji. `new-solution` tworzy wyłącznie pusty wrapper `values:{}`, w trybie tworzenia nowego pliku (`x`); nigdy nie nadpisuje istniejącego.
- Skrypt działa bez zależności i komunikacji z aplikacją. Kod źródłowy jest dostępny publicznie jako `static/project_starter.py`. Na lokalnym systemie Python 3.12 wykonano wszystkie testy; składnię zweryfikowano również dla 3.10 i uruchomiono skrypt na 3.13. Nie zakładamy przetestowanego środowiska Windows/Python 3.10, choć używane API standardowej biblioteki jest zgodne z 3.10.
