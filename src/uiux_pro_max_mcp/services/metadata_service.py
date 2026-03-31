"""Metadata discovery, runtime diagnostics, and quick-reference service."""

from __future__ import annotations

import csv
import json
import platform
from datetime import datetime, timezone
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from .. import __version__
from ..catalog import (
    AVAILABLE_DOMAINS,
    AVAILABLE_STACKS,
    CATALOG_MANIFEST_FILE,
    get_catalog_source_of_truth,
    get_domain_file,
    get_stack_file,
    get_template_file,
    iter_template_specs,
    load_catalog_manifest,
)
from ..config import (
    DATA_DIR,
    DEFAULT_SERVER_NAME,
    LOG_LEVEL_ENV_VAR,
    PACKAGE_ROOT,
    PRELOAD_CACHE_ENV_VAR,
    SUPPORTED_OUTPUT_FORMATS,
    WORKSPACE_ROOT_ENV_VAR,
)
from ..engine.design_system import REASONING_FILE
from ..models import JsonDict, success_response
from ..utils.errors import ValidationError, to_error_response
from ..utils.paths import resolve_workspace_root, to_portable_path

if TYPE_CHECKING:  # pragma: no cover - typing only
    from .design_system_service import DesignSystemService
    from .search_service import SearchService

_BASE_RESOURCE_DESCRIPTORS = [
    {
        "uri": "uiux://quick-reference",
        "name": "uiux_quick_reference",
        "mime_type": "text/markdown",
        "description": "Quick reference for supported tools, resources, domains, stacks, output formats, and safety rules.",
    },
    {
        "uri": "uiux://diagnostics",
        "name": "uiux_diagnostics",
        "mime_type": "text/markdown",
        "description": "Live runtime diagnostics including cache state, warmup status, and environment info.",
    },
]

TOOL_DESCRIPTORS = [
    {
        "name": "search_uiux_knowledge",
        "category": "read",
        "description": "Search the UI/UX knowledge base across supported domains.",
    },
    {
        "name": "search_stack_guidelines",
        "category": "read",
        "description": "Search stack-specific UI/UX implementation guidance across web, native, and mobile stacks.",
    },
    {
        "name": "generate_design_system",
        "category": "read",
        "description": "Generate a structured design-system recommendation.",
    },
    {
        "name": "write_design_system_files",
        "category": "write",
        "description": "Generate and persist design-system markdown files inside the workspace.",
    },
    {
        "name": "get_uiux_metadata",
        "category": "read",
        "description": "Return capability discovery metadata.",
    },
    {
        "name": "get_uiux_diagnostics",
        "category": "read",
        "description": "Return runtime diagnostics, cache state, and warmup information.",
    },
    {
        "name": "refresh_uiux_cache",
        "category": "maintenance",
        "description": "Refresh in-memory search indexes and reload design-system reasoning data.",
    },
]


def build_resource_descriptors() -> list[dict[str, str]]:
    descriptors = [dict(descriptor) for descriptor in _BASE_RESOURCE_DESCRIPTORS]
    for spec in iter_template_specs():
        resource_uri = spec.get("resource_uri")
        if not resource_uri:
            continue
        descriptors.append(
            {
                "uri": str(resource_uri),
                "name": str(spec["name"]),
                "mime_type": str(spec["mime_type"]),
                "description": str(spec["description"]),
            }
        )
    return descriptors


