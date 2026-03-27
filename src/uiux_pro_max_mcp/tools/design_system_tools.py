"""MCP tool registration for design-system generation and persistence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from ..config import DEFAULT_OUTPUT_FORMAT
from ..services import DesignSystemService, PersistenceService
from ..tool_models import GeneratedDesignSystemOutput, OutputFormat, WriteDesignSystemFilesOutput
from ._helpers import unwrap_service_response

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mcp.server.fastmcp import FastMCP


def register_design_system_tools(
    server: "FastMCP | Any",
    design_system_service: DesignSystemService,
    persistence_service: PersistenceService,
) -> None:
    """Register design-system tools onto the provided FastMCP server."""

    @server.tool()
    def generate_design_system(
        query: str,
        project_name: str | None = None,
        output_format: OutputFormat = DEFAULT_OUTPUT_FORMAT,
    ) -> GeneratedDesignSystemOutput:
        """Generate a complete UI design-system recommendation from the knowledge base. Returns structured JSON by default, with optional markdown or ascii rendering."""

        response = design_system_service.generate(
            query=query,
            project_name=project_name,
            output_format=output_format,
        )
        return cast(GeneratedDesignSystemOutput, unwrap_service_response(response, tool_name="generate_design_system"))

    @server.tool()
    def write_design_system_files(
        query: str,
        project_name: str,
        page: str | None = None,
        output_dir: str | None = None,
        overwrite: bool = False,
    ) -> WriteDesignSystemFilesOutput:
        """Mutating tool: generate a design system and write MASTER.md plus optional page override files inside the current workspace. Writes are blocked outside the workspace and do not overwrite existing files unless overwrite=true."""

        response = persistence_service.generate_and_persist(
            query=query,
            project_name=project_name,
            page=page,
            output_dir=output_dir,
            overwrite=overwrite,
        )
        return cast(WriteDesignSystemFilesOutput, unwrap_service_response(response, tool_name="write_design_system_files"))
