"""Model przenośnego planu i podsumowanie zaplanowanych ćwiczeń."""
from datetime import date
import re
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, field_validator, model_validator
from bounded_record import BoundedRecord

from assessment import AssessmentAnswers
from revision_pin import guard_assessment_shape
from catalog import BY_ID
from engine import Profile
from history import AttemptHistory


def _iso_day(value):
    # Pydantic's non-strict date accepts numeric epoch seconds, which are not
    # calendar dates in the portable file format or the HTTP query contract.
    if type(value) is date:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return date.fromisoformat(value)
    raise ValueError("Podaj datę w formacie RRRR-MM-DD.")


IsoDay = Annotated[date, BeforeValidator(_iso_day)]
TaskId = Annotated[str, Field(min_length=1, max_length=32)]


class PlanEntry(BoundedRecord):

    done: bool = False
    duty: bool = False
    due: IsoDay | None = None


class Journal(BoundedRecord):
    """Format JSON używany zarówno do podglądu, jak i do wznowienia pracy."""

    version: Literal[1, 2]
    profile: Profile
    entries: dict[TaskId, PlanEntry] = Field(max_length=len(BY_ID))
    samples: dict[TaskId, bool] = Field(max_length=len(BY_ID))
    assessment: AssessmentAnswers | None = None

    history: AttemptHistory | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="before")
    @classmethod
    def bounded_assessment(cls, value):
        if isinstance(value, dict):
            guard_assessment_shape(value.get("assessment"))
        return value

    @field_validator("version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Wersja pliku musi być liczbą całkowitą.")
        return value

    @model_validator(mode="after")
    def check_tasks(self):
        if self.version == 2 and self.history is None:
            raise ValueError("Brak historii dla pliku w wersji 2.")
        if self.version == 1 and "history" in self.model_fields_set:
            raise ValueError("Archiwum prób wymaga formatu dziennika w wersji 2.")
        if (self.entries.keys() | self.samples.keys()) - BY_ID.keys():
            raise ValueError("Plan zawiera ćwiczenie spoza aktualnego katalogu.")
        return self


class PlanSummaryRequest(BoundedRecord):
    """Minimum danych koniecznych do podsumowania; bez profilu i historii."""

    entries: dict[TaskId, PlanEntry] = Field(max_length=len(BY_ID))

    @model_validator(mode="after")
    def known_tasks(self):
        if self.entries.keys() - BY_ID.keys():
            raise ValueError("Plan zawiera ćwiczenie spoza aktualnego katalogu.")
        return self


def summarize(journal: Journal | PlanSummaryRequest, today: date) -> dict:
    """Uporządkuj otwarte zadania według terminu, potem kolejności w planie."""
    pending = []
    remaining_minutes = 0
    completed = 0
    overdue = 0
    for task_id, entry in journal.entries.items():
        if entry.done:
            completed += 1
            continue
        remaining_minutes += BY_ID[task_id].minutes
        pending.append((entry.due or date.max, task_id))
        if entry.due is not None and entry.due < today:
            overdue += 1

    # sort jest stabilny: przy tym samym terminie zachowujemy kolejność dodania.
    pending.sort(key=lambda pair: pair[0])
    return {
        "completed": completed,
        "total": len(journal.entries),
        "remaining_minutes": remaining_minutes,
        "overdue": overdue,
        "next_id": pending[0][1] if pending else None,
    }
