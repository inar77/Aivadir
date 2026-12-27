"""Sytuacje zawodowe, próbki pracy i odpowiadające im obowiązki."""
from dataclasses import dataclass


# Change on edits to scored content or answer keys; v1 predates this constant.
BANK_VERSION = "work-samples.v2"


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
    "reject_rate": Sample("diagnosis", "Sprawdzono każdą etykietę z trzech partii. Partie różnią się wielkością.",
        ("Partia", "Sprawdzone etykiety", "Odrzucone etykiety"),
        (("A", "600", "12"), ("B", "150", "9"), ("C", "100", "2")),
        "Którą partię sprawdzisz najpierw, jeśli priorytet ma największy odsetek odrzuconych etykiet?",
        ("Partia A", "Partia B", "Partia C"), 1,
        "W B odrzucono 9 ze 150 etykiet, czyli 6%. W A i C odsetek wyniósł po 2%. To wskazówka, gdzie zacząć, a nie dowód przyczyny."),
    "missing_readings": Sample("diagnosis", "Wykres pokazuje średnią z odczytów, a gdy nie ma żadnego odczytu, wyświetla zero.",
        ("Przedział od", "Liczba odczytów", "Wskazanie wykresu"),
        (("09:50", "6", "12 szt./min"), ("10:00", "0", "0 szt./min"), ("10:10", "6", "12 szt./min")),
        "Co możesz rzetelnie powiedzieć o pracy linii w środkowym przedziale?",
        ("Linia stała przez cały przedział.", "Linia pracowała jak w sąsiednich przedziałach.", "Nie wiadomo, czy linia pracowała."), 2,
        "W środkowym przedziale nie wykonano pomiaru. Zero na wykresie oznacza tu brak danych, a nie potwierdzony postój."),
    "receipt_ledger": Sample("precision", "Na początku w magazynie było 50 sztuk. Ten sam numer ruchu oznacza to samo zdarzenie, także gdy widać je w dwóch wierszach.",
        ("Numer ruchu", "Zmiana stanu"), (("P-14", "+12"), ("P-14", "+12"), ("W-8", "−7")),
        "Jaki stan podasz po uzgodnieniu zapisów?",
        ("55 sztuk", "67 sztuk", "62 sztuki"), 0,
        "Przyjęcie P-14 liczysz raz, a wydanie W-8 odejmujesz: 50 + 12 − 7 = 55 sztuk."),
    "revision_window": Sample("precision", "Próbkę zmierzono o 11:58, a wynik 10,08 mm wpisano o 12:04. Obowiązuje instrukcja z chwili pomiaru; granice są dopuszczalne.",
        ("Wersja", "Kiedy obowiązuje", "Minimum [mm]", "Maksimum [mm]"),
        (("A", "Przed 12:00", "9,90", "10,10"), ("B", "Od 12:00", "9,95", "10,05")),
        "Którą wersję i ocenę wpiszesz przy tym wyniku?",
        ("B: wynik poza zakresem", "A: wynik poza zakresem", "A: wynik w zakresie"), 2,
        "O 11:58 obowiązywała wersja A, a 10,08 leży między 9,90 i 10,10 mm. Późniejsze wpisanie wyniku nie zmienia jego oceny."),
    "parallel_path": Sample("planning", "Każdy etap ma własny zespół. Po przygotowaniu dwa zespoły pracują równocześnie, a wspólne podsumowanie czeka na oba wyniki.",
        ("Etap", "Czas", "Po czym zaczyna"),
        (("Przygotowanie", "5 min", "Od razu"), ("Kontrola partii", "14 min", "Po przygotowaniu"),
         ("Sprawdzenie etykiet", "9 min", "Po przygotowaniu"), ("Podsumowanie", "4 min", "Po obu kontrolach")),
        "Po ilu minutach najwcześniej skończy się podsumowanie?",
        ("32 min", "23 min", "18 min"), 1,
        "Dwie kontrole kończą się najpóźniej po 14 minutach od wspólnego startu. Łącznie: 5 + 14 + 4 = 23 minuty."),
    "one_station": Sample("planning", "Od 09:00 jedno stanowisko jest wolne dla trzech gotowych zleceń. Wykonuje po jednym, bez przerw. Termin oznacza najpóźniejszą chwilę zakończenia.",
        ("Zlecenie", "Czas", "Termin"), (("A", "15 min", "09:35"), ("B", "20 min", "09:25"), ("C", "10 min", "09:45")),
        "W jakiej kolejności wszystkie zlecenia skończą się na czas?",
        ("B → A → C", "B → C → A", "A → B → C"), 0,
        "B kończy się o 09:20, A o 09:35, a C o 09:45. W kolejności B–C–A spóźnia się A; w A–B–C spóźnia się B."),
    "cause_or_note": Sample("handover", "Pod koniec zmiany w eksporcie dostaw pojawia się dwukrotnie ta sama pozycja.",
        ("Co sprawdzono", "Ustalenie"), (("Eksport", "Dwa wiersze z tym samym numerem dostawy"),
         ("Rejestr przyjęć", "Jeszcze niesprawdzony"), ("Uzgodnienie", "Następna zmiana porówna dane do 14:30")),
        "Która notatka pozwala kontynuować sprawę bez przedstawiania przypuszczenia jako faktu?",
        ("Dostawa dotarła dwa razy. Do 14:30 porównać wpisy z rejestrem przyjęć.",
         "Numer powtarza się w eksporcie. Do 14:30 porównać wpisy z rejestrem przyjęć.",
         "Eksport błędnie powielił dostawę. Do 14:30 porównać wpisy z rejestrem przyjęć."), 1,
        "Wiadomo tylko, że numer widnieje w dwóch wierszach. Nie sprawdzono jeszcze, czy były dwa przyjęcia, czy powtórzył się sam wpis."),
    "handover_branch": Sample("handover", "Przekazujesz kartę partii następnej zmianie. O 14:30 zapada decyzja na podstawie tego, czy dotarło potwierdzenie ilości.",
        ("Stan o 14:30", "Uzgodniony krok"),
        (("Potwierdzenie dotarło", "Oznaczyć kartę jako gotową"), ("Brak potwierdzenia", "Zostawić wstrzymaną i powiadomić planistę")),
        "Którą wiadomość zostawisz osobie przejmującej kartę?",
        ("O 14:30 oznacz kartę jako gotową. Jeśli nadal brak potwierdzenia, powiadom też planistę.",
         "O 14:30 brak potwierdzenia oznacza wstrzymanie. Planistę powiadom dopiero po potwierdzeniu.",
         "O 14:30 przy potwierdzeniu oznacz gotową; przy jego braku wstrzymaj i powiadom planistę."), 2,
        "Potwierdzenie zwalnia kartę. Bez niego karta nadal czeka, a planista dostaje wiadomość; nie trzeba zgadywać, który krok wykonać."),
    "buffer_backlog": Sample("systems", "Na początku w kolejce czeka 6 paczek. Przez dwa kolejne okresy paczki napływają i są odbierane w stałym tempie. Kolejka nie ma limitu.",
        ("Okres", "Czas", "Napływ [szt./min]", "Odbiór [szt./min]"),
        (("I", "4 min", "8", "5"), ("II", "2 min", "8", "11")),
        "Ile paczek czeka na końcu drugiego okresu?",
        ("18 sztuk", "6 sztuk", "12 sztuk"), 2,
        "Przez pierwsze 4 minuty dochodzi po 3 paczki netto: z 6 robi się 18. Przez następne 2 minuty ubywa po 3, więc pozostaje 12."),
    "grid_intervals": Sample("systems", "Budynek korzysta z fotowoltaiki bez magazynu energii. W każdym przedziale moc jest stała. Nadwyżka od razu trafia do sieci; niedobór pokrywa sieć.",
        ("Przedział", "Czas", "Produkcja PV [kW]", "Pobór budynku [kW]"),
        (("I", "15 min", "8", "4"), ("II", "15 min", "4", "6")),
        "Ile energii faktycznie pobrano z sieci w tych dwóch przedziałach, bez odejmowania wcześniejszego eksportu?",
        ("0,5 kWh", "0 kWh", "2 kWh"), 0,
        "W I budynek nic nie pobiera z sieci. W II brakuje 2 kW przez kwadrans: 2 × 0,25 h = 0,5 kWh. Wcześniejsza nadwyżka nie została zmagazynowana."),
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
