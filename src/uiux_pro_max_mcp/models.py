"""Shared response models and JSON-friendly helpers used by services and tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypeAlias

JsonPrimitive: TypeAlias = str | int | float | bool | None
JsonValue: TypeAlias = JsonPrimitive | dict[str, "JsonValue"] | list["JsonValue"]
JsonDict: TypeAlias = dict[str, JsonValue]


@dataclass(slots=True)
class ErrorInfo:
    """Structured error payload that can be safely serialized to JSON."""

    code: str
    message: str
    details: JsonDict = field(default_factory=dict)
    retryable: bool = False

    def to_dict(self) -> JsonDict:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
            "retryable": self.retryable,
        }


@dataclass(slots=True)
class ServiceResponse:
    """Standard service-layer response envelope."""

    ok: bool
    data: JsonValue | None = None
    error: ErrorInfo | None = None

    def to_dict(self) -> JsonDict:
        return {
            "ok": self.ok,
            "data": self.data,
            "error": self.error.to_dict() if self.error else None,
        }


def success_response(data: JsonValue) -> JsonDict:
    """Build a success response with the standard envelope."""

    return ServiceResponse(ok=True, data=data, error=None).to_dict()


def failure_response(error: ErrorInfo) -> JsonDict:
    """Build a failure response with the standard envelope."""

    return ServiceResponse(ok=False, data=None, error=error).to_dict()
