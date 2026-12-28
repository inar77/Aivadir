"""Portable v3 journals: preserve old raw answers locally, never reinterpret indices.

The HTTP adapter sees a core plus one optional *current* candidate. History,
local snapshot IDs and detached drafts are deliberately not HTTP fields. The
pure local-file adapter is a reference for browser import and migration, not an
upload endpoint. None of these routines evaluates answers or stores documents.
"""
from copy import deepcopy
import json
from typing import Annotated, Literal

from bounded_record import BoundedRecord, guard_shape
from pydantic import AfterValidator, Field, model_validator, field_validator

from assessment import AssessmentAnswers, BANK_VERSION, METHOD_VERSION
from catalog import BY_ID, SKILLS
from engine import Profile
from history import AttemptHistory, AttemptSnapshot, SkillSnapshot, AttemptId, Revision
from planner import PlanEntry, TaskId
from journal_seal import sealed_revision

MAX_DETACHED = 4
MAX_DRAFT_KEYS = 128
ENCODING = "choice-index.v1"
Status = Literal["empty", "ready", "version_mismatch", "question_mismatch"]
LocalStatus = Literal["empty", "ready", "legacy_unversioned", "version_mismatch", "question_mismatch"]


def _not_special(key: str) -> str:
    # The reference file will also be consumed by JS; forbid property names that
    # can become traps for ordinary objects. These were never catalog IDs.
    if key in {"constructor", "prototype", "__proto__"}:
        raise ValueError("Niepoprawny identyfikator pytania.")
    return key


QuestionId = Annotated[str, Field(min_length=1, max_length=40,
                     pattern=r"^[a-z0-9][a-z0-9_-]*$"), AfterValidator(_not_special)]
BehaviorLevel = Annotated[int, Field(ge=0, le=3)]
SampleIndex = Annotated[int, Field(ge=0, le=2)]


class _Record(BoundedRecord):
    pass


class PortableAnswers(_Record):
    # Bounds are encoding-level, not a check against today's question set.
    # A retired question ID is legal in a detached draft. Missing != incorrect.
    behavior: dict[QuestionId, BehaviorLevel | None] = Field(default_factory=dict, max_length=MAX_DRAFT_KEYS)
    samples: dict[QuestionId, SampleIndex | None] = Field(default_factory=dict, max_length=MAX_DRAFT_KEYS)


class DraftAnswers(PortableAnswers):
    # New format requires both maps so a truncated draft cannot seem complete.
    behavior: dict[QuestionId, BehaviorLevel | None] = Field(max_length=MAX_DRAFT_KEYS)
    samples: dict[QuestionId, SampleIndex | None] = Field(max_length=MAX_DRAFT_KEYS)


class VersionedDraft(_Record):
    encoding: Literal["choice-index.v1"]
    bank_version: Revision
    method_version: Revision
    answers: DraftAnswers


class LocalDraft(VersionedDraft):
    saved_snapshot_id: AttemptId | None


class DetachedDraft(_Record):
    encoding: Literal["choice-index.v1"]
    bank_version: Revision | None
    method_version: Revision | None
    answers: DraftAnswers
    saved_snapshot_id: AttemptId | None

    @model_validator(mode="after")
    def complete_revision(self):
        if (self.bank_version is None) != (self.method_version is None):
            raise ValueError("Odłączony szkic ma obie wersje albo żadną.")
        return self


class PlanCore(_Record):
    profile: Profile
    entries: dict[TaskId, PlanEntry] = Field(max_length=len(BY_ID))
    samples: dict[TaskId, bool] = Field(max_length=len(BY_ID))

    @model_validator(mode="before")
    @classmethod
    def bounded_legacy_children(cls, value):
        # Profile and PlanEntry are existing schemas shared by the old API.
        # Apply their already-required sizes only in this new restore path.
        if isinstance(value, dict):
            profile = guard_shape(Profile, value.get("profile"))
            if isinstance(profile, dict):
                skills = profile.get("skills")
                if isinstance(skills, dict) and len(skills) > len(SKILLS):
                    raise ValueError("Niepoprawna liczba obszarów profilu.")
            entries = value.get("entries")
            if isinstance(entries, dict):
                if len(entries) > len(BY_ID):
                    raise ValueError("Przekroczono limit ćwiczeń.")
                for entry in entries.values():
                    guard_shape(PlanEntry, entry)
        return value

    @model_validator(mode="after")
    def tasks_exist(self):
        if (self.entries.keys() | self.samples.keys()) - BY_ID.keys():
            raise ValueError("Plan zawiera nieznane ćwiczenie.")
        return self


