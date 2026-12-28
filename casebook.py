"""Synthetic, stateless work samples. One source, one calculation and one decision.

The numeric answer is checked against the *chosen* row: one mistake selecting a
record must not erase a sound calculation on that record. No result is added to
an assessment, certificate, profile or history.
"""
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field
from bounded_record import BoundedRecord
from api_contract import Problem, WRITE_ERRORS

Version = Literal['casebook.v1', 'casebook.v2']
VERSION: Version = 'casebook.v1'
REVISION: Version = 'casebook.v2'
Kind = Literal['weigh', 'schedule', 'edition', 'flow', 'documents']
RowId = Literal['a', 'b', 'c']
DecisionId = Literal['n1', 'n2', 'n3']
Variant = Annotated[int, Field(ge=0, le=2)]
ROWS: tuple[RowId, ...] = ('a', 'b', 'c')
NOTES: tuple[DecisionId, ...] = ('n1', 'n2', 'n3')


class Model(BoundedRecord):
    pass


class CaseMeta(Model):
    id: Kind
    title: str
    domain: str
    variants: int


class CaseCatalog(Model):
    version: Version
    cases: list[CaseMeta]


class Fact(Model):
    label: str
    value: str


class SourceRow(Model):
    id: RowId
    label: str
    values: list[str]


class Decision(Model):
    id: DecisionId
    text: str


class CasePrompt(Model):
    version: Version
    id: Kind
    variant: Variant
    title: str
    brief: str
    facts: list[Fact]
    columns: list[str]
    rows: list[SourceRow]
    record_question: str
    number_question: str
    number_hint: str
    unit: str
    decision_question: str
    decisions: list[Decision]


class CaseAnswer(Model):
    version: Version
    variant: Variant
    row_id: RowId
    value: int = Field(ge=-9999, le=9999)
    decision_id: DecisionId


class Check(Model):
    step: Literal['record', 'calculation', 'decision']
    correct: bool
    expected: str
    explanation: str


class CaseRevisionConflict(Model):
    detail: str


class CaseFeedback(Model):
    version: Version
    id: Kind
    variant: Variant
    row_id: RowId
    value: int
    decision_id: DecisionId
    complete: bool
    checks: list[Check]


@dataclass(frozen=True)
class _Solution:
    record: int
    values: tuple[int, ...]
    decision: int
    record_why: str
    calculations: tuple[str, ...]
    decision_why: str


@dataclass(frozen=True)
class _Case:
    prompt: CasePrompt
    key: _Solution


def _rows(labels, matrix):
    return [SourceRow(id=idx, label=label, values=list(map(str, values)))
            for idx, label, values in zip(ROWS, labels, matrix, strict=True)]


def _facts(*pairs):
    return [Fact(label=label, value=value) for label, value in pairs]


def _choices(variant, good, other1, other2):
    # The answer occupies a different place in each variant and case family.
    offset = variant % 3
    items = [other1, other2]
    items.insert(offset, good)
    return [Decision(id=i, text=t) for i, t in zip(NOTES, items, strict=True)], offset


