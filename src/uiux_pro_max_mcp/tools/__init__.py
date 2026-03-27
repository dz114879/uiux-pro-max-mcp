"""Tool layer exports and registration helpers for the MCP server."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .design_system_tools import register_design_system_tools
from .metadata_tools import register_metadata_tools
from .search_tools import register_search_tools

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP
    from ..services import DesignSystemService, MetadataService, PersistenceService, SearchService


def register_all_tools(
    server: "FastMCP | Any",
    *,
    search_service: "SearchService",
    design_system_service: "DesignSystemService",
    persistence_service: "PersistenceService",
    metadata_service: "MetadataService",
) -> None:
    """Register all Phase 3 MCP tools."""

    register_search_tools(server, search_service)
    register_design_system_tools(server, design_system_service, persistence_service)
    register_metadata_tools(server, metadata_service)


__all__ = [
    "register_all_tools",
    "register_design_system_tools",
    "register_metadata_tools",
    "register_search_tools",
]