class _V3Core(PlanCore):
    version: Literal[3]

    @field_validator("version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Wersja musi być liczbą całkowitą.")
        return value


class RestoreV3Request(_V3Core):
    # Explicit null when no local active candidate. The client must omit old
    # drafts, detached drafts, UUIDs and history from this network projection.
    assessment_draft: VersionedDraft | None


class RestoreV3Response(RestoreV3Request):
    draft_status: Status


def classify_draft(draft: VersionedDraft | None) -> Status:
    """Check the versioned encoding and current IDs without computing a grade."""
    if draft is None:
        return "empty"
    if (draft.bank_version != BANK_VERSION or draft.method_version != METHOD_VERSION
            or not sealed_revision()):
        return "version_mismatch"
    # Do not let the normal model reinterpret unknown current IDs or silently
    # filter a subset. Its validation error alone says the whole draft is inert.
    try:
        AssessmentAnswers.model_validate(draft.answers.model_dump())
    except ValueError:
        return "question_mismatch"
    return "ready"


def restore_v3(request: RestoreV3Request) -> RestoreV3Response:
    """Return the same plan and a candidate only if its revision is current."""
    status = classify_draft(request.assessment_draft)
    core = request.model_dump(exclude={"assessment_draft"})
    return RestoreV3Response(
        **core, draft_status=status,
        assessment_draft=request.assessment_draft if status == "ready" else None,
    )


def _bounded_history(value):
    """Old history is local-only; keep its limits before per-field validation."""
    if not isinstance(value, dict):
        return value
    h = guard_shape(AttemptHistory, value.get("history"))
    if isinstance(h, dict) and isinstance(h.get("attempts"), list):
        for attempt in h["attempts"]:
            guard_shape(AttemptSnapshot, attempt)
            if isinstance(attempt, dict) and isinstance(attempt.get("skills"), list):
                for skill in attempt["skills"]:
                    guard_shape(SkillSnapshot, skill)
    return value


class LocalJournalV3(_V3Core):
    history: AttemptHistory
    assessment_draft: LocalDraft | None
    detached_drafts: list[DetachedDraft] = Field(max_length=MAX_DETACHED)

    @model_validator(mode="before")
    @classmethod
    def bounded_local_book(cls, value):
        return _bounded_history(value)

    @model_validator(mode="after")
    def consistent_active_pointer(self):
        expected = self.assessment_draft.saved_snapshot_id if self.assessment_draft is not None else None
        if self.history.active_attempt_id != expected:
            raise ValueError("Szkic i aktywny wpis historii nie są spójne.")
        # AttemptHistory independently validates that non-null pointer exists.
        # Detached pointers are never active merely because they match an ID.
        return self


class _LegacyLocalJournal(PlanCore):
    version: Literal[1, 2]
    assessment: PortableAnswers | None = None
    history: AttemptHistory | None = None

    @field_validator("version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Wersja musi być liczbą całkowitą.")
        return value

    @model_validator(mode="before")
    @classmethod
    def bounded_local_book(cls, value):
        return _bounded_history(value)

    @model_validator(mode="after")
    def old_format(self):
        if self.version == 2 and self.history is None:
            raise ValueError("Brak historii w pliku w wersji 2.")
        if self.version == 1 and "history" in self.model_fields_set:
            raise ValueError("Historia wymaga wersji 2.")
        return self


class LocalRestoreResult(_Record):
    journal: LocalJournalV3
    draft_status: LocalStatus
    snapshot_link_reset: bool


