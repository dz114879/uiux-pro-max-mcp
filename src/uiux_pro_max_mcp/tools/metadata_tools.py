"""MCP tool registration for capability discovery, diagnostics, and maintenance."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from ..services import MetadataService
from ..tool_models import DiagnosticsOutput, MetadataOutput, RefreshRuntimeOutput
from ._helpers import unwrap_service_response

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP


def register_metadata_tools(server: "FastMCP | Any", metadata_service: MetadataService) -> None:
    """Register metadata, diagnostics, and cache-maintenance tools."""

    @server.tool()
    def get_uiux_metadata() -> MetadataOutput:
        """Return discovery metadata for supported domains, stacks, output formats, data files, package version, tools, and resources."""

        response = metadata_service.get_metadata()
        return cast(MetadataOutput, unwrap_service_response(response, tool_name="get_uiux_metadata"))

    @server.tool()
    def get_uiux_diagnostics() -> DiagnosticsOutput:
        """Return runtime diagnostics including cache statistics, startup warmup state, design-system runtime state, and available resources."""

        response = metadata_service.get_diagnostics()
        return cast(DiagnosticsOutput, unwrap_service_response(response, tool_name="get_uiux_diagnostics"))

    @server.tool()
    def refresh_uiux_cache(force_reload: bool = True, include_stacks: bool = True) -> RefreshRuntimeOutput:
        """Maintenance tool: refresh in-memory search indexes and reload design-system reasoning data. Useful after CSV or reasoning files change on disk."""

        response = metadata_service.refresh_runtime(
            force_reload=force_reload,
            include_stacks=include_stacks,
        )
        return cast(RefreshRuntimeOutput, unwrap_service_response(response, tool_name="refresh_uiux_cache"))