def _weigh(i):
    # Each tuple is (planned piece count, gross mass, container mass).
    data = (
        (24, 5, ((10, 290, 49), (12, 340, 62), (8, 226, 31))),
        (18, 4, ((16, 334, 44), (11, 240, 40), (13, 291, 46))),
        (32, 6, ((8, 288, 41), (9, 339, 50), (6, 236, 48))),
    )
    unit, tolerance, matrix = data[i]
    labels = ('Seria K', 'Seria M', 'Seria R')
    signed = [gross - tare - count * unit for count, gross, tare in matrix]
    values = tuple(abs(d) for d in signed)
    idx, = [j for j, v in enumerate(values) if v > tolerance]
    choices, dec = _choices(i + 1,
        'Zapisać rozbieżność i ponownie sprawdzić masę lub zawartość.',
        'Wpisać brak konkretnej części wyłącznie na podstawie masy.',
        'Uznać zawartość za poprawną, bo liczba sztuk jest w planie.')
    prompt = CasePrompt(version=VERSION, id='weigh', variant=i, title='Odbiór trzech zestawów',
        brief='W fikcyjnym punkcie pakowania trzy zestawy trafiły na wagę. Wybierz ten, którego masa netto nie mieści się w tolerancji.',
        facts=_facts(('Wzorzec jednej sztuki', f'{unit} g'), ('Tolerancja całego zestawu', f'±{tolerance} g (włącznie)')),
        columns=['Plan [szt.]', 'Brutto [g]', 'Opakowanie [g]'], rows=_rows(labels, matrix),
        record_question='Który zestaw odłożysz do sprawdzenia?',
        number_question='O ile gramów masa netto wybranego zestawu różni się od wzorca?',
        number_hint='Odejmij opakowanie od brutto. Porównaj wynik z planem × masą jednej sztuki. Podaj różnicę bez znaku.',
        unit='g', decision_question='Co zapisać po wykryciu rozbieżności?', decisions=choices)
    calculations = tuple(f'({gross} − {tare}) − ({n} × {unit}) = {d:+d} g. Odległość od wzorca: {abs(d)} g.'
                         for (n, gross, tare), d in zip(matrix, signed, strict=True))
    return _Case(prompt, _Solution(idx, values, dec,
        f'{labels[idx]}: odchylenie {values[idx]} g przekracza {tolerance} g. Pozostałe mieszczą się w granicach.',
        calculations, 'Ważenie wykazuje różnicę. Nie ustala jej przyczyny ani liczby części.'))


def _clock(value):
    return f'{value // 60:02d}:{value % 60:02d}'


def _schedule(i):
    # Times as minutes from midnight. A valid slot must fit readiness, the
    # unbroken duration, slot closing time AND the common dispatch deadline.
    data = (
        (9 * 60 + 10, 25, 10 * 60 + 5, ((9 * 60, 9 * 60 + 30), (9 * 60 + 20, 9 * 60 + 55), (9 * 60 + 50, 10 * 60 + 30))),
        (11 * 60 + 5, 35, 12 * 60 + 10, ((11 * 60 + 45, 12 * 60 + 24), (10 * 60 + 59, 11 * 60 + 37), (11 * 60 + 28, 12 * 60 + 15))),
        (14 * 60 + 8, 20, 15 * 60 + 9, ((14 * 60 + 30, 14 * 60 + 50), (14 * 60, 14 * 60 + 25), (14 * 60 + 52, 15 * 60 + 20))),
    )
    ready, duration, deadline, windows = data[i]
    windows = windows[1:] + windows[:1]  # no common answer-position pattern across families
    labels = ('Sala A', 'Sala B', 'Sala C')
    starts = [max(ready, lo) for lo, _ in windows]
    ends = [s + duration for s in starts]
    limits = [min(hi, deadline) for _, hi in windows]
    values = tuple(lim - end for lim, end in zip(limits, ends, strict=True))
    idx, = [j for j, v in enumerate(values) if v >= 0]
    choices, dec = _choices(i + 2,
        'Wskazać jedno pełne okno i czas zakończenia przed terminem lub dokładnie w nim.',
        'Zsumować połówki dwóch wolnych okien, nawet jeśli pomiędzy nimi jest przerwa.',
        'Obiecać termin na podstawie czasu zamknięcia sali, pomijając odbiór materiału.')
    prompt = CasePrompt(version=VERSION, id='schedule', variant=i, title='Okno w pracowni',
        brief='Zarezerwuj jedną salę na nieprzerwane sprawdzenie próbki. Próbka musi być gotowa, a praca ukończona przed odbiorem lub w jego chwili.',
        facts=_facts(('Próbka gotowa', _clock(ready)), ('Praca bez przerwy', f'{duration} min'), ('Termin odbioru', _clock(deadline))),
        columns=['Początek okna', 'Koniec okna'], rows=_rows(labels, [(_clock(lo), _clock(hi)) for lo, hi in windows]),
        record_question='Które okno spełnia wszystkie warunki?',
        number_question='Ile minut po wykonaniu zadania zostanie do zamknięcia sali lub odbioru, zależnie od tego, co nastąpi wcześniej?',
        number_hint='Licz od późniejszej z chwil: otwarcia lub gotowości próbki. Po zakończeniu sprawdź wcześniejszy limit: zamknięcie lub odbiór. Brak czasu wpisz z minusem.',
        unit='min', decision_question='Jak uzasadnisz decyzję w notatce?', decisions=choices)
    calculations = tuple(f'Start {_clock(start)} → koniec {_clock(end)}; obowiązujący limit {_clock(lim)}. Różnica: {v} min.'
                         for start, end, lim, v in zip(starts, ends, limits, values, strict=True))
    return _Case(prompt, _Solution(idx, values, dec,
        f'{labels[idx]}: pełne {duration} min mieści się w dostępnym czasie. Zapas {values[idx]} min (zero również wystarcza).',
        calculations, 'Nieprzerwana praca musi zmieścić się i w oknie sali, i w terminie odbioru.'))


