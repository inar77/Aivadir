"""Sytuacje zawodowe, próbki pracy i odpowiadające im obowiązki."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    label: str
    question: str
    behavior: str


CAPABILITIES = {
    "diagnosis": Capability(
        "Rozpoznawanie przyczyn",
        "Pojawia się problem, którego nikt jeszcze dobrze nie opisał. Jak zwykle zabierasz się do ustalenia przyczyny?",
        "Oddzielam objaw od przyczyny i wybieram obserwację, która pomoże sprawdzić hipotezę.",
    ),
    "precision": Capability(
        "Dokładność i kontrola",
        "Masz sprawdzić serię podobnych wyników. Jak radzisz sobie z wychwyceniem drobnego odchylenia?",
        "Sprawdzam wymaganie, porównuję wartości i zapisuję miejsca do ponownej kontroli.",
    ),
    "planning": Capability(
        "Planowanie i priorytety",
        "Kilka zadań konkuruje o te same części lub ten sam czas. Jak układasz kolejność?",
        "Ustalam zależności, liczę dostępne zasoby i wskazuję blokadę przed rozpoczęciem.",
    ),
    "handover": Capability(
        "Przekazywanie informacji",
        "Ktoś ma przejąć niedokończoną sprawę. Jak przygotowujesz przekazanie pracy?",
        "Podaję stan, kolejny krok, odpowiedzialność i sposób sprawdzenia wyniku.",
    ),
    "systems": Capability(
        "Myślenie techniczne",
        "Zmienia się jeden parametr urządzenia. Jak dochodzisz do tego, co zmieni się dalej?",
        "Śledzę przepływ energii, sygnału lub materiału i przewiduję reakcję pozostałych elementów.",
    ),
}

BEHAVIOR_OPTIONS = [
    "Potrzebuję, żeby ktoś pokazał mi pierwszy krok",
    "Korzystam z przykładu lub listy kontrolnej",
    "Zwykle wykonuję to samodzielnie",
    "Potrafię to wykonać i wyjaśnić drugiej osobie",
]


@dataclass(frozen=True)
class Sample:
    skill: str
    prompt: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    question: str
    choices: tuple[str, str, str]
    answer: int
    explanation: str

    def public(self) -> dict:
        return {
            "skill": self.skill,
            "prompt": self.prompt,
            "columns": self.columns,
            "rows": self.rows,
            "question": self.question,
            "choices": self.choices,
        }


SAMPLES = {
    "cycle": Sample("diagnosis", "Zmiana zgłasza spadek wydajności linii. Masz zapis czasów cyklu.",
        ("Etap", "Wzorzec", "Teraz"),
        (("Pobranie", "5 s", "5 s"), ("Ułożenie", "4 s", "9 s"), ("Odkładanie", "3 s", "4 s")),
        "Od którego etapu zaczniesz obserwację?",
        ("Ułożenie", "Odkładanie", "Pobranie"), 0,
        "Ułożenie odpowiada za 5 z 6 dodatkowych sekund cyklu."),
    "batch": Sample("diagnosis", "Liczba odrzuconych etykiet wzrosła po podmianie rolki.",
        ("Test", "Stara rolka", "Nowa rolka"), (("Drukarka A", "0 błędów", "6 błędów"),),
        "Który następny krok najlepiej sprawdzi, czy problem podąża za rolką?",
        ("Podmień też zasilacz", "Sprawdź obie rolki na drugiej sprawnej drukarce", "Zmień trzy ustawienia jednocześnie"), 1,
        "Porównanie rolek na drugiej drukarce pomaga oddzielić wpływ rolki od wpływu pierwszego urządzenia."),
    "limits": Sample("precision", "Wymiar ma wynosić 12,00 ± 0,03 mm. Obie granice są dopuszczalne.",
        ("Część", "Pomiar"), (("A", "11,97 mm"), ("B", "12,03 mm"), ("C", "12,04 mm")),
        "Która część wymaga wyjaśnienia?",
        ("A", "B", "C"), 2, "Górna granica to 12,03 mm. C przekracza ją o 0,01 mm."),
    "units": Sample("precision", "Porównujesz wpis z przyjęcia materiału z odczytem wagi.",
        ("Źródło", "Wartość"), (("Waga", "1,25 kg"), ("Karta", "1 205 g")),
        "Ile gramów wynosi różnica?",
        ("45 g", "5 g", "450 g"), 0, "1,25 kg to 1 250 g, więc różnica wynosi 45 g."),
    "order": Sample("planning", "Trzeba ukończyć partie A i B. Obie zaczynają się bez przygotowanych części.",
        ("Czynność", "Zależność"), (("X · sprawdź dostawę", "Brak"), ("Y · spakuj partię A", "Po X"), ("Z · spakuj partię B", "Po X")),
        "Który krok udostępni pracę obu osobom pakującym?",
        ("Y", "X", "Z"), 1, "X odblokowuje obie partie."),
    "stock": Sample("planning", "Dwie partie wymagają tego samego zestawu złącz.",
        ("Pozycja", "Złącza"), (("Stan", "20"), ("Partia nagła", "12"), ("Partia standardowa", "11")),
        "Po wydaniu złączy dla partii nagłej czego brakuje do drugiej partii?",
        ("0 sztuk", "8 sztuk", "3 sztuk"), 2, "Pozostaje 20 − 12 = 8 złączy, a druga partia potrzebuje 11."),
    "owner": Sample("handover", "Na następnej zmianie trzeba potwierdzić liczbę części z dostawy.",
        ("Sprawa", "Ustalenie"), (("Weryfikacja dostawy", "Jola, 14:30, zapis do karty"),),
        "Który komunikat pozwala przejąć obowiązek?",
        ("Sprawdzamy dostawy później", "Jola przeliczy dostawę do 14:30 i zapisze liczbę w karcie", "Jola zajmuje się dostawą"), 1,
        "Komunikat zawiera czynność, osobę, termin i miejsce zapisu."),
    "instruction": Sample("handover", "Uczysz nową osobę zamykania karty przeglądu w symulatorze.",
        ("Stan", "Sygnał w aplikacji"), (("Przed zapisem", "Puste pole numeru"), ("Po zapisie", "Numer wpisu widoczny na liście")),
        "Jak sformułujesz sprawdzenie ostatniego kroku?",
        ("Sprawdź, czy numer wpisu pojawił się na liście", "Zakończ poprawnie zapis", "Kliknij czym prędzej w Zapisz"), 0,
        "Numer wpisu daje drugiej osobie obserwowalne potwierdzenie."),
    "flow": Sample("systems", "W symulacji chłodnicę zasilają dwie równoległe gałęzie; ich przepływy się sumują.",
        ("Gałąź", "Przepływ"), (("A", "3 l/min"), ("B", "2 l/min")),
        "Jaki będzie przepływ łączny po zatrzymaniu gałęzi B, jeśli A pracuje bez zmian?",
        ("2 l/min", "5 l/min", "3 l/min"), 2, "Po zatrzymaniu B przepływ wynosi 3 + 0 = 3 l/min."),
    "power": Sample("systems", "Panele najpierw pokrywają pobór budynku, reszta jest dostępna do ładowania samochodu.",
        ("Pozycja", "Moc"), (("Produkcja", "7 kW"), ("Budynek", "2 kW"), ("Auto", "6 kW")),
        "Ile mocy trzeba pobrać z sieci?",
        ("1 kW", "5 kW", "6 kW"), 0, "Po zasileniu budynku z PV pozostaje 5 kW. Samochód potrzebuje jeszcze 1 kW."),
}

# Kolejność kompetencji odpowiada głównemu wymaganiu danego zakresu pracy.
DUTIES = {
    "line": ("Analiza przestojów linii", "Porównuj zapis cyklu z normą i przekazuj hipotezy do weryfikacji.", ("diagnosis", "systems")),
    "quality": ("Kontrola jakości partii", "Sprawdzaj wymiary, wyodrębniaj odchylenia i prowadź kartę kontroli.", ("precision",)),
    "bench": ("Przygotowanie montażu", "Kompletuj części zgodnie z listą i prowadź kontrolę zestawu przed przekazaniem.", ("planning", "precision")),
    "solar": ("Monitorowanie uzysku PV", "Porównuj odczyty sekcji i dokumentuj zdarzenia do dalszej diagnostyki.", ("systems", "diagnosis")),
    "ev": ("Planowanie wykorzystania energii", "Dobieraj pory ładowania do zapotrzebowania budynku i uzysku paneli.", ("systems", "planning")),
    "stock": ("Kontrola stanów magazynowych", "Uzgadniaj stany, lokalizuj rozbieżności i planuj ponowne liczenie.", ("planning", "precision")),
    "brief": ("Przekazanie zadań następnej zmianie", "Zbieraj sprawy otwarte i ustal, kto potwierdzi ich wykonanie.", ("handover", "planning")),
    "guide": ("Tworzenie instrukcji stanowiskowych", "Opisuj kroki i sprawdzaj instrukcje na osobach, które przejmą zadanie.", ("handover", "precision")),
}
