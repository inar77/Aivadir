"""Optional post-answer diagrams derived from the exact published short worksheet.

No new grading or personal data. Unsupported/malformed explanatory source data
fall back to the canonical textual feedback; no guessed measurements/values.
"""
from typing import Annotated, Literal
import re
from pydantic import BaseModel, Field
from practice_lab import PracticeAnswer, PracticeFeedback, PracticePrompt, PracticeVersion, practice_prompt


class DiagnosisRow(BaseModel):
    label: str
    first_change: int
    second_change: int
    total: int


class DiagnosisReview(BaseModel):
    kind: Literal['diagnosis'] = 'diagnosis'
    rows: list[DiagnosisRow] = Field(min_length=3, max_length=3)


class PrecisionRow(BaseModel):
    label: str
    target: int
    net: int
    difference: int
    within: bool


class PrecisionReview(BaseModel):
    kind: Literal['precision'] = 'precision'
    per_piece: int
    tolerance: int
    rows: list[PrecisionRow] = Field(min_length=3, max_length=3)


class PlanningRow(BaseModel):
    label: str
    window_start: int
    window_end: int
    start: int
    finish: int
    limit: int
    margin: int
    fits: bool


class PlanningReview(BaseModel):
    kind: Literal['planning'] = 'planning'
    ready: int
    deadline: int
    duration: int
    rows: list[PlanningRow] = Field(min_length=3, max_length=3)


class QueueRow(BaseModel):
    label: str
    opening: int
    incoming: int
    capacity: int
    available: int
    received: int
    closing: int
    unused: int


class QueueReview(BaseModel):
    kind: Literal['systems'] = 'systems'
    initial: int
    rows: list[QueueRow] = Field(min_length=3, max_length=3)


ReviewData = Annotated[DiagnosisReview | PrecisionReview | PlanningReview | QueueReview,
                       Field(discriminator='kind')]


class PracticeReview(BaseModel):
    revision: Literal['practice-review.v1'] = 'practice-review.v1'
    practice_version: PracticeVersion
    id: str
    variant: int
    choice: int
    correct_choice: int
    data: ReviewData


class PracticeIllustratedFeedback(PracticeFeedback):
    review: PracticeReview | None


def _int(value: str) -> int:
    if not re.fullmatch(r'\d{1,4}', value):
        raise ValueError('Nieznany format liczby źródłowej.')
    return int(value)


def _minutes(value: str) -> int:
    m = re.fullmatch(r'(\d\d):(\d\d)', value)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError('Nieznany format czasu źródłowego.')
    return int(m[1]) * 60 + int(m[2])


def _only(values) -> int:
    key, = values
    return key


def _diagnosis(p: PracticePrompt):
    if p.columns != ['Etap', 'Czas odniesienia [min]', 'Partia 1 [min]', 'Partia 2 [min]']:
        raise ValueError('Nieobsługiwane źródło diagnozy.')
    rows = []
    for label, base, first, second in p.rows:
        d1, d2 = _int(first)-_int(base), _int(second)-_int(base)
        rows.append(DiagnosisRow(label=label, first_change=d1, second_change=d2, total=d1+d2))
    best = _only(j for j,r in enumerate(rows) if r.total == max(x.total for x in rows))
    return DiagnosisReview(rows=rows), p.choices.index(rows[best].label)


def _precision(p: PracticePrompt):
    if p.columns != ['Zestaw', 'Planowana liczba sztuk', 'Masa brutto [g]', 'Opakowanie [g]']:
        raise ValueError('Nieobsługiwane źródło masy.')
    mass = _int(re.search(r'wzorcową masę (\d{1,4}) g', p.scenario)[1])
    tolerance = _int(re.search(r'±(\d{1,4}) g', p.scenario)[1])
    rows = []
    for label, count, gross, tare in p.rows:
        target, net = _int(count)*mass, _int(gross)-_int(tare)
        d = net-target
        rows.append(PrecisionRow(label=label, target=target, net=net, difference=d,
                                 within=-tolerance <= d <= tolerance))
    best = _only(j for j,r in enumerate(rows) if not r.within)
    return PrecisionReview(per_piece=mass, tolerance=tolerance, rows=rows), p.choices.index(rows[best].label)


def _planning(p: PracticePrompt):
    if p.columns != ['Możliwe okno rezerwacji', 'Początek', 'Koniec']:
        raise ValueError('Nieobsługiwane okna.')
    m = re.search(r'Materiał będzie gotowy o (\d\d:\d\d), czynność trwa (\d{1,4}) min bez przerwy, '
                  r'a ukończenie musi nastąpić najpóźniej o (\d\d:\d\d)', p.scenario)
    ready, duration, deadline = _minutes(m[1]), _int(m[2]), _minutes(m[3])
    if not 0 < duration <= 1440 or ready > deadline:
        raise ValueError('Niespójne warunki czasowe.')
    rows = []
    for label, lo, hi in p.rows:
        a, b = _minutes(lo), _minutes(hi)
        if a >= b:
            raise ValueError('Nieobsługiwane okno.')
        start, limit = max(a, ready), min(b, deadline)
        finish = start+duration
        if finish > 1440:
            raise ValueError('Nieobsługiwane przejście do innego dnia.')
        margin = limit-finish
        rows.append(PlanningRow(label=label, window_start=a, window_end=b, start=start,
                                finish=finish, limit=limit, margin=margin, fits=margin >= 0))
    best = _only(j for j,r in enumerate(rows) if r.fits)
    return PlanningReview(ready=ready, deadline=deadline, duration=duration, rows=rows), p.choices.index(rows[best].label)


def _queue(p: PracticePrompt):
    if p.columns != ['Okres', 'Nowe paczki', 'Limit odbioru']:
        raise ValueError('Nieobsługiwane źródło kolejki.')
    initial = _int(re.search(r'na początku jest (\d{1,4}) paczek', p.scenario)[1])
    rows = []
    opening = initial
    for label, arrivals, capacity in p.rows:
        n, cap = _int(arrivals), _int(capacity)
        available = opening+n
        received = min(available,cap)
        closing = available-received
        rows.append(QueueRow(label=label, opening=opening, incoming=n, capacity=cap,
                             available=available, received=received, closing=closing, unused=cap-received))
        opening = closing
    return QueueReview(initial=initial, rows=rows), p.choices.index(f'{opening} szt.')


_BUILD = {'diagnosis-delay': _diagnosis, 'precision-pieces': _precision,
          'planning-slots': _planning, 'systems-flow': _queue}


def illustrated_feedback(id: str, answer: PracticeAnswer, edition: int,
                         feedback: PracticeFeedback) -> PracticeIllustratedFeedback:
    review = None
    if id in _BUILD and answer.version == feedback.version:
        try:
            prompt = practice_prompt(id, answer.variant, edition)
            if prompt.version != answer.version:
                raise ValueError('Niezgodna rewizja arkusza.')
            chart, expected = _BUILD[id](prompt)
            if expected != feedback.correct_choice:
                raise ValueError('Omówienie nie odpowiada sprawdzonej wersji.')
            review = PracticeReview(practice_version=prompt.version, id=id, variant=answer.variant,
                                    choice=answer.choice, correct_choice=feedback.correct_choice, data=chart)
        except (ValueError, IndexError, KeyError, TypeError):
            # Never render an invented chart if a future prompt is unsupported.
            # The existing textual evaluation remains authoritative.
            pass
    return PracticeIllustratedFeedback(**feedback.model_dump(), review=review)