def _edition(i):
    # Opening stock, today's intake, copies already reserved, new order.
    data = (
        ((25, 8, 5, 31), (18, 4, 3, 26), (35, 5, 4, 21)),
        ((16, 3, 5, 12), (31, 5, 7, 31), (20, 6, 8, 27)),
        ((28, 3, 8, 29), (14, 6, 5, 15), (33, 2, 4, 34)),
    )
    matrix = data[i][-1:] + data[i][:-1]
    labels = ('Atlas', 'Szkicownik', 'Katalog')
    available = [opening + incoming - reserved for opening, incoming, reserved, _ in matrix]
    values = tuple(max(0, order - a) for (*_, order), a in zip(matrix, available, strict=True))
    idx, = [j for j, n in enumerate(values) if n == max(values)]
    choices, dec = _choices(i,
        'Podać niedobór wobec nowego zamówienia, z zachowaniem wcześniejszych rezerwacji.',
        'Przyjąć, że różnica w planie jest dowodem zaginięcia egzemplarzy.',
        'Odwołać wszystkie wcześniejsze rezerwacje bez potwierdzenia.')
    prompt = CasePrompt(version=VERSION, id='edition', variant=i, title='Nakład małej drukarni',
        brief='Drukarnia przyjęła nowe zamówienie na trzy tytuły. Dostawa z dzisiaj już dotarła, ale wcześniejsze rezerwacje nadal obowiązują.',
        facts=_facts(('Jednostka', 'egzemplarze'), ('Rezerwacje', 'odlicz od dostępnych')),
        columns=['Otwarcie', 'Dostawa', 'Rezerwacje', 'Zamówienie'], rows=_rows(labels, matrix),
        record_question='Którego tytułu brakuje najwięcej do nowego zamówienia?',
        number_question='Ilu egzemplarzy wybranego tytułu brakuje do nowego zamówienia?',
        number_hint='Dostępne = otwarcie + dostawa − rezerwacje. Jeśli wystarcza na nowe zamówienie, wpisz 0.',
        unit='egz.', decision_question='Jak opisać ten wynik?', decisions=choices)
    calculations = tuple(f'Dostępne: {o} + {a} − {r} = {stock}. Zamówiono {d}; niedobór: {n} egz.'
                         for (o, a, r, d), stock, n in zip(matrix, available, values, strict=True))
    return _Case(prompt, _Solution(idx, values, dec,
        '; '.join(f'{name}: {n} egz.' for name, n in zip(labels, values, strict=True)) + '. Wybieramy największy niedobór.',
        calculations, 'Niedobór wobec nowego zamówienia to stan planu. Nie mówi o zaginięciu ani nie zwalnia wcześniejszej rezerwacji.'))



