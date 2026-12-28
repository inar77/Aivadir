"""Shared OpenAPI metadata for the public error and assessment response shapes.

The assessment response models are documentation-only. They describe examples
already returned by questionnaire/evaluate_assessment; the routes deliberately
keep response_model=None and return the original dictionaries unchanged.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Problem(BaseModel):
    detail: str


class InputIssue(BaseModel):
    loc: list[Literal["body", "query", "path", "header", "cookie", "request"]]
    type: Literal["validation_error"]
    msg: str


class InvalidInput(BaseModel):
    detail: list[InputIssue]


WRITE_ERRORS = {
    413: {"model": Problem, "description": "Treść żądania przekracza 512 KiB."},
    422: {"model": InvalidInput, "description": "Błędne dane. Odpowiedź nie powtarza przesłanych wartości ani nazw pól."},
}


class _DocShape(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AssessmentCapabilityDoc(_DocShape):
    label: str
    question: str
    behavior: str


class AssessmentSampleDoc(_DocShape):
    skill: str
    prompt: str
    columns: list[str]
    rows: list[list[str]]
    question: str
    choices: list[str] = Field(min_length=3, max_length=3)


class AssessmentQuestionnaireDoc(_DocShape):
    """Public bank and version metadata, without the answer key."""
    behavior_options: list[str] = Field(min_length=4, max_length=4)
    capabilities: dict[str, AssessmentCapabilityDoc]
    samples: dict[str, AssessmentSampleDoc]
    bank_version: str
    method_version: str


Count = Annotated[int, Field(ge=0)]
Coverage = Annotated[float, Field(ge=0, le=1)]
Support = Literal["supported", "partial", "review", "missing"]
Behavior = Annotated[int, Field(ge=0, le=3)]


class _AssessmentEvidenceDoc(_DocShape):
    id: str
    label: str
    total: Count
    attempted: Count
    correct: Count
    coverage: Coverage
    support: Support
    support_label: str


class AssessmentSkillDoc(_AssessmentEvidenceDoc):
    behavior: Behavior | None


class AssessmentRequirementDoc(_AssessmentEvidenceDoc):
    primary: bool


class AssessmentDutyDoc(_DocShape):
    id: str
    title: str
    area: str
    action: str
    minutes: Annotated[int, Field(gt=0)]
    onsite: bool
    confirmed: list[str]
    pending: list[str]
    primary_supported: bool
    interests: list[str]
    style: list[str]
    goal: bool
    trial: str
    success: str
    basis: Literal["sample", "practice", "explore"]
    reasons: list[str]
    requirements: list[AssessmentRequirementDoc]


class AssessmentReviewDoc(_DocShape):
    id: str
    skill: str
    question: str
    choice: str
    correct: bool
    explanation: str


class AssessmentReportDoc(_DocShape):
    """Own sample evidence and voluntary next exercises, not a personnel score."""
    skills: list[AssessmentSkillDoc]
    duties: list[AssessmentDutyDoc]
    review: list[AssessmentReviewDoc]
    attempted: Count
    total_samples: Count
    coverage: Coverage
    evidence_note: str
    bank_version: str
    method_version: str
