"""MCP resource registration for quick-reference and diagnostics views."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .services import MetadataService

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP


def register_metadata_resources(server: "FastMCP | Any", metadata_service: MetadataService) -> None:
    """Register Phase 6 resources onto the provided FastMCP server."""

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
