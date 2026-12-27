"""Model przenośnego planu i podsumowanie zaplanowanych ćwiczeń."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from assessment import AssessmentAnswers
from catalog import BY_ID
from engine import Profile

IsoDay = Annotated[date, Field(strict=False)]
TaskId = Annotated[str, Field(min_length=1, max_length=32)]


class PlanEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    done: bool = False
    duty: bool = False
    due: IsoDay | None = None


class Journal(BaseModel):
    """Format JSON używany zarówno do podglądu, jak i do wznowienia pracy."""

    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    profile: Profile
    entries: dict[TaskId, PlanEntry] = Field(max_length=len(BY_ID))
    samples: dict[TaskId, bool] = Field(max_length=len(BY_ID))
    assessment: AssessmentAnswers | None = None

    @model_validator(mode="after")
    def check_tasks(self):
        if (self.entries.keys() | self.samples.keys()) - BY_ID.keys():
            raise ValueError("Plan zawiera ćwiczenie spoza aktualnego katalogu.")
        return self


def summarize(journal: Journal, today: date) -> dict:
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
