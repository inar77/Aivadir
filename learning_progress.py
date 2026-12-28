"""Descriptive comparisons for two summaries a learner explicitly selects.

Counters, not people, are compared. A partial saved aggregate has no item
IDs: equal denominators of *answered* items do not mean the same items. Only
two complete observations of the known bank/method identify the item set.
No attempt IDs, dates, archived labels, profiles, or raw answers are needed.
"""
from collections import Counter
from typing import Annotated, Literal

from bounded_record import BoundedRecord
from pydantic import Field, model_validator

from assessment import BANK_VERSION, METHOD_VERSION
from assessment_catalog import CAPABILITIES, DUTIES, SAMPLES
from catalog import BY_ID, SECTORS
from history import Revision
import journal_seal

VERSION = "progress.v1"
SkillId = Literal["diagnosis", "precision", "planning", "handover", "systems"]
Comparison = Literal[
    "no_current", "no_baseline", "version_mismatch", "unsupported_version",
    "scope_mismatch", "partial", "comparable",
]
MAX_SKILLS = len(CAPABILITIES)
EXPECTED = Counter(question.skill for question in SAMPLES.values())
# IDs open actual entry points. Instructions describe observable outputs, not
# levels of people or assumptions about a learner's educational background.
PRACTICE = {
    "diagnosis": (
        "diagnosis-delay", "Porównaj czasy etapów i wybierz odchylenie do sprawdzenia.",
        "Wskaż etap i uzasadnij wybór różnicą czasu, bez zgadywania przyczyny.",
    ),
    "precision": (
        "precision-pieces", "Porównaj masę netto zestawu z dopuszczalnym zakresem.",
        "Po odjęciu opakowania wskaż zestaw poza tolerancją.",
    ),
    "planning": (
        "planning-slots", "Znajdź okno pracy pasujące do dostępności materiału i terminu.",
        "Sprawdź, czy cała czynność mieści się w wybranym oknie.",
    ),
    "handover": (
        "handover-check", "Przygotuj przekazanie otwartej sprawy na podstawie zapisów.",
        "Odróżnij fakt od przypuszczenia i wskaż kolejny krok.",
    ),
    "systems": (
        "systems-flow", "Prześledź napływ i odbiór paczek w kolejnych okresach.",
        "Wyjaśnij stan końcowy, odnosząc się do napływu i możliwego odbioru.",
    ),
}

# No timestamp or inference about causality: the client supplies the earlier
# and later positions. Imported numbers are not authenticated qualifications.
NOTE = ("Zestawienie opisuje te dwa zapisy, nie osoby. Różnicę trafnych odpowiedzi "
        "pokazujemy tylko przy dwóch pełnych zestawach tego obszaru w tej samej, "
        "obsługiwanej wersji. Powtórzenie prób nie dowodzi opanowania zawodu.")


class _Record(BoundedRecord):
    pass


class Counts(_Record):
    attempted: int = Field(ge=0, le=1000)
    correct: int = Field(ge=0, le=1000)
    total: int = Field(ge=1, le=1000)

    @model_validator(mode="after")
    def consistent(self):
        if not self.correct <= self.attempted <= self.total:
            raise ValueError("Niespójne liczniki.")
        return self


class SkillCounts(Counts):
    id: SkillId

    def counts_only(self) -> Counts:
        return Counts(attempted=self.attempted, correct=self.correct, total=self.total)


class ProgressSnapshot(_Record):
    bank_version: Revision
    method_version: Revision
    # Retired, unknown skills are not sent; an old bank can have no known IDs.
    skills: list[SkillCounts] = Field(max_length=MAX_SKILLS)

    @model_validator(mode="after")
    def unique_skills(self):
        if len({s.id for s in self.skills}) != len(self.skills):
            raise ValueError("Powtarzający się obszar.")
        return self

    def revision(self) -> tuple[str, str]:
        return self.bank_version, self.method_version


class StudyConditions(_Record):
    sector: str = Field(min_length=1, max_length=32)
    minutes: int = Field(ge=1, le=480)
    onsite: bool

    @model_validator(mode="after")
    def known_sector(self):
        if self.sector not in SECTORS:
            raise ValueError("Nieznany obszar.")
        return self


class LearningProgressRequest(_Record):
    # Explicit null is meaningful ("I am looking at one entry") and never 0.
    previous: ProgressSnapshot | None
    current: ProgressSnapshot | None
    # Send only the optional IDs/statuses of existing catalog tasks. No custom
    # task descriptions, due dates, user ID, or complete plan file.
    plan: dict[Annotated[str, Field(min_length=1, max_length=32)],
               Literal["planned", "done"]] = Field(default_factory=dict, max_length=len(BY_ID))
    conditions: StudyConditions | None = None

    @model_validator(mode="after")
    def known_tasks(self):
        if self.plan.keys() - BY_ID.keys():
            raise ValueError("Nieznane zadanie.")
        return self


