"""Service wrapper for persisting generated design-system files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import DEFAULT_TEXT_ENCODING
from ..engine.design_system import format_master_md, format_page_override_md
from ..models import JsonDict, success_response
from ..utils.errors import FileConflictError, PathValidationError, PersistenceError, ValidationError, to_error_response
from ..utils.paths import (
    coerce_path,
    resolve_within_workspace,
    resolve_workspace_root,
    slugify_path_segment,
    to_portable_path,
    to_relative_workspace_path,
)
from .design_system_service import DesignSystemService


class PersistenceService:
    """Encapsulates design-system file generation and write operations."""

    def __init__(
        self,
        design_system_service: DesignSystemService | None = None,
        *,
        workspace_root: str | Path | None = None,
    ) -> None:
        self.design_system_service = design_system_service or DesignSystemService()
        self.workspace_root = resolve_workspace_root(workspace_root)

    def persist(
        self,
        design_system: dict[str, Any],
        page: str | None = None,
        output_dir: str | Path | None = None,
        page_query: str | None = None,
        overwrite: bool = False,
        workspace_root: str | Path | None = None,
    ) -> JsonDict:
        try:
            payload = self._persist(
                design_system,
                page=page,
                output_dir=output_dir,
                page_query=page_query,
                overwrite=overwrite,
                workspace_root=workspace_root,
            )
            return success_response(payload)
        except Exception as error:
            return to_error_response(error)

    def generate_and_persist(
        self,
        query: str,
        project_name: str | None = None,
        page: str | None = None,
        output_dir: str | Path | None = None,
        overwrite: bool = False,
        workspace_root: str | Path | None = None,
    ) -> JsonDict:
        try:
            design_system = self.design_system_service.build_design_system(query, project_name)
            persistence_payload = self._persist(
                design_system,
                page=page,
                output_dir=output_dir,
                page_query=query,
                overwrite=overwrite,
                workspace_root=workspace_root,
            )
            persistence_payload["design_system"] = design_system
            return success_response(persistence_payload)
        except Exception as error:
            return to_error_response(error)

    def _persist(
        self,
        design_system: dict[str, Any],
        *,
        page: str | None = None,
        output_dir: str | Path | None = None,
        page_query: str | None = None,
        overwrite: bool = False,
        workspace_root: str | Path | None = None,
    ) -> JsonDict:
        if not isinstance(design_system, dict) or not design_system:
            raise ValidationError(
                "design_system must be a non-empty dictionary.",
                details={"field": "design_system"},
            )

        resolved_workspace_root = self._resolve_workspace_root(workspace_root)
        normalized_page = self._normalize_optional_string(page, field_name="page")
        normalized_page_query = self._normalize_optional_string(page_query, field_name="page_query")
        normalized_output_dir = self._normalize_output_dir(output_dir, workspace_root=resolved_workspace_root)
        normalized_overwrite = self._normalize_overwrite(overwrite)

        project_name = self._normalize_optional_string(
            design_system.get("project_name"),
            field_name="design_system.project_name",
        )
        if not project_name:
            raise ValidationError(
                "design_system.project_name must be a non-empty string.",
                details={"field": "design_system.project_name"},
            )

        project_slug = slugify_path_segment(project_name, default="design-system")
        page_slug = slugify_path_segment(normalized_page, default="page") if normalized_page else None

        design_system_dir = resolve_within_workspace(
            normalized_output_dir / "design-system" / project_slug,
            workspace_root=resolved_workspace_root,
        )
        pages_dir = design_system_dir / "pages"
        master_file = design_system_dir / "MASTER.md"

        file_contents: dict[Path, str] = {
            master_file: format_master_md(design_system),
        }
        if normalized_page and page_slug:
            file_contents[pages_dir / f"{page_slug}.md"] = format_page_override_md(
                design_system,
                normalized_page,
                normalized_page_query,
                data_dir=self.design_system_service.data_dir,
            )

        existing_files = [path for path in file_contents if path.exists()]
        if existing_files and not normalized_overwrite:
            raise FileConflictError(
                "Refusing to overwrite existing files while overwrite=false.",
                details={
                    "overwrite": normalized_overwrite,
                    "existing_files": [
                        to_relative_workspace_path(path, workspace_root=resolved_workspace_root)
                        for path in existing_files
                    ],
                },
            )

        created_directories: list[str] = []
        if not design_system_dir.exists():
            created_directories.append(
                to_relative_workspace_path(design_system_dir, workspace_root=resolved_workspace_root)
            )
        if normalized_page and not pages_dir.exists():
            created_directories.append(
                to_relative_workspace_path(pages_dir, workspace_root=resolved_workspace_root)
            )

        try:
            design_system_dir.mkdir(parents=True, exist_ok=True)
            if normalized_page:
                pages_dir.mkdir(parents=True, exist_ok=True)

            overwritten_files: list[str] = []
            created_files: list[str] = []
            for filepath, content in file_contents.items():
                if filepath.exists():
                    overwritten_files.append(
                        to_relative_workspace_path(filepath, workspace_root=resolved_workspace_root)
                    )
                with open(filepath, "w", encoding=DEFAULT_TEXT_ENCODING, newline="\n") as file_handle:
                    file_handle.write(content)
                created_files.append(
                    to_relative_workspace_path(filepath, workspace_root=resolved_workspace_root)
                )
        except OSError as error:
            raise PersistenceError(
                details={
                    "workspace_root": to_portable_path(resolved_workspace_root),
                    "output_dir": to_relative_workspace_path(normalized_output_dir, workspace_root=resolved_workspace_root),
                    "reason": str(error),
                }
            ) from error

        return {
            "status": "success",
            "design_system_dir": to_relative_workspace_path(
                design_system_dir,
                workspace_root=resolved_workspace_root,
            ),
            "created_files": created_files,
            "overwritten_files": overwritten_files,
            "created_directories": created_directories,
            "page": normalized_page,
            "overwrite": normalized_overwrite,
            "output_dir": to_relative_workspace_path(
                normalized_output_dir,
                workspace_root=resolved_workspace_root,
            ),
            "workspace_root": to_portable_path(resolved_workspace_root),
        }

    def _resolve_workspace_root(self, workspace_root: str | Path | None) -> Path:
        return resolve_workspace_root(workspace_root or self.workspace_root)

    def _normalize_output_dir(self, output_dir: str | Path | None, *, workspace_root: Path) -> Path:
        if output_dir is None:
            return workspace_root

        if not isinstance(output_dir, (str, Path)):
            raise PathValidationError(
                "output_dir must be a string or pathlib.Path.",
                details={"field": "output_dir", "value": str(output_dir)},
            )

        normalized_output_dir = str(output_dir).strip()
        if not normalized_output_dir:
            return workspace_root

        try:
            candidate = coerce_path(normalized_output_dir)
        except (TypeError, ValueError) as error:
            raise PathValidationError(
                details={
                    "field": "output_dir",
                    "value": normalized_output_dir,
                }
            ) from error

        return resolve_within_workspace(candidate, workspace_root=workspace_root)

    def _normalize_optional_string(self, value: Any, *, field_name: str) -> str | None:
        if value is None:
            return None
        normalized_value = str(value).strip()
        if not normalized_value:
            return None
        if any(char in normalized_value for char in ("\x00", "\r")):
            raise ValidationError(
                f"{field_name} contains unsupported control characters.",
                details={"field": field_name},
            )
        return normalized_value

    def _normalize_overwrite(self, overwrite: bool) -> bool:
        if not isinstance(overwrite, bool):
            raise ValidationError(
                "overwrite must be a boolean.",
                details={"field": "overwrite", "value": str(overwrite)},
            )
        return overwrite
