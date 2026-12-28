"""Reject already-invalid oversized shapes before building thousands of errors.

The ASGI byte cap bounds the JSON body, not the number of validation errors a
compact object can trigger. New, closed schemas use this guard *before* normal
Pydantic validation. It only rejects shapes already forbidden by extra='forbid'
and declared collection maxima; it is not a replacement for validation.
"""
from pydantic import BaseModel, ConfigDict, model_validator


def guard_shape(model: type[BaseModel], value):
    """Fast size checks for one closed record and its explicitly bounded fields."""
    if not isinstance(value, dict):
        return value  # the normal validator handles incorrect types
    if len(value) > len(model.model_fields):
        # Even if all declared fields were present, at least one is foreign.
        raise ValueError("Niepoprawna liczba pól.")
    for key, field in model.model_fields.items():
        item = value.get(key)
        if isinstance(item, (dict, list, tuple)):
            for constraint in field.metadata:
                maximum = getattr(constraint, 'max_length', None)
                if isinstance(maximum, int) and len(item) > maximum:
                    raise ValueError("Przekroczono limit elementów.")
    return value


class BoundedRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @model_validator(mode="before")
    @classmethod
    def bounded_shape(cls, data):
        return guard_shape(cls, data)
