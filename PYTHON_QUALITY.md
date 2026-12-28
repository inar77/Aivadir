# Audyt Python — Aivadir, osobna kopia kontrolna

**Decyzja:** trzy małe poprawki jakościowe, bez zmiany scoringu i bez przebudowy poprawnie działającego planera. Nie jest to dowód gotowości produkcyjnej. Baza: lokalna `integration` z działającymi modułami `study_week`, `learning_progress`, `journal_v3`, `journal_seal`, `revision_pin` i 15 wariantami teczek. Baza 190/190 testów, po zmianach **200/200**. Nie modyfikowano `master`, wspólnej kopii ani środowiska produkcyjnego.

## Ustalenia i ich dowody

| Priorytet | Ustalenie | Przed | Po |
| --- | --- | --- | --- |
| Wysoki dla spójności | Nieprawidłowa pieczęć kodu banku, ten sam numer rewizji, zliczone historyczne próby: progress nadal twierdził, że wolno porównywać. | `comparable`, liczba różnicy; możliwość podpowiedzi opartej na tej rewizji mimo blokady restore/pin | `unsupported_version` i brak liczbowej różnicy; ogólny następny krok `sample`. Surowe liczniki nadal widoczne. |
| Średni dla odporności | 413 922 B JSON z 25 tysiącami obcych pól generował tysiące osobnych błędów Pydantic mimo limitu 512 KiB. Podobnie w mapie starego szkicu i polach profilu przesłanych do v3. | 422, lecz wyraźna amplifikacja alokacji/wysiłku walidacji | 422 z tym samym publicznym komunikatem. Wczesne odrzucenie kształtu już niedozwolonego przez istniejący schemat. Jeden błąd Pydantic w testowanych sześciu kształtach. |
| Niski, dydaktyka | Teczka `documents`: przykład zapisu „w3” nie odpowiadał `O:3` w tabeli. | Niejednoznaczna wskazówka do czytania źródła | „O:3 = opis, wydanie 3”; trzy warianty, ten sam klucz, wynik, wartości źródłowe i wersja teczki. |

Pierwsza poprawka nie przelicza historycznych prób. Druga nie rozszerza ani nie zawęża wcześniej poprawnego kontraktu: sprawdza jedynie liczbę pól zamkniętego rekordu i zadeklarowane maksima list/map przed pełną walidacją typu i znanych ID. W lokanych schematach v3 używa również dotychczasowych limitów profilu, pozycji planu i historii. Nie zmieniano starych tras ani wspólnego `Profile`, `Journal` czy CLI. Trzecia poprawka dotyczy tylko notacji prezentowanej na publicznej teczce; żadna z 15 odpowiedzi nie uległa zmianie.

## Testy dodatkowe

- **96** planów z wszystkimi 8 pozycjami i 7 datami, deterministyczny seed 941071. Niezależny orakl enumeruje podzbiory według liczności/priorytetu i szuka dat przez DFS. Porównano dokładne daty, wszystkie pozycje występują raz, zgodność minut, wyjaśnienia konfliktów i niezależność od kolejności przekazanej listy. Przypadki obejmują cały tydzień z 480 min każdego dnia, daty przed oknem, zerowy czas, zajęcia stacjonarne oraz ukończone. Sprawdzono rok 0001, przestępny 2000 i koniec 9999.
- **500** syntetycznych par liczników progress: stary/obcy bank, niezgodna metoda, brak wpisu lub poszczególnego obszaru, zero, 1000 i pełne/niepełne zakresy. Różnica trafności tylko przy pełnym zgodnym zakresie czterech znanych prób. Oddzielny test wymusza niespójną pieczęć.
- **15** wariantów casebook, 180 dodatkowych wywołań sprawdzenia (po trzy wiersze z poprawną, skrajną -9999, +9999 i błędną o jeden wartością). Wynik rekordu, obliczenia oraz decyzji osobno. Po sprawdzeniach stabilna treść źródła. Poprzednie testy niezależnie weryfikujące wszystkie trzy decyzje pozostają w zestawie.
- **192** deterministycznie mutowane ciała HTTP (cztery trasy, 48 każde); status 200 dla wciąż poprawnego kształtu albo bezpieczna 422, bez 500, odsyłania syntetycznych markerów, cookies i cache. Dodatkowo 4 trasy po poprawnych 512 KiB, 512 KiB + 1 bajt, 512 KiB z obcym polem z Unicode oraz zagnieżdżenie 2000. Limit dotyczy bajtów, nie znaków.
- Maksymalny w granicach tych liczników lokalny plik v3: 40 podsumowań × 8 obszarów z 80 znakami Unicode i 4 odłączone szkice × 128 + 128 kluczy. Rozmiar escapowanego, formatowanego JSON **441 773 B**, bez utraty danych; minimalna projekcja HTTP <2000 B bez historii i archiwalnych indeksów.
- 6 niepoprawnych, dużych kształtów (25k obcych pól zgłaszane bezpośrednio, wewnątrz `profile` i mapy draftu, 20k wierszy listy oraz casebook): 1 błąd walidatora, publiczna 422 o stałej treści.
- Rzeczywisty lokalny Uvicorn/HTTP: aplikacja `/`, cztery trasy, 40 powtórzeń przy maks. czterech jednoczesnych klientach, identyczne odpowiedzi do niezależnego pomiaru sekwencyjnego, bez cookies/stanów, plus duży niepoprawny JSON → 422 bez echa. To mały test izolacji, nie próba obciążeniowa.