class MetadataService:
    """Expose discovery-friendly metadata and runtime diagnostics for MCP clients."""

    def __init__(
        self,
        data_dir: Path | None = None,
        *,
        search_service: "SearchService | None" = None,
        design_system_service: "DesignSystemService | None" = None,
        workspace_root: Path | str | None = None,
        startup_state: JsonDict | None = None,
    ) -> None:
        self.data_dir = data_dir or DATA_DIR
        self.search_service = search_service
        self.design_system_service = design_system_service
        self.workspace_root = resolve_workspace_root(workspace_root)
        self.startup_state = startup_state or {}
        self.last_refresh_state: JsonDict | None = None

    def get_metadata(self) -> JsonDict:
        try:
            return success_response(self.get_metadata_raw())
        except Exception as error:
            return to_error_response(error)

    def get_metadata_raw(self) -> JsonDict:
        manifest = load_catalog_manifest()
        template_specs = iter_template_specs()
        resource_descriptors = build_resource_descriptors()
        source_of_truth = get_catalog_source_of_truth()

        domain_files = {
            domain: self._build_file_metadata(get_domain_file(domain, self.data_dir))
            for domain in AVAILABLE_DOMAINS
        }
        stack_files = {
            stack: self._build_file_metadata(get_stack_file(stack, self.data_dir))
            for stack in AVAILABLE_STACKS
        }
        template_files = {
            spec["file"]: self._build_file_metadata(get_template_file(spec["slug"]))
            for spec in template_specs
        }
        reasoning_file = self._build_file_metadata(self.data_dir / REASONING_FILE)

        return {
            "package_version": __version__,
            "server_name": DEFAULT_SERVER_NAME,
            "package_root": to_portable_path(PACKAGE_ROOT),
            "data_dir": to_portable_path(self.data_dir),
            "workspace_root": to_portable_path(self.workspace_root),
            "domains": list(AVAILABLE_DOMAINS),
            "stacks": list(AVAILABLE_STACKS),
            "output_formats": list(SUPPORTED_OUTPUT_FORMATS),
            "tools": TOOL_DESCRIPTORS,
            "resources": resource_descriptors,
            "domain_files": domain_files,
            "stack_files": stack_files,
            "template_files": template_files,
            "reasoning_file": reasoning_file,
            "catalog": {
                "manifest_file": to_portable_path(CATALOG_MANIFEST_FILE),
                "manifest_generated_at": manifest.get("generated_at"),
                "source_of_truth": self._format_source_of_truth(source_of_truth),
                "stack_count": len(AVAILABLE_STACKS),
                "domain_count": len(AVAILABLE_DOMAINS),
                "template_count": len(template_specs),
                "template_platform_count": sum(1 for spec in template_specs if spec.get("kind") == "platform"),
            },
        }

    def get_diagnostics(self) -> JsonDict:
        try:
            return success_response(self.get_diagnostics_raw())
        except Exception as error:
            return to_error_response(error)

    def get_diagnostics_raw(self) -> JsonDict:
        metadata = self.get_metadata_raw()
        search_cache = self.search_service.get_cache_stats_raw() if self.search_service else {}
        design_runtime = self.design_system_service.get_runtime_state() if self.design_system_service else {}

        return {
            "package_version": metadata["package_version"],
            "server_name": metadata["server_name"],
            "workspace_root": metadata["workspace_root"],
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "startup": self.startup_state,
            "last_refresh": self.last_refresh_state,
            "search_cache": search_cache,
            "design_system_runtime": design_runtime,
            "resources": metadata["resources"],
            "tools": TOOL_DESCRIPTORS,
            "environment": {
                "workspace_root_env_var": WORKSPACE_ROOT_ENV_VAR,
                "log_level_env_var": LOG_LEVEL_ENV_VAR,
                "preload_cache_env_var": PRELOAD_CACHE_ENV_VAR,
            },
        }

    def refresh_runtime(self, *, force_reload: bool = True, include_stacks: bool = True) -> JsonDict:
        try:
            return success_response(
                self.refresh_runtime_raw(force_reload=force_reload, include_stacks=include_stacks)
            )
        except Exception as error:
            return to_error_response(error)

    def refresh_runtime_raw(self, *, force_reload: bool = True, include_stacks: bool = True) -> JsonDict:
        normalized_force_reload = self._validate_boolean(force_reload, field_name="force_reload")
        normalized_include_stacks = self._validate_boolean(include_stacks, field_name="include_stacks")

        if self.search_service is None or self.design_system_service is None:
            raise ValidationError(
                "Runtime refresh requires both search_service and design_system_service.",
                details={"field": "service_dependencies"},
            )

        search_refresh = self.search_service.preload_indexes_raw(
            include_stacks=normalized_include_stacks,
            force_reload=normalized_force_reload,
        )
        design_refresh = self.design_system_service.warmup_raw(force_reload=normalized_force_reload)
        self.last_refresh_state = {
            "status": "success",
            "force_reload": normalized_force_reload,
            "include_stacks": normalized_include_stacks,
            "refreshed_at": self._runtime_now(),
            "search": search_refresh,
            "design_system": design_refresh,
        }
        return self.last_refresh_state

    def set_startup_state(self, startup_state: JsonDict) -> None:
        self.startup_state = dict(startup_state)

    def render_quick_reference_markdown(self) -> str:
        metadata = self.get_metadata_raw()
        lines = [
            "# UI UX Pro Max Quick Reference",
            "",
            f"- Server: **{metadata['server_name']}**",
            f"- Version: **{metadata['package_version']}**",
            f"- Workspace Root: `{metadata['workspace_root']}`",
            f"- Source of Truth: `{metadata['catalog']['source_of_truth']}`",
            f"- Catalog Manifest: `{metadata['catalog']['manifest_file']}`",
            "",
            "## Tools",
        ]
        for tool in metadata["tools"]:
            lines.append(f"- `{tool['name']}` ({tool['category']}): {tool['description']}")

        lines.extend(
            [
                "",
                "## Resources",
            ]
        )
        for resource in metadata["resources"]:
            lines.append(f"- `{resource['uri']}`: {resource['description']}")

        lines.extend(
            [
                "",
                f"## Supported Domains ({metadata['catalog']['domain_count']})",
                ", ".join(metadata["domains"]),
                "",
                f"## Supported Stacks ({metadata['catalog']['stack_count']})",
                ", ".join(metadata["stacks"]),
                "",
                f"## Packaged Templates ({metadata['catalog']['template_count']})",
                "- Base templates: `base/quick-reference.md`, `base/skill-content.md`.",
                f"- Platform templates: {metadata['catalog']['template_platform_count']} JSON files exposed under `uiux://platform-templates/{{platform}}`.",
                "",
                "## Recommended Stack Usage",
                "- `search_stack_guidelines` requires an explicit `stack` argument.",
                "- Recommended default reference stack for generic web UI work: `html-tailwind`.",
                "- Example stacks: `html-tailwind`, `react`, `angular`, `laravel`, `threejs`, `react-native`, `swiftui`, `flutter`.",
                "",
                "## Supported Output Formats",
                ", ".join(metadata["output_formats"]),
                "",
                "## Safety Rules",
                "- `write_design_system_files` only writes inside the configured workspace root.",
                "- Existing files are not overwritten unless `overwrite=true`.",
                "- Use `refresh_uiux_cache` after replacing CSV data or reasoning files on disk.",
            ]
        )
        return "\n".join(lines)

    def render_diagnostics_markdown(self) -> str:
        diagnostics = self.get_diagnostics_raw()
        lines = [
            "# UI UX Pro Max Diagnostics",
            "",
            f"- Server: **{diagnostics['server_name']}**",
            f"- Version: **{diagnostics['package_version']}**",
            f"- Python: **{diagnostics['python_version']}**",
            f"- Platform: **{diagnostics['platform']}**",
            f"- Workspace Root: `{diagnostics['workspace_root']}`",
            "",
            "## Startup State",
            "```json",
            json.dumps(diagnostics.get("startup") or {}, ensure_ascii=False, indent=2, sort_keys=True),
            "```",
            "",
            "## Search Cache",
            "```json",
            json.dumps(diagnostics.get("search_cache") or {}, ensure_ascii=False, indent=2, sort_keys=True),
            "```",
            "",
            "## Design System Runtime",
            "```json",
            json.dumps(diagnostics.get("design_system_runtime") or {}, ensure_ascii=False, indent=2, sort_keys=True),
            "```",
        ]
        if diagnostics.get("last_refresh"):
            lines.extend(
                [
                    "",
                    "## Last Refresh",
                    "```json",
                    json.dumps(diagnostics["last_refresh"], ensure_ascii=False, indent=2, sort_keys=True),
                    "```",
                ]
            )
        return "\n".join(lines)

    def _build_file_metadata(self, filepath: Path) -> JsonDict:
        return {
            "file": filepath.name,
            "path": to_portable_path(filepath),
            "exists": filepath.exists(),
            "row_count": self._count_rows(filepath) if filepath.exists() and filepath.suffix.lower() == ".csv" else 0,
        }

    def _count_rows(self, filepath: Path) -> int:
        with open(filepath, "r", encoding="utf-8") as file_handle:
            reader = csv.reader(file_handle)
            next(reader, None)
            return sum(1 for _ in reader)

    def _validate_boolean(self, value: bool, *, field_name: str) -> bool:
        if not isinstance(value, bool):
            raise ValidationError(
                f"{field_name} must be a boolean.",
                details={"field": field_name, "value": str(value)},
            )
        return value

    def _runtime_now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _format_source_of_truth(self, source_of_truth: dict[str, object]) -> str:
        primary_root = str(source_of_truth.get("skill_root") or "SKILL/cli/assets")
        parts = [primary_root]
        reference_root = source_of_truth.get("reference_root")
        historical_root = source_of_truth.get("historical_reference_root")
        if reference_root:
            parts.append(f"ref: {reference_root}")
        if historical_root:
            parts.append(f"historical: {historical_root}")
        return f"{parts[0]} ({'; '.join(parts[1:])})" if len(parts) > 1 else parts[0]
