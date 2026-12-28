"""Independent, stateless practice. The only data here are fictional examples."""
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel, Field
from bounded_record import BoundedRecord

# Increment for any change to a scenario, choice ordering, or correct answer.
PracticeVersion = Literal['practice-v1', 'practice-v2']
VERSION: PracticeVersion = 'practice-v1'
REVISION: PracticeVersion = 'practice-v2'
Skill = Literal['diagnosis', 'precision', 'planning', 'handover', 'systems']


class PracticeAnswer(BoundedRecord):
    variant: int = Field(ge=0, le=2)
    choice: int = Field(ge=0, le=2)
    version: PracticeVersion


class PracticeMetadata(BaseModel):
    id: str
    skill: Skill
    title: str
    summary: str
    variants: int


class PracticeCatalog(BaseModel):
    version: PracticeVersion
    exercises: list[PracticeMetadata]


class PracticePrompt(BaseModel):
    id: str
    skill: Skill
    title: str
    variant: int
    variants: int
    scenario: str
    columns: list[str]
    rows: list[list[str]]
    question: str
    choices: list[str]
    version: PracticeVersion


class PracticeFeedback(BaseModel):
    correct: bool
    explanation: str
    correct_choice: int
    version: PracticeVersion


@dataclass(frozen=True)
class Variant:
    scenario: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    question: str
    choices: tuple[str, str, str]
    correct: int
    explanation: str


@dataclass(frozen=True)
class Exercise:
    skill: Skill
    title: str
    summary: str
    variants: tuple[Variant, Variant, Variant]


def diagnosis(name: str, times: tuple[tuple[int, int, int], ...]) -> Variant:
    # All rows represent the same number of observations. Additional totals are
    # calculated per row, rather than treating a conspicuous reading as proof.
    sections = ('Kompletowanie', 'Sprawdzenie', 'Przekazanie')
    deltas = [a + b - 2 * baseline for baseline, a, b in times]
    best = deltas.index(max(deltas))
    details = '; '.join(f'{section}: {delta:+d} min' for section, delta in zip(sections, deltas))
    return Variant(
        f'W fikcyjnym procesie {name} porównujesz dwie kolejne partie z tym samym czasem odniesienia '
        'dla każdego etapu. Wszystkie partie zawierają tyle samo sztuk. Największy łączny wzrost czasu '
        'wskazuje, od którego etapu warto zacząć dalszą obserwację.',
        ('Etap', 'Czas odniesienia [min]', 'Partia 1 [min]', 'Partia 2 [min]'),
        tuple((section, *(str(value) for value in values)) for section, values in zip(sections, times)),
        'Który etap odnotował największy łączny wzrost czasu względem odniesienia?',
        sections, best,
        f'Od każdego z dwóch czasów odejmujesz czas odniesienia, potem sumujesz różnice. {details}. '
        f'Na etapie „{sections[best]}” wzrost jest największy. To punkt do dalszej obserwacji, '
        'nie dowód przyczyny opóźnienia.',
    )


def precision(unit_mass: int, tolerance: int, data: tuple[tuple[int, int, int], ...]) -> Variant:
    labels = ('Zestaw A', 'Zestaw B', 'Zestaw C')
    deviations = [gross - tare - count * unit_mass for count, gross, tare in data]
    outside = [i for i, delta in enumerate(deviations) if abs(delta) > tolerance]
    if len(outside) != 1:
        raise ValueError('Ćwiczenie wymaga dokładnie jednego odchylenia poza zakresem.')
    best = outside[0]
    details = '; '.join(f'{label}: {gross} − {tare} − {count * unit_mass} = {delta:+d} g'
                        for label, (count, gross, tare), delta in zip(labels, data, deviations))
    return Variant(
        f'W fikcyjnym magazynie jedna część ma wzorcową masę {unit_mass} g. Liczba części podana w tabeli '
        f'jest wielkością planowaną. Od masy brutto odejmij masę opakowania. Dopuszczalne odchylenie masy '
        f'netto całego zestawu wynosi ±{tolerance} g (granice włącznie).',
        ('Zestaw', 'Planowana liczba sztuk', 'Masa brutto [g]', 'Opakowanie [g]'),
        tuple((label, *(str(value) for value in values)) for label, values in zip(labels, data)),
        'Który zestaw trzeba odłożyć do ponownego sprawdzenia?',
        labels, best,
        f'Najpierw odejmij opakowanie, następnie zaplanowaną masę części (liczba × {unit_mass} g). '
        f'Różnice: {details}. Tylko {labels[best]} wykracza poza ±{tolerance} g. '
        'Sama masa nie potwierdza jeszcze liczby ani jakości części.',
    )


