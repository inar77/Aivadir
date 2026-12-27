"""Portable, bounded snapshots for the user's own training journal, not credentials.

Keep past summaries independent of the current bank. No raw answers, identity,
per-person ranking or backend persistence belongs in an archived attempt.
"""
from datetime import datetime
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


# Keep this small export contract in sync with readArchive() in static/app.js.
UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
AttemptId = Annotated[str, Field(min_length=36, max_length=36, pattern=UUID_PATTERN)]
Revision = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9._-]+$")]
Count = Annotated[int, Field(ge=0, le=1000)]


class SkillSnapshot(_Record):
    id: Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9_-]*$")]
    label: Annotated[str, Field(min_length=1, max_length=80)]
    attempted: Count
    correct: Count
    total: Annotated[int, Field(ge=1, le=1000)]

    @field_validator("label")
    @classmethod
    def printable(cls, label: str) -> str:
        if label != label.strip() or any(
            unicodedata.category(char).startswith("C") or unicodedata.category(char) in {"Zl", "Zp"}
            for char in label
        ):
            raise ValueError("Niepoprawna nazwa obszaru.")
        return label

    @model_validator(mode="after")
    def check_counts(self):
        if not self.correct <= self.attempted <= self.total:
            raise ValueError("Liczby odpowiedzi nie są spójne.")
        return self


class AttemptSnapshot(_Record):
    attempt_id: AttemptId
    saved_at: Annotated[str, Field(min_length=24, max_length=24,
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$")]
    bank_version: Revision
    method_version: Revision
    skills: list[SkillSnapshot] = Field(min_length=1, max_length=8)

    @field_validator("saved_at")
    @classmethod
    def real_utc_date(cls, value: str) -> str:
        datetime.fromisoformat(value[:-1] + "+00:00")  # real calendar date, not just a pattern
        return value

    @model_validator(mode="after")
    def check_skills(self):
        if len({s.id for s in self.skills}) != len(self.skills) or not any(s.attempted for s in self.skills):
            raise ValueError("Wpis wymaga unikalnych obszarów i co najmniej jednej rozwiązanej próbki.")
        return self


class AttemptHistory(_Record):
    version: Literal[1]
    active_attempt_id: AttemptId | None
    attempts: list[AttemptSnapshot] = Field(max_length=40)

    @field_validator("version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Wersja historii musi być liczbą całkowitą.")
        return value

    @model_validator(mode="after")
    def check_ids(self):
        ids = {x.attempt_id for x in self.attempts}
        if len(ids) != len(self.attempts) or (
            self.active_attempt_id is not None and self.active_attempt_id not in ids
        ):
            raise ValueError("Powtarzający się lub nieznany identyfikator wpisu.")
        return self
