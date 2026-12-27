"""Katalog ćwiczeń. Skale stylu 0..4, poziomy umiejętności 0..3."""
from dataclasses import dataclass

SKILLS = dict(analysis="Analiza danych", tech="Technika", detail="Dokładność",
              planning="Planowanie", communication="Komunikacja", writing="Dokumentowanie")
TOPICS = dict(robots="Automatyka", energy="Energia", quality="Jakość",
              supply="Logistyka", teaching="Szkolenia", data="Dane")
GOALS = dict(explore="Poznać różne zadania", practice="Rozwinąć warsztat techniczny",
             organize="Lepiej organizować pracę", teach="Uczyć innych", solve="Rozwiązywać problemy")
SECTORS = dict(all="Wszystkie obszary", industry="Przemysł", energy="Energetyka",
               support="Logistyka i wsparcie")
STYLE = [
    ["Gdy zaczynam nowe zadanie, wolę…", "Jasną procedurę", "Swobodę działania"],
    ["Najłatwiej mi się skupić, gdy pracuję…", "Samodzielnie", "W grupie"],
    ["Bardziej wciąga mnie praca…", "Z danymi", "Z urządzeniami"],
]


@dataclass(frozen=True)
class Exercise:
    id: str
    title: str
    area: str
    brief: str
    minutes: int
    onsite: bool
    needs: dict[str, int]
    topics: tuple[str, ...]
    goals: tuple[str, ...]
    style: tuple[int, int, int]
    task: str
    rows: tuple[tuple[str, ...], ...]
    question: str
    choices: tuple[str, ...]
    answer: int
    why: str
    next_step: str
    success: str