def clock(minute: int) -> str:
    return f'{minute // 60:02d}:{minute % 60:02d}'


def planning(arrival: int, duration: int, deadline: int,
             windows: tuple[tuple[int, int], ...]) -> Variant:
    labels = ('Okno A', 'Okno B', 'Okno C')
    starts = [max(start, arrival) for start, _ in windows]
    ends = [start + duration for start in starts]
    fits = [i for i, ((_, stop), end) in enumerate(zip(windows, ends)) if end <= min(stop, deadline)]
    if len(fits) != 1:
        raise ValueError('Ćwiczenie wymaga dokładnie jednej możliwej rezerwacji.')
    best = fits[0]
    details = '; '.join(f'{label}: wykonanie {clock(start)}–{clock(end)} '
                        f'({"mieści się" if i == best else "nie mieści się"})'
                        for i, (label, start, end) in enumerate(zip(labels, starts, ends)))
    return Variant(
        f'W symulacji trzeba zarezerwować stanowisko do sprawdzenia zestawu. Materiał będzie gotowy o '
        f'{clock(arrival)}, czynność trwa {duration} min bez przerwy, a ukończenie musi nastąpić najpóźniej '
        f'o {clock(deadline)}. Możesz rozpocząć po dostarczeniu materiału, w jednym z okien poniżej. '
        'Cała czynność musi zmieścić się w granicach tego okna.',
        ('Możliwe okno rezerwacji', 'Początek', 'Koniec'),
        tuple((label, clock(start), clock(end)) for label, (start, end) in zip(labels, windows)),
        'Które okno pozwala przeprowadzić całe sprawdzenie na czas?',
        labels, best,
        f'Liczymy od późniejszej z dwóch chwil: początku okna i dostępności materiału. '
        f'{details}. Tylko {labels[best]} spełnia zarówno ograniczenie rezerwacji, jak i termin {clock(deadline)}.',
    )


