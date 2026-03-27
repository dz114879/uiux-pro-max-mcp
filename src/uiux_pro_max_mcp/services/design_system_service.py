"""Service wrappers for generating structured and rendered design-system output."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from ..catalog import DOMAIN_CONFIG
from ..config import DATA_DIR, DEFAULT_OUTPUT_FORMAT
from ..engine.design_system import DesignSystemGenerator, REASONING_FILE, SEARCH_CONFIG
from ..models import JsonDict, success_response
from ..utils.errors import DataFileNotFoundError, ValidationError, to_error_response
from ..utils.formatting import normalize_design_system, render_design_system
from ..utils.paths import to_portable_path


class DesignSystemService:
    """High-level design-system generation service with stable output envelopes."""

    def __init__(self, generator: DesignSystemGenerator | None = None, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or DATA_DIR
        self.generator = generator or DesignSystemGenerator(data_dir=self.data_dir)
        self._generator_initialized_at = self._utcnow_iso()
        self._warmup_completed_at: str | None = None
        self._warmup_duration_ms = 0.0
        self._generation_count = 0
        self._last_generation_at: str | None = None
        self._last_generation_duration_ms = 0.0

    def build_design_system(self, query: str, project_name: str | None = None) -> JsonDict:
        normalized_query = self._validate_query(query)
        normalized_project_name = self._normalize_project_name(project_name)
        self._ensure_required_data_files()

        generation_started_at = perf_counter()
        raw_design_system = self.generator.generate(normalized_query, normalized_project_name)
        if not isinstance(raw_design_system, dict):
            raise ValidationError("Design system generator returned an invalid payload.")

        normalized_design_system = normalize_design_system(raw_design_system, query=normalized_query)
        self._generation_count += 1
        self._last_generation_at = self._utcnow_iso()
        self._last_generation_duration_ms = round((perf_counter() - generation_started_at) * 1000, 3)
        return normalized_design_system

    def generate(
        self,
        query: str,
        project_name: str | None = None,
        output_format: str = DEFAULT_OUTPUT_FORMAT,
    ) -> JsonDict:
        try:
            normalized_query = self._validate_query(query)
            normalized_project_name = self._normalize_project_name(project_name)
            normalized_output_format = self._normalize_output_format(output_format)

            design_system = self.build_design_system(normalized_query, normalized_project_name)
            rendered_output = render_design_system(design_system, normalized_output_format)

            payload = dict(design_system)
            payload.update(
                {
                    "query": normalized_query,
                    "output_format": normalized_output_format,
                    "rendered": rendered_output,
                    "diagnostics": {
                        "generation_count": self._generation_count,
                        "last_generation_at": self._last_generation_at,
                        "last_generation_duration_ms": self._last_generation_duration_ms,
                    },
                }
            )
            return success_response(payload)
        except Exception as error:
            return to_error_response(error)

    def warmup(self, *, force_reload: bool = False) -> JsonDict:
        try:
            payload = self.warmup_raw(force_reload=force_reload)
            return success_response(payload)
        except Exception as error:
            return to_error_response(error)

    def warmup_raw(self, *, force_reload: bool = False) -> JsonDict:
        normalized_force_reload = self._validate_boolean(force_reload, field_name="force_reload")
        warmup_started_at = perf_counter()

        if normalized_force_reload:
            self.generator = DesignSystemGenerator(data_dir=self.data_dir)
            self._generator_initialized_at = self._utcnow_iso()

        self._ensure_required_data_files()
        reasoning_rule_count = len(self._get_reasoning_data())
        self._warmup_completed_at = self._utcnow_iso()
        self._warmup_duration_ms = round((perf_counter() - warmup_started_at) * 1000, 3)
        return {
            "status": "success",
            "force_reload": normalized_force_reload,
            "reasoning_rule_count": reasoning_rule_count,
            "warmup_completed_at": self._warmup_completed_at,
            "warmup_duration_ms": self._warmup_duration_ms,
            "generator_initialized_at": self._generator_initialized_at,
        }

    def get_runtime_state(self) -> JsonDict:
        return {
            "generator_initialized_at": self._generator_initialized_at,
            "warmup_completed_at": self._warmup_completed_at,
            "warmup_duration_ms": self._warmup_duration_ms,
            "reasoning_rule_count": len(self._get_reasoning_data()),
            "generation_count": self._generation_count,
            "last_generation_at": self._last_generation_at,
            "last_generation_duration_ms": self._last_generation_duration_ms,
            "search_domains": sorted(SEARCH_CONFIG.keys()),
        }

    def _ensure_required_data_files(self) -> None:
        for domain in SEARCH_CONFIG:
            filepath = self.data_dir / DOMAIN_CONFIG[domain]["file"]
            if not filepath.exists():
                raise DataFileNotFoundError(
                    details={
                        "domain": domain,
                        "path": to_portable_path(filepath),
                    }
                )

        reasoning_path = self.data_dir / REASONING_FILE
        if not reasoning_path.exists():
            raise DataFileNotFoundError(details={"path": to_portable_path(reasoning_path)})

    def _validate_query(self, query: str) -> str:
        normalized_query = str(query or "").strip()
        if not normalized_query:
            raise ValidationError("query must be a non-empty string.", details={"field": "query"})
        return normalized_query

    def _normalize_project_name(self, project_name: str | None) -> str | None:
        if project_name is None:
            return None
        normalized_project_name = str(project_name).strip()
        return normalized_project_name or None

    def _normalize_output_format(self, output_format: str) -> str:
        normalized_output_format = str(output_format or "").strip().lower() or DEFAULT_OUTPUT_FORMAT
        return normalized_output_format

    def _validate_boolean(self, value: bool, *, field_name: str) -> bool:
        if not isinstance(value, bool):
            raise ValidationError(
                f"{field_name} must be a boolean.",
                details={"field": field_name, "value": str(value)},
            )
        return value

    def _get_reasoning_data(self) -> list[dict[str, Any]]:
        reasoning_data = getattr(self.generator, "reasoning_data", None)
        return list(reasoning_data) if isinstance(reasoning_data, list) else []

    def _utcnow_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()
