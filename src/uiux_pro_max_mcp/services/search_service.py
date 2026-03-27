"""Search-oriented service wrappers for UI/UX knowledge and stack guidance."""

from __future__ import annotations

from pathlib import Path

from ..catalog import AVAILABLE_DOMAINS, AVAILABLE_STACKS, DOMAIN_CONFIG, get_domain_file, get_stack_file
from ..config import DATA_DIR
from ..engine.core import MAX_RESULTS, get_search_cache_stats, preload_search_indices, search, search_stack
from ..models import JsonDict, success_response
from ..utils.errors import (
    DataFileNotFoundError,
    UnsupportedDomainError,
    UnsupportedStackError,
    ValidationError,
    to_error_response,
)
from ..utils.paths import to_portable_path


class SearchService:
    """Stable, validation-first wrapper over the raw search engine."""

    def __init__(self, data_dir: Path | None = None, default_max_results: int = MAX_RESULTS) -> None:
        self.data_dir = data_dir or DATA_DIR
        self.default_max_results = default_max_results

    @property
    def available_domains(self) -> list[str]:
        return list(AVAILABLE_DOMAINS)

    @property
    def available_stacks(self) -> list[str]:
        return list(AVAILABLE_STACKS)

    def search_knowledge(
        self,
        query: str,
        domain: str | None = None,
        max_results: int | None = None,
    ) -> JsonDict:
        try:
            normalized_query = self._validate_query(query)
            requested_domain = self._validate_domain(domain) if domain is not None else None
            resolved_max_results = self._validate_max_results(max_results)

            if requested_domain is not None:
                self._ensure_data_file(get_domain_file(requested_domain, self.data_dir), context={"domain": requested_domain})

            result = search(normalized_query, requested_domain, resolved_max_results, data_dir=self.data_dir)
            if "error" in result:
                raise DataFileNotFoundError(
                    result["error"],
                    details={
                        "domain": result.get("domain"),
                        "file": result.get("file", ""),
                    },
                )

            file_path = self.data_dir / result["file"]
            return success_response(
                {
                    "kind": "knowledge_search",
                    "query": normalized_query,
                    "requested_domain": requested_domain,
                    "domain": result["domain"],
                    "max_results": resolved_max_results,
                    "count": result["count"],
                    "results": result["results"],
                    "source": {
                        "file": result["file"],
                        "path": to_portable_path(file_path),
                    },
                    "diagnostics": result.get("diagnostics", {}),
                }
            )
        except Exception as error:
            return to_error_response(error)

    def search_stack_guidelines(self, query: str, stack: str, max_results: int | None = None) -> JsonDict:
        try:
            normalized_query = self._validate_query(query)
            normalized_stack = self._validate_stack(stack)
            resolved_max_results = self._validate_max_results(max_results)

            stack_file = get_stack_file(normalized_stack, self.data_dir)
            self._ensure_data_file(stack_file, context={"stack": normalized_stack})

            result = search_stack(normalized_query, normalized_stack, resolved_max_results, data_dir=self.data_dir)
            if "error" in result:
                raise DataFileNotFoundError(
                    result["error"],
                    details={
                        "stack": normalized_stack,
                        "file": result.get("file", ""),
                    },
                )

            file_path = self.data_dir / result["file"]
            return success_response(
                {
                    "kind": "stack_guideline_search",
                    "domain": result["domain"],
                    "stack": result["stack"],
                    "query": normalized_query,
                    "max_results": resolved_max_results,
                    "count": result["count"],
                    "results": result["results"],
                    "source": {
                        "file": result["file"],
                        "path": to_portable_path(file_path),
                    },
                    "diagnostics": result.get("diagnostics", {}),
                }
            )
        except Exception as error:
            return to_error_response(error)

    def preload_indexes(self, *, include_stacks: bool = True, force_reload: bool = False) -> JsonDict:
        try:
            payload = self.preload_indexes_raw(include_stacks=include_stacks, force_reload=force_reload)
            return success_response(payload)
        except Exception as error:
            return to_error_response(error)

    def preload_indexes_raw(self, *, include_stacks: bool = True, force_reload: bool = False) -> JsonDict:
        normalized_include_stacks = self._validate_boolean(include_stacks, field_name="include_stacks")
        normalized_force_reload = self._validate_boolean(force_reload, field_name="force_reload")
        return preload_search_indices(
            include_stacks=normalized_include_stacks, force_reload=normalized_force_reload, data_dir=self.data_dir
        )

    def get_cache_stats(self) -> JsonDict:
        try:
            return success_response(self.get_cache_stats_raw())
        except Exception as error:
            return to_error_response(error)

    def get_cache_stats_raw(self) -> JsonDict:
        return get_search_cache_stats()

    def _validate_query(self, query: str) -> str:
        normalized_query = str(query or "").strip()
        if not normalized_query:
            raise ValidationError("query must be a non-empty string.", details={"field": "query"})
        return normalized_query

    def _validate_domain(self, domain: str | None) -> str:
        normalized_domain = str(domain or "").strip().lower()
        if not normalized_domain:
            raise ValidationError("domain must be a non-empty string when provided.", details={"field": "domain"})
        if normalized_domain not in DOMAIN_CONFIG:
            raise UnsupportedDomainError(
                details={
                    "domain": normalized_domain,
                    "available_domains": self.available_domains,
                }
            )
        return normalized_domain

    def _validate_stack(self, stack: str) -> str:
        normalized_stack = str(stack or "").strip().lower()
        if not normalized_stack:
            raise ValidationError("stack must be a non-empty string.", details={"field": "stack"})
        if normalized_stack not in AVAILABLE_STACKS:
            raise UnsupportedStackError(
                details={
                    "stack": normalized_stack,
                    "available_stacks": self.available_stacks,
                }
            )
        return normalized_stack

    def _validate_max_results(self, max_results: int | None) -> int:
        if max_results is None:
            return self.default_max_results
        if not isinstance(max_results, int) or max_results <= 0:
            raise ValidationError(
                "max_results must be a positive integer.",
                details={"field": "max_results", "value": max_results},
            )
        return max_results

    def _validate_boolean(self, value: bool, *, field_name: str) -> bool:
        if not isinstance(value, bool):
            raise ValidationError(
                f"{field_name} must be a boolean.",
                details={"field": field_name, "value": str(value)},
            )
        return value

    def _ensure_data_file(self, filepath: Path, *, context: JsonDict) -> None:
        if not filepath.exists():
            raise DataFileNotFoundError(
                details={
                    **context,
                    "path": to_portable_path(filepath),
                }
            )