def handover() -> tuple[Variant, Variant, Variant]:
    return (
        Variant(
            'W fikcyjnej karcie dostawy jest różnica między dokumentem a pierwszym liczeniem. '
            'Przekazujesz otwartą sprawę następnej zmianie. Wiadomości w tabeli to cała dostępna wiedza.',
            ('Zapis', 'Informacja', 'Status'),
            (('Dokument dostawy', '40 szt.', 'Zapisane'), ('Pierwsze liczenie', '38 szt.', 'Zapisane'),
             ('Ponowne liczenie', 'Stanowisko przyjęć, do 14:30', 'Oczekuje')),
            'Która notatka precyzyjnie oddziela ustalone fakty od tego, co należy sprawdzić?',
            ('„Zaginęły 2 sztuki. Zgłaszam potwierdzony brak.”',
             '„Dokument: 40, pierwsze liczenie: 38. Stanowisko przyjęć: ponowne liczenie do 14:30, wynik do karty.”',
             '„Przyjęcie zakończone. Wpisz 40 sztuk zgodnie z dokumentem.”'), 1,
            'Dokument i pierwsze liczenie różnią się o 2 sztuki. Nie potwierdzono jeszcze przyczyny '
            'ani ostatecznej liczby. Dobra notatka zachowuje oba odczyty, otwartą czynność i termin.'),
        Variant(
            'Przygotowano nową wersję instrukcji prowadzenia ewidencji w symulatorze. '
            'Jedynie zatwierdzona wersja ma status obowiązującej. Kolejna zmiana potrzebuje jasnego stanu sprawy.',
            ('Dokument', 'Dostępna informacja', 'Status'),
            (('Instrukcja 2', 'Obecna karta ćwiczenia', 'Zatwierdzona'), ('Instrukcja 3', 'Dodano nowe pole', 'Projekt'),
             ('Weryfikacja 3', 'Zespół dokumentacji, do 10:00', 'Oczekuje')),
            'Która notatka przekazuje jednocześnie aktualny stan, ograniczenie i dalszy krok?',
            ('„Obowiązuje wersja 2. Wersja 3 jest projektem; weryfikacja do 10:00 przez zespół dokumentacji.”',
             '„Wersja 3 ma wyższy numer, więc od razu obowiązuje.”',
             '„Wstrzymać cały proces. Żadna instrukcja nie obowiązuje.”'), 0,
            'Wyższy numer nie zastępuje zatwierdzenia. Wersja 2 pozostaje aktualna, a projekt 3 '
            'wymaga zaplanowanej weryfikacji. Nie ma informacji, że proces został wstrzymany.'),
        Variant(
            'Na końcu zmiany masz przekazać stan ćwiczenia z rejestracji próbki. '
            'Za zamknięte uważa się je dopiero po uzyskaniu obu potwierdzeń.',
            ('Czynność', 'Informacja', 'Status'),
            (('Rejestracja', 'Próbka widnieje w ewidencji', 'Potwierdzona'),
             ('Kontrola oznaczenia', 'Zgłoszenie wysłane', 'Brak potwierdzenia'),
             ('Sprawdzenie', 'Stanowisko kontroli, do 11:15', 'Oczekuje')),
            'Jak przekazać sprawę bez niepotwierdzonych stwierdzeń?',
            ('„Zamknięte. Samo wysłanie zgłoszenia zastępuje kontrolę oznaczenia.”',
             '„Brak potwierdzenia kontroli oznacza, że oznaczenie jest błędne.”',
             '„Rejestracja potwierdzona, kontrola oznaczenia nadal otwarta. Stanowisko kontroli: do 11:15.”'), 2,
            'Zgłoszenie to nie potwierdzenie wyniku. Nie wolno ani zamknąć sprawy, ani wnioskować, '
            'że oznaczenie jest błędne. Notatka podaje wykonaną czynność i otwarty krok z terminem.'),
    )


def systems(initial: int, values: tuple[tuple[int, int], ...], choices: tuple[int, int, int]) -> Variant:
    queue = initial
    records = []
    for i, (arrival, capacity) in enumerate(values, 1):
        available = queue + arrival
        received = min(capacity, available)
        queue = available - received
        records.append(f'{i}. okres: {available} dostępnych − {received} odebranych = {queue}')
    if len(set(choices)) != 3 or queue not in choices:
        raise ValueError('Odpowiedzi muszą być różne i zawierać obliczony wynik.')
    return Variant(
        f'W symulowanej kolejce magazynowej na początku jest {initial} paczek. W każdym okresie najpierw '
        'dodawane są wszystkie nowe paczki. Na końcu odbierane jest tyle, ile pozwala limit odbioru, ale '
        'nie więcej niż jest dostępnych. Niezrealizowany limit nie przechodzi na następny okres.',
        ('Okres', 'Nowe paczki', 'Limit odbioru'),
        tuple((str(i), str(arrival), str(capacity)) for i, (arrival, capacity) in enumerate(values, 1)),
        'Ile paczek pozostało w kolejce na końcu trzeciego okresu?',
        tuple(f'{n} szt.' for n in choices), choices.index(queue),
        '; '.join(records) + '. Stan kolejki nie może spaść poniżej zera. '
        'Niewykorzystany limit wcześniejszego okresu nie zmniejsza przyszłego napływu.',
    )


