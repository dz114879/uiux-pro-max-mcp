"""MCP resource registration for runtime metadata views and packaged template assets."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .catalog import get_template_file, iter_template_specs
from .services import MetadataService

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP


def _build_template_reader(template_path: Path) -> Callable[[], str]:
    def _template_resource() -> str:
        return template_path.read_text(encoding="utf-8")

    return _template_resource


def _register_template_resource(server: "FastMCP | Any", spec: dict[str, Any]) -> None:
    resource_uri = spec.get("resource_uri")
    if not resource_uri:
        return

    template_path = get_template_file(str(spec["slug"]))
    if not template_path.exists():
        return

    template_reader = _build_template_reader(template_path)

    @server.resource(
        str(resource_uri),
        name=str(spec["name"]),
        title=str(spec["title"]),
        description=str(spec["description"]),
        mime_type=str(spec["mime_type"]),
    )
    def _template_resource() -> str:
        return template_reader()


def register_metadata_resources(server: "FastMCP | Any", metadata_service: MetadataService) -> None:
    """Register diagnostics, quick-reference, and packaged template resources."""

    @server.resource(
        "uiux://quick-reference",
        name="uiux_quick_reference",
        title="UI UX Pro Max Quick Reference",
        description="Quick reference for supported tools, resources, domains, stacks, formats, and safety rules.",
        mime_type="text/markdown",
    )
    def uiux_quick_reference() -> str:
        return metadata_service.render_quick_reference_markdown()

    @server.resource(
        "uiux://diagnostics",
        name="uiux_diagnostics",
        title="UI UX Pro Max Diagnostics",
        description="Live diagnostics for runtime cache state, startup warmup, and environment info.",
        mime_type="text/markdown",
    )
    def uiux_diagnostics() -> str:
        return metadata_service.render_diagnostics_markdown()

    for spec in iter_template_specs():
        _register_template_resource(server, spec)