## Mikrobenchmark odtwarzalny

Uruchom `python scripts/bench_python_quality.py --quick` lub bez `--quick` dla większej liczby próbek. Skrypt nie potrzebuje sieci, danych osobowych ani baz. Python 3.12.16, Linux x86_64, lokalna maszyna testowa. Sekwencyjnie, po trzech wywołaniach rozgrzewających; osobny pomiar `tracemalloc` jednego dodatkowego wywołania po GC. Liczby zależą od obciążenia maszyny; nie są pomiarem pamięci RSS ani przepustowości produkcyjnej. Dane przed i po: `docs/python-quality/before.json`, `docs/python-quality/after.json`.

| Operacja | N przed/po | Mediana przed → po | Peak traced przed → po |
| --- | ---: | ---: | ---: |
| Planner 8×7, każdy dzień 480 min, dostępne wszystkie zadania | 30 | 22,361 → 24,219 ms | 260,1 → 260,2 KiB |
| Progress 5 obszarów + 8 zadań | 120 | 0,030 → 0,056 ms | 15,3 → 15,4 KiB |
| Casebook: wygenerowanie i sprawdzenie wszystkich 15 wariantów | 30 | 0,571 → 0,999 ms | 36,7 → 36,8 KiB |
| Lokalna migracja v3, plik 441 773 B | 10 | 5,705 → 7,357 ms | 966,7 → 966,8 KiB |
| Minimalny restore v3 | 120 | 0,010 → 0,019 ms | 12,1 → 12,3 KiB |
| Kontrola pieczęci (normalnie raz na start) | 10 | 4,197 → 5,957 ms | 810,0 → 810,5 KiB |
| HTTP progress, poprawny mały JSON | 30 | 1,372 → 0,658 ms | 47,4 → 49,7 KiB |
| HTTP progress, poprawne 512 KiB z dopisanymi spacjami | 10 | 3,566 → 1,614 ms | 1054,1 → 1056,1 KiB |
| HTTP progress, **25 tys. obcych pól, 413 922 B** | 3 | **84,863 → 4,042 ms** | **23 343,0 → 4239,5 KiB** |

Różnice zwykłych HTTP i narzutu mikrosekundowego są małe w porównaniu z wahaniami środowiska, więc nie przypisuję ich optymalizacji algorytmów. Dla ostatniego celowo patologicznego ciała obserwowany spadek to ok. 21× czasu i 82% szczytu śledzonych alokacji (nie SLA). Pozostałe duże kształty również potwierdziły mniej alokacji: przy 25 tys. polach profilu w nowym restore 23 568 → 4165 KiB, w wadliwej mapie draftu 24 276 → 4248 KiB, a w casebook 23 221 → 4145 KiB (pojedyncze śledzone pomiary, nie mediana). Każdy nadal status 422.

Planner 8×7 pozostaje dokładny i skończony. Jego wykładniczy charakter jest świadomie ograniczony do maksymalnie ośmiu zadań; przy większym katalogu nie należy bez analizy usuwać limitu. Brak wskazania rzeczywistego problemu z wydajnością zwykłego przypadku — nie upraszczamy go do zawodnego zachłannego przydziału.

## Co pozostaje nierozstrzygnięte / zalecenia

- To testy syntetyczne, bez produkcyjnego ruchu, konfiguracji reverse-proxy, CDN, obserwowalności, limitu równoczesnych połączeń i rate limitingu. 512 KiB wciąż może kosztować kilka MiB pamięci parsowania na jedno żądanie. Ocenę obciążenia należy wykonać dopiero ze znanym środowiskiem i realistycznym profilem ruchu.
- Guard celowo dotyczy nowych modeli, nie wszystkich historycznych tras `/api/assessment`, `/api/custom/match`, `/api/plan/restore`. Ich duże, niepoprawne obiekty mogą nadal generować wiele błędów mimo bajtowego capu. To osobne zadanie audytu odporności; bez danych produkcyjnych nie twierdzimy, że API jest odporne na DoS.
- Pieczęć wersji jest kontrolą spójności wdrożonego banku, nie podpisem pliku z historią. User-editowalne snapshoty nie stają się po tym certyfikowane. Dalsza ochrona zależy od prawidłowego użycia pinów przez JS; dawni klienci bez pinów pozostają kompatybilni. Zmiana sensu danych casebook wymaga świadomej decyzji o wersji; obecna korekta notacji nie zmienia sensu indeksu ani prawidłowych odpowiedzi.
- W przyszłości zmiana listy pięciu obszarów musi iść w parze z modyfikacją `SkillId`, liczności i warstwy renderowania progress. Nie należy ręcznie deklarować starej rewizji jako aktualnej. Nie weryfikowano Python 3.10/3.11, fizycznych urządzeń, utraty procesu/połączeń, wdrożenia ani ręcznego pełnego importu UI w tym etapie. Nie zmieniano zasad punktacji, profilu, planu, historii użytkownika ani danych aplikacji produkcyjnej.

## Integracja

Nowe `bounded_record.py`, `tests/test_python_quality.py`, `scripts/bench_python_quality.py`, raport i JSON-y pomiarów. Minimalny diff istniejących plików: `python-quality.patch` (learning_progress.py, study_week.py, journal_v3.py, casebook.py). Nie podmieniaj całej kopii aplikacji ani `main.py` — nie było w nim zmian. Sprawdź `python -m unittest discover -s tests -q` po integracji. Wynik w tej kopii: 200/200.
