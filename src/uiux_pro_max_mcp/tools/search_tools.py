"""MCP tool registration for read-only search operations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from ..services import SearchService
from ..tool_models import KnowledgeSearchOutput, StackGuidelineSearchOutput
from ._helpers import unwrap_service_response

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP


def register_search_tools(server: "FastMCP | Any", search_service: SearchService) -> None:
    """Register knowledge-search tools onto the provided FastMCP server."""

    @server.tool()
    def search_uiux_knowledge(
        query: str,
        domain: str | None = None,
        max_results: int | None = None,
    ) -> KnowledgeSearchOutput:
        """Search the UI/UX knowledge base across style, color, typography, landing, UX, product, chart, icons, and other supported domains."""

        response = search_service.search_knowledge(query=query, domain=domain, max_results=max_results)
        return cast(KnowledgeSearchOutput, unwrap_service_response(response, tool_name="search_uiux_knowledge"))

    @server.tool()
    def search_stack_guidelines(
        query: str,
        stack: str,
        max_results: int | None = None,
    ) -> StackGuidelineSearchOutput:
        """Search stack-specific UI/UX implementation guidance across web, native, and mobile stacks such as html-tailwind, react, angular, laravel, threejs, react-native, swiftui, or flutter."""

        response = search_service.search_stack_guidelines(
            query=query,
            stack=stack,
            max_results=max_results,
        )
        return cast(StackGuidelineSearchOutput, unwrap_service_response(response, tool_name="search_stack_guidelines"))