EXERCISES = {
    'diagnosis-delay': Exercise('diagnosis', 'Najpierw znajdź odchylenie',
        'Wybierz obserwację na podstawie łącznej zmiany czasu.', (
            diagnosis('przygotowania wysyłki', ((9, 15, 8), (6, 9, 12), (4, 6, 6))),
            diagnosis('przygotowania dokumentacji', ((8, 10, 15), (10, 17, 7), (5, 6, 6))),
            diagnosis('kompletacji materiałów', ((6, 8, 7), (5, 7, 7), (3, 10, 6))),
        )),
    'precision-pieces': Exercise('precision', 'Odchylenie po odjęciu opakowania',
        'Porównaj masę netto zestawu z planem i dopuszczalną tolerancją.', (
            precision(18, 4, ((10, 208, 35), (16, 329, 45), (9, 194, 30))),
            precision(30, 7, ((7, 250, 40), (9, 291, 28), (11, 360, 40))),
            precision(25, 5, ((12, 340, 35), (8, 241, 30), (10, 277, 30))),
        )),
    'planning-slots': Exercise('planning', 'Znajdź właściwe okno pracy',
        'Uwzględnij dostępność materiału, czas czynności i termin.', (
            planning(8*60+40, 40, 10*60, ((8*60+25, 9*60), (9*60, 9*60+30), (9*60+5, 10*60+20))),
            planning(9*60+20, 35, 10*60+20, ((9*60, 9*60+45), (9*60+25, 10*60), (10*60, 11*60))),
            planning(13*60+10, 25, 14*60, ((13*60+5, 13*60+35), (13*60+35, 13*60+55), (13*60+45, 14*60+20))),
        )),
    'handover-check': Exercise('handover', 'Przekazanie otwartej sprawy',
        'Oddziel zapisane fakty od hipotez oraz pozostałych czynności.', handover()),
    'systems-flow': Exercise('systems', 'Bilans kolejki',
        'Prześledź zmianę stanu przy zmiennym napływie i limicie odbioru.', (
            systems(3, ((2, 8), (9, 4), (3, 4)), (4, 1, 7)),
            systems(4, ((1, 6), (7, 2), (6, 3)), (7, 11, 8)),
            systems(5, ((5, 3), (2, 12), (8, 2)), (3, 6, 9)),
        )),
}


def _revised_handover() -> tuple[Variant, Variant, Variant]:
    # Each note preserves comparable structure and participants. An answer
    # must be checked against the actual recorded state, not sheer verbosity.
    a, b, c = EXERCISES['handover-check'].variants
    return (
        replace(a, choices=(
            '„Dokument: 40; liczenie: 38. Przyjęcia: do 14:30 wpisać w karcie potwierdzony brak 2 sztuk.”',
            '„Dokument: 40; liczenie: 38. Przyjęcia: do 14:30 ponownie policzyć i wpisać wynik w karcie.”',
            '„Dokument: 40; liczenie: 38. Przyjęcia: do 14:30 zapisać w karcie 38 jako ostateczny stan.”',
        ), correct=1),
        replace(b, choices=(
            '„Wersja 3 obowiązuje; wersja 2 jest poprzednia. Zespół dokumentacji: do 10:00 uzupełnić akceptację 3.”',
            '„Wersja 2 obowiązuje; wersja 3 jest projektem. Zespół dokumentacji: do 10:00 wdrożyć wersję 3.”',
            '„Wersja 2 obowiązuje; wersja 3 jest projektem. Zespół dokumentacji: do 10:00 zweryfikować 3.”',
        ), correct=2),
        replace(c, choices=(
            '„Rejestracja i oznaczenie potwierdzone. Stanowisko kontroli: do 11:15 zamknąć wpis rejestracji.”',
            '„Rejestracja potwierdzona; kontrola otwarta. Stanowisko kontroli: do 11:15 sprawdzić oznaczenie.”',
            '„Rejestracja potwierdzona; oznaczenie błędne. Stanowisko kontroli: do 11:15 wpisać błąd oznaczenia.”',
        ), correct=1),
    )


