"""Portable personal task board and transparent suggestions for self-directed study.

A custom board describes learning tasks chosen by one user, not people or jobs.
The server does not store it, choose a task for the user or modify its statuses.
Short fictional practice answers never establish suitability for a real role.
"""
from fractions import Fraction
from typing import Annotated, Literal
from unicodedata import category as unicode_category

from pydantic import Discriminator, Tag, Field, field_validator, model_validator
from bounded_record import BoundedRecord

from assessment import AssessmentAnswers, Evidence, collect_evidence
from revision_pin import PinnedAssessmentRequest
from assessment_catalog import CAPABILITIES
from catalog import TOPICS
from engine import Profile

CUSTOM_VERSION = 1
CUSTOM_METHOD = "custom.v1"
MAX_CUSTOM_TASKS = 40
SkillId = Literal["diagnosis", "precision", "planning", "handover", "systems"]
Sector = Literal["all", "industry", "energy", "support"]
TopicId = Literal["robots", "energy", "quality", "supply", "teaching", "data"]
TaskStatus = Literal["available", "planned", "done"]
Category = Literal["strength", "develop", "explore"]
Support = Literal["supported", "partial", "review", "missing"]
# Canonical lower-case UUID4 strings; no parsed UUID or automatic coercion.
TaskId = Annotated[str, Field(
    min_length=36, max_length=36,
    pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
)]
SECTOR_BLOCKER = "Inny obszar pracy"
TIME_BLOCKER = "Za mało dostępnego czasu"
SITE_BLOCKER = "Wymaga pracy na miejscu"
CATEGORY_ORDER = {"strength": 0, "develop": 1, "explore": 2}


class _Record(BoundedRecord):
    pass


def _distinct_requirements(required, topics):
    if len(set(required)) != len(required):
        raise ValueError("Wymagane obszary nie mogą się powtarzać.")
    if len(set(topics)) != len(topics):
        raise ValueError("Zainteresowania nie mogą się powtarzać.")


class CustomTask(_Record):
    id: TaskId
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=300)
    success: str = Field(min_length=1, max_length=200)
    skill_id: SkillId
    secondary_skill_ids: list[SkillId] = Field(max_length=2)
    sector: Sector
    minutes: int = Field(ge=1, le=480)
    onsite: bool
    topics: list[TopicId] = Field(max_length=len(TOPICS))
    status: TaskStatus

    @field_validator("title", "description", "success")
    @classmethod
    def printable(cls, text: str) -> str:
        # Keep the original text verbatim for local export/restore, but reject
        # empty-looking strings, controls, invisible format characters, and
        # Unicode line/paragraph separators. The form accepts single-line text.
        if not text.strip() or any(
            unicode_category(char).startswith("C") or unicode_category(char) in {"Zl", "Zp"}
            for char in text
        ):
            raise ValueError("Tekst wymaga widocznych znaków i nie może zawierać znaków kontrolnych.")
        return text

    @model_validator(mode="after")
    def check_members(self):
        _distinct_requirements((self.skill_id, *self.secondary_skill_ids), self.topics)
        return self


class CustomBoard(_Record):
    version: Literal[1]
    tasks: list[CustomTask] = Field(max_length=MAX_CUSTOM_TASKS)

    @field_validator("version", mode="before")
    @classmethod
    def strict_version(cls, value):
        # Literal[1] by itself also accepts True and 1.0.
        if type(value) is not int:
            raise ValueError("Wersja tablicy musi być liczbą całkowitą.")
        return value

    @model_validator(mode="after")
    def check_ids(self):
        if len({task.id for task in self.tasks}) != len(self.tasks):
            raise ValueError("Zadania wymagają unikalnych identyfikatorów.")
        return self


class CustomTaskRequirements(_Record):
    """Only inputs used by the matcher; free-form text is not part of this contract."""
    id: TaskId
    skill_id: SkillId
    secondary_skill_ids: list[SkillId] = Field(max_length=2)
    sector: Sector
    minutes: int = Field(ge=1, le=480)
    onsite: bool
    topics: list[TopicId] = Field(max_length=len(TOPICS))
    status: TaskStatus

    @model_validator(mode="after")
    def check_members(self):
        _distinct_requirements((self.skill_id, *self.secondary_skill_ids), self.topics)
        return self


class CustomRequirementsBoard(_Record):
    version: Literal["custom.requirements.v1"]
    tasks: list[CustomTaskRequirements] = Field(max_length=MAX_CUSTOM_TASKS)

    @model_validator(mode="after")
    def check_ids(self):
        if len({t.id for t in self.tasks}) != len(self.tasks):
            raise ValueError("Zadania wymagają unikalnych identyfikatorów.")
        return self


def _match_contract(value):
    # Pick exactly one bounded schema; never try every branch on a long list.
    version = value.get("version") if isinstance(value, dict) else getattr(value, "version", None)
    if type(version) is int and version == 1:
        return "legacy"
    if version == "custom.requirements.v1":
        return "requirements"
    return None


MatchBoard = Annotated[
    Annotated[CustomBoard, Tag("legacy")] | Annotated[CustomRequirementsBoard, Tag("requirements")],
    Discriminator(_match_contract),
]
MatchTask = CustomTask | CustomTaskRequirements


class CustomMatchRequest(PinnedAssessmentRequest):
    profile: Profile
    answers: AssessmentAnswers
    board: MatchBoard


class CustomSkillEvidence(_Record):
    id: SkillId
    label: str
    correct: int = Field(ge=0)
    attempted: int = Field(ge=0)
    total: int = Field(ge=0)
    support: Support


class CustomTaskMatch(_Record):
    id: TaskId
    eligible: bool
    blockers: list[str] = Field(max_length=3)
    category: Category
    reason: str
    preferences: list[str]
    skills: list[CustomSkillEvidence] = Field(min_length=1, max_length=3)
    status: TaskStatus