EXERCISES = [
    Exercise("line", "Diagnostyka linii", "industry",
        "Prześledź cykl pracy robota i znajdź etap, który opóźnia produkcję.",
        30, False, {"analysis": 2, "tech": 2, "detail": 1}, ("robots", "data"), ("solve", "practice"), (3, 1, 3),
        "Linia pakująca zwolniła po zmianie serii. Porównaj czas trzech kolejnych etapów z wartościami odniesienia.",
        (("Etap", "Norma", "Teraz"), ("Pobranie", "4 s", "5 s"), ("Pozycjonowanie", "6 s", "11 s"), ("Odkładanie", "5 s", "5 s")),
        "Który etap odpowiada za największą część opóźnienia?",
        ("Pobranie", "Pozycjonowanie", "Odkładanie"), 1,
        "Pozycjonowanie trwa o 5 s dłużej. To 5 z 6 dodatkowych sekund cyklu. Znamy miejsce opóźnienia, a jego przyczyna wymaga dalszej obserwacji.",
        "Przygotuj tabelę dla 10 symulowanych cykli. Porównaj mediany czasów z normą i zaproponuj jedną hipotezę do sprawdzenia.",
        "Wskaż etap, policz różnicę w sekundach i oddziel obserwację od hipotezy."),
    Exercise("quality", "Kontrola wymiarów", "industry",
        "Porównaj partię tulei z rysunkiem i opisz odchylenia w karcie kontroli.",
        15, False, {"detail": 2, "analysis": 1}, ("quality", "data"), ("solve", "practice"), (0, 0, 1),
        "Średnica nominalna wynosi 20,00 mm. Dopuszczalna tolerancja to ±0,05 mm, włącznie z granicami.",
        (("Tuleja", "Średnica"), ("T-01", "19,95 mm"), ("T-02", "20,05 mm"), ("T-03", "20,06 mm")),
        "Która tuleja jest poza tolerancją?", ("T-01", "T-02", "T-03"), 2,
        "Dopuszczalny zakres to 19,95–20,05 mm. T-03 przekracza górną granicę o 0,01 mm.",
        "Zbuduj w arkuszu kartę dla 12 wymiarów, w tym dwóch dokładnie na granicy tolerancji.",
        "Obie wartości graniczne przechodzą kontrolę. Każde przekroczenie ma obliczoną odchyłkę."),
    Exercise("bench", "Kompletacja stanowiska", "industry",
        "Na stole szkoleniowym przygotuj zestaw części do montażu makiety robota.",
        45, True, {"tech": 1, "detail": 1, "planning": 1}, ("robots", "quality"), ("practice", "organize"), (1, 2, 4),
        "Przygotowujesz dwa identyczne zestawy. Porównaj listę części dla jednej makiety z zawartością pojemników.",
        (("Część", "Na zestaw", "Dostępne"), ("Oś", "2", "4"), ("Podkładka", "6", "10"), ("Tuleja", "3", "7")),
        "Czego brakuje do drugiego zestawu?", ("Dwóch podkładek", "Jednej tulei", "Dwóch osi"), 0,
        "Na dwie makiety potrzeba 12 podkładek. Masz 10, więc brakuje dwóch.",
        "Z opiekunem rozłóż elementy makiety na podpisanej macie i porównaj zawartość z listą dla dwóch zestawów.",
        "Druga osoba potrafi znaleźć każdą część i potwierdzić liczbę braków."),
    Exercise("solar", "Analiza produkcji PV", "energy",
        "Porównaj uzysk dwóch sekcji fotowoltaiki i zaznacz nietypowy odczyt.",
        30, False, {"analysis": 2, "tech": 1}, ("energy", "data"), ("practice", "solve"), (3, 1, 1),
        "Dwie sekcje mają identyczną moc nominalną i orientację. Sprawdź równoczesne odczyty mocy.",
        (("Godzina", "Sekcja A", "Sekcja B"), ("10:00", "2,4 kW", "2,3 kW"), ("12:00", "4,1 kW", "1,2 kW"), ("14:00", "3,2 kW", "3,1 kW")),
        "Jaki wniosek uzasadniają te dane?", ("Sekcja B uległa trwałej awarii", "W południe różnica wyniosła 2,9 kW", "Cień na pewno zasłonił sekcję B"), 1,
        "Różnica wynosi 4,1 − 1,2 = 2,9 kW. Sam odczyt nie rozstrzyga, czy przyczyną był cień, błąd pomiaru czy usterka.",
        "Narysuj dwa wykresy na jednej osi czasu. Zapisz hipotezy i określ, jakich dodatkowych danych potrzebujesz.",
        "Wykres ma jednostki, godzinę największej różnicy i dwie osobne hipotezy."),
    Exercise("ev", "Plan ładowania EV", "energy",
        "Wybierz porę ładowania samochodu, w której wykorzystasz najwięcej energii z paneli.",
        15, False, {"planning": 1, "analysis": 1}, ("energy", "supply"), ("organize", "solve"), (2, 1, 0),
        "Auto pobiera 7 kW przez godzinę. W każdym przedziale najpierw pokrywamy zużycie budynku, a nadwyżkę PV kierujemy do auta.",
        (("Start", "Moc PV", "Budynek"), ("09:00", "5 kW", "1 kW"), ("12:00", "8 kW", "5 kW"), ("14:00", "7 kW", "1 kW")),
        "Która godzina pozwoli pobrać najmniej energii z sieci?", ("09:00", "12:00", "14:00"), 2,
        "O 14:00 dla auta pozostaje 6 kW z PV. W ciągu godziny z sieci pobierzesz tylko 1 kWh.",
        "Ułóż plan ładowania dla trzech innych godzin, zmieniając pobór budynku.",
        "Dla każdej godziny podaj energię z sieci i z PV. Suma powinna wynosić 7 kWh."),
    Exercise("stock", "Bilans zapasów", "support",
        "Porównaj stan ewidencji z rzeczywistą liczbą części w magazynie szkoleniowym.",
        15, False, {"detail": 1, "planning": 1}, ("supply", "data"), ("organize", "solve"), (0, 1, 1),
        "Na początku tygodnia było 40 filtrów. Jedna dostawa i jedno wydanie powinny wyjaśnić stan końcowy.",
        (("Zdarzenie", "Liczba filtrów"), ("Przyjęcie", "12"), ("Wydanie", "18"), ("Spis końcowy", "31")),
        "Jaką rozbieżność należy odnotować?", ("Brakuje 3 sztuk", "Jest o 3 za dużo", "Nie ma rozbieżności"), 0,
        "Stan oczekiwany wynosi 40 + 12 − 18 = 34. Spis wykazał 31 sztuk. Przed korektą warto powtórzyć liczenie.",
        "Przygotuj arkusz ruchów dla pięciu rodzajów materiałów i oznacz pozycje do ponownego przeliczenia.",
        "Każda pozycja ma stan oczekiwany, rzeczywisty i różnicę ze znakiem."),
    Exercise("brief", "Przekazanie zmiany", "support",
        "Przygotuj krótką odprawę dla kolejnej zmiany przy stanowisku szkoleniowym.",
        30, True, {"communication": 2, "writing": 1, "planning": 1}, ("teaching", "supply"), ("teach", "organize"), (2, 4, 2),
        "Kolejny zespół przejmuje zadania o 14:00. W odprawie musi pojawić się otwarta sprawa z osobą odpowiedzialną i terminem.",
        (("Sprawa", "Stan"), ("Liczenie", "Zakończone"), ("Sprawdzenie etykiet", "Ola, do 14:30"), ("Raport", "Wysłany")),
        "Który komunikat przekazuje pełną informację?", ("Sprawdźcie etykiety później", "Ola ma sprawdzić etykiety do 14:30", "Raport wysłany, wszystko gotowe"), 1,
        "Druga odpowiedź zawiera czynność, osobę i termin. Zespół może potwierdzić zrozumienie.",
        "Przeprowadź z drugą osobą dwuminutową odprawę na podstawie fikcyjnego dziennika. Poproś o odtworzenie ustaleń.",
        "Odbiorca poprawnie powtarza zadanie, termin i odpowiedzialność."),
    Exercise("guide", "Instrukcja dla zespołu", "support",
        "Zamień notatki techniczne w krótką instrukcję dla nowej osoby.",
        45, False, {"writing": 2, "communication": 2, "tech": 1}, ("teaching", "quality"), ("teach", "practice"), (4, 3, 1),
        "Tworzysz instrukcję obsługi symulatora. Ostatni krok ma wyjaśnić, jak potwierdzić zapis.",
        (("Krok", "Zachowanie interfejsu"), ("1", "Wypełnienie karty"), ("2", "Kliknięcie „Zapisz”"), ("3", "Numer wpisu widoczny na liście")),
        "Jak opisać kontrolę wyniku?", ("Zakończ poprawnie", "Poczekaj chwilę", "Znajdź numer nowego wpisu na liście"), 2,
        "Widoczny numer wpisu jest obserwowalnym kryterium wykonania kroku.",
        "Przygotuj instrukcję z trzema ilustracjami. Poproś nową osobę o przejście jej bez pomocy.",
        "Czytelnik samodzielnie odnajduje wynik i wskazuje, po czym poznaje sukces."),
]
BY_ID = {e.id: e for e in EXERCISES}