def _flow(i: int, revised: bool = False) -> _Case:
    """Observe stock after each *net* posting; the final sum alone is insufficient."""
    # Each row holds opening stock and three successive, signed NET changes.
    data = (
        (10, ('09:00', '10:00', '11:00'),
         ((4, 3, -2, 3), (6, 2, -1, 3), (7, 5, -4, -1))),
        (12, ('12:15', '12:45', '13:15'),
         ((8, 2, 5, -6), (7, -2, 5, 2), (10, -5, 3, 3))),
        (8, ('14:10', '14:30', '14:50'),
         ((4, 4, -4, -1), (6, 3, 1, -3), (5, 0, 2, 1))),
    )
    cap, times, matrix = data[i]
    if revised and i == 2:
        # Alternate boundary pattern: A first exceeds at the *last* posting;
        # B and C both touch, but do not exceed, capacity. Two variants need
        # not have a different answer position. v1 data stay frozen.
        matrix = ((4, 2, -1, 4), (6, 2, 0, -3), (5, 0, 2, 1))
    labels = ('Taca A', 'Taca B', 'Taca C')
    states = []
    for opening, *changes in matrix:
        path = [opening]
        for delta in changes:
            path.append(path[-1] + delta)
        states.append(path)
    peaks = tuple(max(path) for path in states)
    record, = (j for j, peak in enumerate(peaks) if peak > cap)
    first = next(j for j, count in enumerate(states[record][1:]) if count > cap)
    ending = states[record][-1]

    def note(first_at: str, final: int) -> str:
        return f'Pierwsze przekroczenie: {first_at}. Po ostatnim wpisie: {final} ark.'

    if revised:
        # With three choices, a paired time/final-count note is vulnerable:
        # disjoint pairs let either field solve it, while sharing both correct
        # fields in distractors gives a modal-pair shortcut. Ask exactly for
        # the chronologically first crossing instead. The full feedback still
        # explains the final state and why it may hide an earlier crossing.
        orderings = ((1, 0, 2), (0, 1, 2), (0, 1, 2))[i]
        choices = [f'Pierwsze przekroczenie odnotowano o {times[j]}.' for j in orderings]
        dec = orderings.index(first)
        if len(set(choices)) != 3:
            raise ValueError('Niejednoznaczne godziny przekroczenia.')
        notes = [Decision(id=key, text=text) for key, text in zip(NOTES, choices, strict=True)]
    else:
        notes, dec = _choices(i, note(times[first], ending), note(times[(first+1) % 3], ending),
                               note(times[first], max(0, ending-2)))
    source = [(str(row[0]), *(f'{x:+d}' if x else '0' for x in row[1:])) for row in matrix]
    prompt = CasePrompt(
        version=REVISION if revised else VERSION, id='flow', variant=i, title='Ruch arkuszy na tacach',
        brief='W introligatorni zapisywano, ile arkuszy przybyło lub ubyło. Sprawdź stan każdej tacy po kolejnych wpisach.',
        facts=_facts(('Pojemność tacy', f'{cap} ark.'), ('Znak zapisu', '+ przybyło · − ubyło')),
        columns=['Otwarcie', *times], rows=_rows(labels, source),
        record_question='Która taca choć raz się przepełniła?',
        number_question='Ile arkuszy było na wybranej tacy w szczycie?',
        number_hint='Zacznij od otwarcia. Dodawaj kolejne zmiany ze znakiem i sprawdź największy ze stanów. Stan równy pojemności nie przekracza limitu.',
        unit='ark.', decision_question=('Która notatka wskazuje pierwszy moment przekroczenia pojemności?'
                                       if revised else 'Która notatka opisuje tacę, na której przekroczono limit?'), decisions=notes)
    calculations = tuple('Kolejne stany: ' + ' → '.join(map(str, path)) + f'. Szczyt: {max(path)} ark.'
                         for path in states)
    why = f'O {times[first]} po raz pierwszy jest {states[record][first+1]} ark., czyli więcej niż {cap}. '
    if revised:
        why += f'Po ostatnim wpisie jest {ending} ark. ' + (
            'Stan nadal przekracza pojemność.' if ending > cap else
            'Stan wrócił do limitu, ale nie unieważnia wcześniejszego przekroczenia.')
    else:
        why += 'Stan końcowy sam tego nie pokazuje.'
    return _Case(prompt, _Solution(record, peaks, dec,
        f'{labels[record]}: szczyt {peaks[record]} ark. przy pojemności {cap}. Pozostałe tace nie przekroczyły limitu.',
        calculations, why))


_ATTACHMENT = {'M': 'mapa', 'O': 'opis', 'R': 'rysunek', 'S': 'spis', 'T': 'tabela'}