class CustomMatchReport(_Record):
    version: Literal["custom.v1"]
    matches: list[CustomTaskMatch] = Field(max_length=MAX_CUSTOM_TASKS)
    note: str


def _blockers(profile: Profile, task: MatchTask) -> list[str]:
    reasons = []
    if profile.sector != "all" and task.sector not in ("all", profile.sector):
        reasons.append(SECTOR_BLOCKER)
    if task.minutes > profile.minutes:
        reasons.append(TIME_BLOCKER)
    if task.onsite and not profile.onsite:
        reasons.append(SITE_BLOCKER)
    return reasons


def _category(rows: list[CustomSkillEvidence]) -> Category:
    # One fully observed primary is insufficient if any secondary remains
    # uncertain. Zero answers in all required areas is exploration, not failure.
    if all(row.support == "supported" for row in rows):
        return "strength"
    return "develop" if any(row.attempted for row in rows) else "explore"


def _evidence_reason(category: Category, rows: list[CustomSkillEvidence]) -> str:
    if category == "strength":
        note = ("Wszystkie krótkie próby z wymaganych obszarów rozwiązano poprawnie. "
                "Możesz wykorzystać te obserwacje w zadaniu rozwojowym.")
    elif category == "develop":
        note = ("Są odpowiedzi w wymaganych obszarach, ale brak kompletu trafnych prób we wszystkich. "
                "Warto ćwiczyć i uzupełnić brakujące obserwacje.")
    else:
        note = "Żaden wymagany obszar nie został jeszcze sprawdzony. To propozycja do eksploracji, nie potwierdzenie dopasowania."
    details = "; ".join(
        f"{row.label}: {row.correct} poprawnych / {row.attempted} rozwiązanych z {row.total} dostępnych"
        for row in rows
    )
    return f"{note} {details}."


def _observations(task: MatchTask, evidence: dict[str, Evidence]) -> list[CustomSkillEvidence]:
    required = (task.skill_id, *task.secondary_skill_ids)
    return [CustomSkillEvidence(
        id=key, label=CAPABILITIES[key].label,
        correct=evidence[key].correct, attempted=evidence[key].attempted,
        total=evidence[key].total, support=evidence[key].support,
    ) for key in required]


def _preferences(profile: Profile, task: MatchTask, evidence: dict[str, Evidence],
                 category: Category) -> tuple[list[str], Fraction, Fraction]:
    # Only explicit shared topics. The custom task has no goal/style fields,
    # and its five domains are not the profile's six self-description fields;
    # do not invent mappings between them.
    topics = [TOPICS[key] for key in task.topics if key in profile.topics]
    preferences = ["Wybrane zainteresowania: " + ", ".join(topics)] if topics else []
    overlap = Fraction(len(topics), len(task.topics)) if task.topics else Fraction(0)
    self_description = Fraction(0)
    if category == "explore":
        keys = (task.skill_id, *task.secondary_skill_ids)
        independent = [CAPABILITIES[key].label for key in keys if evidence[key].behavior in (2, 3)]
        needs_help = [CAPABILITIES[key].label for key in keys if evidence[key].behavior in (0, 1)]
        if independent:
            preferences.append("Samoopis (nie wynik próby) — deklarowana samodzielność: " + ", ".join(independent))
        if needs_help:
            preferences.append("Samoopis (nie wynik próby) — deklarowana potrzeba wsparcia: " + ", ".join(needs_help))
        self_description = Fraction(len(independent), len(keys))
    return preferences, overlap, self_description


def match_custom_tasks(request: CustomMatchRequest) -> dict:
    """Describe every custom task without ranking or making decisions about people.

    Sort by constraints, strength/develop/explore, then completeness of the
    required skill evidence and correct fraction of the available bank. Shared
    interests and (only for unexplored tasks) explicit independent self-report
    break ties. Use insertion order for otherwise equivalent options.
    """
    evidence = collect_evidence(request.answers)
    ranked = []
    for index, task in enumerate(request.board.tasks):
        rows = _observations(task, evidence)
        category = _category(rows)
        blockers = _blockers(request.profile, task)
        preferences, topic_overlap, declaration = _preferences(request.profile, task, evidence, category)
        supported_fraction = Fraction(sum(row.support == "supported" for row in rows), len(rows))
        bank_size = sum(row.total for row in rows)
        correct_fraction = Fraction(sum(row.correct for row in rows), bank_size) if bank_size else Fraction(0)
        rank = (
            bool(blockers), CATEGORY_ORDER[category],
            -supported_fraction, -correct_fraction, -topic_overlap, -declaration, index,
        )
        ranked.append((rank, CustomTaskMatch(
            id=task.id, eligible=not blockers, blockers=blockers, category=category,
            reason=_evidence_reason(category, rows), preferences=preferences, skills=rows,
            status=task.status,
        )))

    note = ("Najpierw zadania mieszczące się w wybranych ograniczeniach, następnie komplet trafnych prób, "
            "zadania do dalszego rozwijania i do eksploracji. W obrębie grupy kolejność wynika z odpowiedzi "
            "we wszystkich wymaganych obszarach; zainteresowania i samoopis (tylko w eksploracji) rozstrzygają remisy. "
            "Dostępność dotyczy obszaru pracy, czasu i trybu, a nie kwalifikacji. "
            "Status i wybór zadania należą do Ciebie. Krótkie fikcyjne próby nie mierzą osobowości ani przydatności do pracy.")
    return CustomMatchReport(
        version=CUSTOM_METHOD,
        matches=[row for _, row in sorted(ranked, key=lambda pair: pair[0])],
        note=note,
    ).model_dump()