def upgrade_local_journal(data: object) -> LocalRestoreResult:
    """Validate + migrate in memory, before any client applies replacement state.

    Legacy v1/v2 raw choices have no revision even if the historical snapshot
    carries one, so keep them detached rather than guessing. Foreign/retired v3
    drafts move as a unit. Existing detached drafts are never reconsidered for
    activation, including after app rollback to their version. If the bounded
    archive has no room, fail the import atomically, retaining the original.
    """
    if not isinstance(data, dict) or type(data.get("version")) is not int:
        raise ValueError("Niepoprawny format pliku planu.")
    version = data['version']
    if version in (1, 2):
        old = _LegacyLocalJournal.model_validate(data)
        book = (old.history.model_copy(deep=True) if old.history is not None else
                AttemptHistory(version=1, attempts=[], active_attempt_id=None))
        old_pointer = book.active_attempt_id
        book.active_attempt_id = None
        detached = []
        if old.assessment is not None and (old.assessment.behavior or old.assessment.samples or old_pointer):
            # Empty maps with no pointer carry no raw data. Explicit null keys,
            # links and removed IDs do carry data and remain in the local file.
            detached.append(DetachedDraft(encoding=ENCODING, bank_version=None,
                method_version=None, answers=DraftAnswers.model_validate(old.assessment.model_dump()),
                saved_snapshot_id=old_pointer))
        j = LocalJournalV3(version=3, profile=old.profile, entries=old.entries,
                          samples=old.samples, history=book, assessment_draft=None,
                          detached_drafts=detached)
        return LocalRestoreResult(journal=j, draft_status="legacy_unversioned" if detached else "empty",
                                  snapshot_link_reset=old_pointer is not None)
    # Always validate the file in full; missing/half-version fields never imply
    # 'current'. Work on a copy so callers keep exactly their own original.
    j = LocalJournalV3.model_validate(deepcopy(data))
    status = classify_draft(j.assessment_draft)
    reset = False
    if j.assessment_draft is not None and status != "ready":
        if len(j.detached_drafts) >= MAX_DETACHED:
            raise ValueError("Brak miejsca na odłączenie szkicu; zachowaj oryginalny plik.")
        j.detached_drafts.append(DetachedDraft.model_validate(j.assessment_draft.model_dump()))
        j.assessment_draft = None
        reset = j.history.active_attempt_id is not None
        j.history.active_attempt_id = None
    elif j.assessment_draft is not None and j.history.active_attempt_id is not None:
        snapshot = next(item for item in j.history.attempts if item.attempt_id == j.history.active_attempt_id)
        # History reports are user-editable, not proof of authorship. Preserve
        # old snapshots but do not associate a new revision with an older one.
        if (snapshot.bank_version, snapshot.method_version) != (BANK_VERSION, METHOD_VERSION):
            j.assessment_draft.saved_snapshot_id = None
            j.history.active_attempt_id = None
            reset = True
    return LocalRestoreResult(journal=j, draft_status=status, snapshot_link_reset=reset)


def project_restore(journal: LocalJournalV3) -> RestoreV3Request:
    """Minimized network projection; never send inactive or local-only data."""
    draft = journal.assessment_draft
    if classify_draft(draft) != "ready":
        draft = None
    return RestoreV3Request(version=3, profile=journal.profile, entries=journal.entries,
                           samples=journal.samples, assessment_draft=(VersionedDraft.model_validate(
                               draft.model_dump(exclude={"saved_snapshot_id"})) if draft is not None else None))


def parse_local_journal(payload: bytes | str) -> LocalRestoreResult:
    """Reference local-file entry point with the same 512 KiB budget as import.

    This is not a network route. Duplicate object keys, non-JSON constants and
    corrupt/over-nested data cannot silently produce a replacement state.
    """
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    if type(payload) is not bytes or len(payload) > 512 * 1024:
        raise ValueError("Niepoprawny rozmiar pliku planu.")

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Powtarzające się pole pliku.")
            result[key] = value
        return result

    def no_constant(_):
        raise ValueError("Niepoprawna wartość liczbowa pliku.")

    try:
        data = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=no_constant)
    except (RecursionError, UnicodeError) as exc:
        raise ValueError("Niepoprawny plik planu.") from exc
    return upgrade_local_journal(data)