class NextAction(_Record):
    kind: Literal["sample", "practice", "plan"]
    id: str
    action: str
    success: str


class ProgressRow(_Record):
    id: SkillId
    label: str
    previous: Counts | None
    current: Counts | None
    comparison: Comparison
    delta_correct: int | None
    delta_attempted: int | None
    next_step: NextAction


class LearningProgressReport(_Record):
    version: Literal["progress.v1"]
    bank_version: str
    method_version: str
    rows: list[ProgressRow]
    note: str


def _comparison(
    previous: ProgressSnapshot | None,
    current: ProgressSnapshot | None,
    before: Counts | None,
    after: Counts | None,
    expected: int,
) -> tuple[Comparison, int | None, int | None]:
    """Return (comparison, change in correct answers, change in coverage).

    The amount attempted can go *down*, e.g. in a newly started attempt.
    Counts across saved snapshots are never added: samples may overlap.
    """
    if current is None:
        return "no_current", None, None
    if previous is not None and previous.revision() != current.revision():
        return "version_mismatch", None, None
    if current.revision() != (BANK_VERSION, METHOD_VERSION) or not journal_seal.sealed_revision():
        return "unsupported_version", None, None
    if after is None or after.total != expected:
        return "scope_mismatch", None, None
    if previous is None:
        return "no_baseline", None, None
    if before is None or before.total != expected:
        return "scope_mismatch", None, None
    coverage_delta = after.attempted - before.attempted
    if before.attempted != expected or after.attempted != expected:
        return "partial", None, coverage_delta
    return "comparable", after.correct - before.correct, coverage_delta


def _open_task(request: LearningProgressRequest, skill: SkillId) -> str | None:
    cond = request.conditions
    if cond is None:
        return None  # don't guess time, sector or access to facilities
    candidates = []
    for task_id, status in request.plan.items():
        task = BY_ID[task_id]
        skills = DUTIES[task_id][2]
        if (status == "planned" and skill in skills and task.minutes <= cond.minutes
                and (not task.onsite or cond.onsite) and cond.sector in ("all", task.area)):
            # An exercise where this is the primary activity has priority.
            candidates.append((skills[0] != skill, task.minutes, task_id))
    return min(candidates)[2] if candidates else None


def _next_action(request: LearningProgressRequest, skill: SkillId, after: Counts | None) -> NextAction:
    sample_action = NextAction(
        kind="sample", id=skill, action="Wypróbuj zadanie z tego obszaru.",
        success="Odpowiedz na próbę i porównaj swoje podejście z wyjaśnieniem.",
    )
    if (request.current is None or after is None
            or request.current.revision() != (BANK_VERSION, METHOD_VERSION)
            or not journal_seal.sealed_revision()
            or after.total != EXPECTED[skill] or after.attempted == 0):
        return sample_action
    if after.correct == after.attempted:
        if after.attempted < after.total:
            return NextAction(
                kind="sample", id=skill, action="Uzupełnij próby z tego obszaru.",
                success="Wróć do niewykonanego przykładu i sprawdź swoje rozwiązanie.",
            )
        task_id = _open_task(request, skill)
        if task_id is not None:
            task = BY_ID[task_id]
            return NextAction(kind="plan", id=task_id, action=task.next_step, success=task.success)
    practice_id, action, success = PRACTICE[skill]
    return NextAction(kind="practice", id=practice_id, action=action, success=success)


def learning_progress(request: LearningProgressRequest) -> LearningProgressReport:
    """Summarize two chosen observations; never persist or overwrite a plan."""
    def rows_of(snapshot: ProgressSnapshot | None) -> dict[str, Counts]:
        return {s.id: s.counts_only() for s in snapshot.skills} if snapshot else {}

    previous, current = rows_of(request.previous), rows_of(request.current)
    rows = []
    for skill, definition in CAPABILITIES.items():
        before, after = previous.get(skill), current.get(skill)
        comparison, correct, attempted = _comparison(
            request.previous, request.current, before, after, EXPECTED[skill],
        )
        rows.append(ProgressRow(
            id=skill, label=definition.label, previous=before, current=after,
            comparison=comparison, delta_correct=correct, delta_attempted=attempted,
            next_step=_next_action(request, skill, after),
        ))
    return LearningProgressReport(version=VERSION, bank_version=BANK_VERSION, method_version=METHOD_VERSION,
                                  rows=rows, note=NOTE)