# v1 generators, source data, ordering and results stay frozen. Edition 2 is a
# separate immutable teaching catalog with the same five durable family IDs.
# For the first three families, two examples still consolidate the same
# original skill; the third changes the reasoning boundary, not just position.
EXERCISES_V2 = {
    'diagnosis-delay': replace(EXERCISES['diagnosis-delay'], variants=(
        *EXERCISES['diagnosis-delay'].variants[:2],
        # The largest single overrun (Przekazanie) does not give the largest
        # aggregate change; faster second measurements affect the sum.
        diagnosis('kompletacji materiałów', ((6, 9, 5), (5, 9, 9), (3, 10, 2))),
    )),
    'precision-pieces': replace(EXERCISES['precision-pieces'], variants=(
        *EXERCISES['precision-pieces'].variants[:2],
        # Lower limit breached, another row still exactly at upper boundary.
        precision(25, 5, ((12, 328, 35), (8, 232, 30), (10, 285, 30))),
    )),
    'planning-slots': replace(EXERCISES['planning-slots'], variants=(
        *EXERCISES['planning-slots'].variants[:2],
        # An early window is too short after readiness; a later one is too
        # late despite its long nominal duration. Middle fits exactly.
        planning(13*60+15, 25, 14*60, ((13*60+5, 13*60+35), (13*60+30, 13*60+55), (13*60+40, 14*60+20))),
    )),
    'handover-check': replace(EXERCISES['handover-check'], variants=_revised_handover()),
    'systems-flow': replace(EXERCISES['systems-flow'], variants=(
        # Plausible alternatives: the penultimate state, or an erroneous
        # sum of all capacities even when there are not enough parcels.
        systems(3, ((2, 8), (9, 4), (3, 4)), (5, 4, 1)),
        systems(4, ((1, 6), (7, 2), (6, 3)), (7, 8, 5)),
        systems(5, ((5, 3), (2, 12), (8, 2)), (3, 0, 6)),
    )),
}


def practice_version(edition: int) -> PracticeVersion:
    if edition == 1:
        return VERSION
    if edition == 2:
        return REVISION
    raise ValueError('Nieznana edycja ćwiczeń.')


def _edition_items(edition: int) -> dict[str, Exercise]:
    return EXERCISES if practice_version(edition) == VERSION else EXERCISES_V2


def practice_catalog(edition: int = 1) -> PracticeCatalog:
    return PracticeCatalog(version=practice_version(edition), exercises=[PracticeMetadata(
        id=key, skill=item.skill, title=item.title, summary=item.summary, variants=len(item.variants),
    ) for key, item in _edition_items(edition).items()])


def practice_prompt(id: str, variant: int, edition: int = 1) -> PracticePrompt:
    item = _edition_items(edition)[id]
    entry = item.variants[variant]
    # Explicit public projection, not a serialization of the private answer key.
    return PracticePrompt(id=id, skill=item.skill, title=item.title, variant=variant, variants=len(item.variants),
                          scenario=entry.scenario, columns=list(entry.columns), rows=[list(r) for r in entry.rows],
                          question=entry.question, choices=list(entry.choices), version=practice_version(edition))


def practice_feedback(id: str, answer: PracticeAnswer, edition: int = 1) -> PracticeFeedback:
    version = practice_version(edition)
    if answer.version != version:
        raise ValueError('Niezgodna rewizja ćwiczenia.')
    entry = _edition_items(edition)[id].variants[answer.variant]
    return PracticeFeedback(correct=answer.choice == entry.correct, explanation=entry.explanation,
                            correct_choice=entry.correct, version=version)