def _documents(i: int, revised: bool = False) -> _Case:
    """Compare the authoritative issue + required set to the actual receipt pairs.

    Extra, duplicate, older AND newer unapproved attachments cannot cover a gap.
    The public worksheet contains the records, not the derived set of gaps.
    """
    # (approved issue, required attachment codes, received code:issue pairs)
    data = (
        ((4, 'MOT', 'O:4 M:3 T:5 O:4'), (3, 'ORS', 'O:3 R:2 R:3 S:3'), (2, 'RS', 'R:2 S:1 M:2')),
        ((6, 'MOR', 'M:6 O:6 R:5 T:6'), (5, 'OT', 'T:5 O:5 O:6'), (7, 'MRST', 'R:7 M:6 S:8 T:7')),
        ((2, 'MOT', 'O:2 T:2 M:3'), (3, 'ORST', 'S:3 O:2 R:4 T:2 S:3'), (4, 'MRS', 'M:4 R:4 S:4 T:2')),
    )
    labels = ('Zeszyt A', 'Zeszyt B', 'Zeszyt C')
    matrix = data[i]
    if revised and i == 2:
        # Preserve the three source conflicts (outdated, future, duplicates)
        # while avoiding one correct record in each position by design.
        matrix = ((2, 'MORT', 'O:2 M:3 R:1 T:3 O:2'),
                  (3, 'ORST', 'S:3 O:2 R:3 T:3 S:3'),
                  (4, 'MRS', 'M:4 R:4 S:4 T:2'))
    gaps = []
    source = []
    explanations = []
    for issue, required, slips in matrix:
        received = [s.split(':') for s in slips.split()]
        current = {code for code, tag in received if int(tag) == issue}
        missing = tuple(code for code in required if code not in current)
        gaps.append(missing)
        source.append((str(issue), ', '.join(required), ', '.join(slips.split())))
        current_names = ', '.join(_ATTACHMENT[c] for c in required if c in current) or 'brak'
        missing_names = ', '.join(_ATTACHMENT[c] for c in missing) or 'brak'
        explanations.append(f'Wymagane materiały w wydaniu {issue}, które dotarły: {current_names}. Niepotwierdzone: {missing_names}.')
    values = tuple(map(len, gaps))
    record, = (j for j, value in enumerate(values) if value == max(values))
    issue, required, _ = matrix[record]
    summary = lambda ids, ver: f'Braki dla wydania {ver}: ' + ', '.join(_ATTACHMENT[c] for c in ids) + '.'
    good = gaps[record]
    # Compare lookalike handover notes. Both the exact code set AND the
    # approved revision must agree. Each synthetic lead row has a known good file.
    present = next(c for c in required if c not in good)
    distract = (present, *good[1:])
    if revised:
        # Every option refers to the approved version, not its numeric tag:
        # a tag would point back to the correct ledger before comparing it.
        # Other options represent different misreadings of the same ledger.
        # At least one incorrect set shares the correct count, at least one
        # differs; the majority of option members is not the correct set.
        orderings = (
            (('M', 'O'), ('M', 'O', 'T'), good),
            (good, ('R', 'S'), ('M', 'R', 'T')),
            (good, ('O', 'R', 'T'), ('M', 'O')),
        )[i]
        dec = (2, 0, 0)[i]
        if len({frozenset(c) for c in orderings}) != 3 or tuple(good) != orderings[dec]:
            raise ValueError('Niejednoznaczne notatki o brakach.')
        notes = [Decision(id=key, text='W zatwierdzonym wydaniu brakuje: ' +
                          ', '.join(_ATTACHMENT[c] for c in codes) + '.')
                 for key, codes in zip(NOTES, orderings, strict=True)]
    else:
        notes, dec = _choices(i + 1, summary(good, issue), summary(distract, issue), summary(good, issue + 1))
    prompt = CasePrompt(
        version=REVISION if revised else VERSION, id='documents', variant=i, title='Kontrola załączników',
        brief='Każdy zeszyt ma zatwierdzone wydanie. Sprawdź, czy dotarły wszystkie wymagane materiały dokładnie w tej wersji.',
        facts=_facts(('Metka w dostawie', 'O:3 = opis, wydanie 3'), ('Duplikat', 'liczy się raz'),
                     *((f'Kod {code}', name) for code, name in _ATTACHMENT.items())),
        columns=['Wydanie', 'Wymagane kody', 'Spis dostawy'], rows=_rows(labels, source),
        record_question='Który zeszyt ma najwięcej braków?',
        number_question='Ilu różnych materiałów brakuje w wybranym zeszycie?',
        number_hint='Porównaj kod i wydanie. Powtórzenie nie zwiększa liczby materiałów. Pomijaj kody spoza rejestru. Gdy komplet jest zgodny, wpisz 0.',
        unit='poz.', decision_question=('Która notatka dokładnie opisuje największe braki w zatwierdzonym wydaniu?'
                           if revised else 'Która notatka dokładnie opisuje największe braki?'), decisions=notes)
    why = f'Zeszyt wymaga wydania {issue}. Dla tych materiałów w dostawie nie ma równocześnie właściwego kodu i wydania.'
    return _Case(prompt, _Solution(record, values, dec,
        '; '.join(f'{label}: {number}' for label, number in zip(labels, values, strict=True)) + '. Porównujemy brakujące pozycje, nie liczbę plików.',
        tuple(explanations), why))

