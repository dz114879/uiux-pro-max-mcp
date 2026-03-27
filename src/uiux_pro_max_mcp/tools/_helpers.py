"""Shared helpers for translating service responses into MCP tool payloads."""

from __future__ import annotations

import json
from typing import Any

from ..models import JsonValue


def unwrap_service_response(response: dict[str, Any], *, tool_name: str) -> JsonValue:
    """Return the successful service payload or raise a user-facing tool error."""

    if response.get("ok"):
        return response.get("data")

    error = response.get("error") or {}
    error_code = str(error.get("code") or "tool_error")
    error_message = str(error.get("message") or "Unknown tool error.")
    error_details = error.get("details") or {}

    details_suffix = ""
    if error_details:
        details_suffix = f" Details: {json.dumps(error_details, ensure_ascii=False, sort_keys=True)}"

    raise ValueError(f"{tool_name} failed [{error_code}]: {error_message}{details_suffix}")
