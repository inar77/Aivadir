"""Optional assessment revision pins for backward-compatible request handling.

Pinned index-coded answers must not reach scoring or today's ID validation if
originated from an earlier bank. A fixed revision conflict is distinct from a
malformed request. Legacy callers without either key keep their old contract.
"""
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from history import Revision
from bounded_record import guard_shape


class AssessmentRevisionConflict(Exception):
    """The submitted revision is no longer current; contains no user data."""


PIN_PATTERN = re.compile(r"[a-zA-Z0-9._-]{1,40}")


def guard_assessment_shape(value):
    """Use existing limits from sealed AssessmentAnswers without altering it."""
    from assessment import AssessmentAnswers
    return guard_shape(AssessmentAnswers, value)


def _guard_request(model, data):
    guard_shape(model, data)
    guard_assessment_shape(data.get("answers"))
    return data


class PinnedAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, json_schema_extra={
        "dependentRequired": {"bank_version": ["method_version"], "method_version": ["bank_version"]}
    })

    bank_version: Revision | SkipJsonSchema[None] = Field(default=None, exclude_if=lambda value: value is None,
        description="Numer banku z GET /api/assessment; pomiń oba numery wyłącznie w dawnym API.")
    method_version: Revision | SkipJsonSchema[None] = Field(default=None, exclude_if=lambda value: value is None,
        description="Numer metody z GET /api/assessment; nie numer osobnego raportu rozwoju.")

    @model_validator(mode="before")
    @classmethod
    def check_origin(cls, data):
        if not isinstance(data, dict):
            return data  # normal strict body validation will handle other shapes
        has_bank = 'bank_version' in data
        has_method = 'method_version' in data
        if not has_bank and not has_method:
            return _guard_request(cls, data)  # legacy: do not infer revisions
        if not has_bank or not has_method:
            raise ValueError("Podaj obie wersje albo żadną.")
        versions = (data['bank_version'], data['method_version'])
        if not all(type(value) is str and PIN_PATTERN.fullmatch(value) for value in versions):
            raise ValueError("Niepoprawna wersja banku lub metody.")

        # Lazy import avoids a cycle through AssessmentRequest and the sealed
        # source fingerprint. Check *before* AssessmentAnswers field validation,
        # so retired IDs produce 409 rather than today's question validation.
        from assessment import BANK_VERSION, METHOD_VERSION
        from journal_seal import sealed_revision
        if versions != (BANK_VERSION, METHOD_VERSION) or not sealed_revision():
            raise AssessmentRevisionConflict()
        return _guard_request(cls, data)