_CORE = {'weigh': ('Kontrola jakości', _weigh), 'schedule': ('Planowanie', _schedule), 'edition': ('Logistyka', _edition)}
_FAMILIES = {**_CORE, 'flow': ('Śledzenie zmian', _flow), 'documents': ('Porównanie źródeł', _documents)}
router = APIRouter(prefix='/api/casebook', tags=['Teczki robocze'])


def _version(edition: int) -> Version:
    return REVISION if edition == 3 else VERSION


def make_case(case_id: str, variant: int, edition: int = 2) -> _Case:
    if case_id not in _FAMILIES:
        raise HTTPException(404, 'Nie ma takiej teczki.')
    if edition == 3 and case_id == 'flow':
        return _flow(variant, revised=True)
    if edition == 3 and case_id == 'documents':
        return _documents(variant, revised=True)
    original = _FAMILIES[case_id][1](variant)
    if edition == 3:
        # The three original families retain their exact learning content.
        return _Case(original.prompt.model_copy(update={'version': REVISION}), original.key)
    return original


@router.get('', response_model=CaseCatalog, summary='Katalog niezależnych ćwiczeń wieloetapowych',
            responses={422: WRITE_ERRORS[422]})
def case_catalog(edition: Annotated[int, Query(ge=1, le=3)] = 1) -> CaseCatalog:
    # Old clients require exactly 3 cases. Preserve that response bit-for-bit;
    # edition=2 remains v1; edition=3 is an explicit new worksheet revision.
    families = _CORE if edition == 1 else _FAMILIES
    return CaseCatalog(version=_version(edition), cases=[CaseMeta(id=cid, title=build(0).prompt.title, domain=domain, variants=3)
                                               for cid, (domain, build) in families.items()])


@router.get('/{case_id}', response_model=CasePrompt, summary='Dane źródłowe, bez klucza odpowiedzi',
            responses={422: WRITE_ERRORS[422], 404: {'model': Problem, 'description': 'Nieznana teczka.'}})
def case_prompt(case_id: str, variant: Annotated[int, Query(ge=0, le=2)] = 0,
                edition: Annotated[int, Query(ge=1, le=3)] = 2) -> CasePrompt:
    return make_case(case_id, variant, edition).prompt


@router.post('/{case_id}/check', response_model=CaseFeedback,
             responses={**WRITE_ERRORS, 404: {'model': Problem, 'description': 'Nieznana teczka.'},
                        409: {'model': Problem, 'description': 'Odpowiedź pochodzi z innej edycji teczki.'}},
             summary='Sprawdź zapis, obliczenie i wniosek bez utrwalania')
def case_check(case_id: str, answer: CaseAnswer,
               edition: Annotated[int, Query(ge=1, le=3)] = 2) -> CaseFeedback:
    version = _version(edition)
    if answer.version != version:
        raise HTTPException(409, 'Ta wersja odpowiedzi nie pasuje do edycji teczki.')
    case = make_case(case_id, answer.variant, edition)
    p, key = case.prompt, case.key
    selected = ROWS.index(answer.row_id)
    expected_value = key.values[selected]
    checks = [Check(step='record', correct=selected == key.record, expected=p.rows[key.record].label, explanation=key.record_why),
              Check(step='calculation', correct=answer.value == expected_value, expected=f'{expected_value} {p.unit}',
                    explanation=f'{p.rows[selected].label}: {key.calculations[selected]}'),
              Check(step='decision', correct=answer.decision_id == p.decisions[key.decision].id, expected=p.decisions[key.decision].text,
                    explanation=key.decision_why)]
    return CaseFeedback(version=version, id=p.id, variant=answer.variant, row_id=answer.row_id, value=answer.value,
                        decision_id=answer.decision_id, complete=all(c.correct for c in checks), checks=checks)
