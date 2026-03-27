"""Stdio MCP server entrypoint for the UI UX Pro Max package."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

from .config import (
    DEFAULT_LOG_LEVEL,
    DEFAULT_PRELOAD_CACHE,
    DEFAULT_SERVER_NAME,
    DEFAULT_TEXT_ENCODING,
    DEFAULT_TEXT_ERROR_HANDLER,
    LOG_LEVEL_ENV_VAR,
    PRELOAD_CACHE_ENV_VAR,
    WORKSPACE_ROOT_ENV_VAR,
)
from .resources import register_metadata_resources
from .services import DesignSystemService, MetadataService, PersistenceService, SearchService
from .tools import register_all_tools
from .utils.paths import resolve_workspace_root, to_portable_path

LOGGER = logging.getLogger("uiux_pro_max_mcp")


def configure_stdio_utf8() -> None:
    """Force UTF-8 stdio on Windows-friendly Python runtimes when possible."""

    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue

        kwargs: dict[str, Any] = {"encoding": DEFAULT_TEXT_ENCODING}
        if stream_name != "stdin":
            kwargs["errors"] = DEFAULT_TEXT_ERROR_HANDLER
        reconfigure(**kwargs)


def configure_logging() -> None:
    """Send server logs to stderr so stdout remains reserved for MCP traffic."""

    if LOGGER.handlers:
        return

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    LOGGER.addHandler(handler)

    level_name = os.getenv(LOG_LEVEL_ENV_VAR, DEFAULT_LOG_LEVEL).upper()
    level = getattr(logging, level_name, logging.INFO)
    LOGGER.setLevel(level)
    LOGGER.propagate = False


def _load_fastmcp() -> type[Any]:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as error:  # pragma: no cover - depends on environment packaging
        raise RuntimeError(
            "The optional dependency 'mcp' is required to run the server. "
            "Install the package with `pip install -e .` or `pip install mcp`."
        ) from error
    return FastMCP


def _resolve_server_workspace_root(workspace_root: str | Path | None = None) -> Path:
    requested_root = workspace_root or os.getenv(WORKSPACE_ROOT_ENV_VAR)
    return resolve_workspace_root(requested_root)


def _parse_bool(value: str | bool | None, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    normalized_value = str(value).strip().lower()
    if normalized_value in {"1", "true", "yes", "on"}:
        return True
    if normalized_value in {"0", "false", "no", "off"}:
        return False
    return default


def _runtime_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_startup_state(
    *,
    preload_enabled: bool,
    search_service: SearchService,
    design_system_service: DesignSystemService,
) -> dict[str, Any]:
    startup_state: dict[str, Any] = {
        "preload_enabled": preload_enabled,
        "started_at": _runtime_now(),
    }
    if not preload_enabled:
        startup_state.update(
            {
                "status": "skipped",
                "completed_at": _runtime_now(),
                "message": "Startup preloading disabled by configuration.",
            }
        )
        return startup_state

    preload_started_at = perf_counter()
    try:
        search_warmup = search_service.preload_indexes_raw(include_stacks=True, force_reload=False)
        design_warmup = design_system_service.warmup_raw(force_reload=False)
        startup_state.update(
            {
                "status": "success",
                "completed_at": _runtime_now(),
                "duration_ms": round((perf_counter() - preload_started_at) * 1000, 3),
                "search": search_warmup,
                "design_system": design_warmup,
            }
        )
    except Exception as error:  # pragma: no cover - defensive startup path
        LOGGER.exception("Startup preload failed")
        startup_state.update(
            {
                "status": "failed",
                "completed_at": _runtime_now(),
                "duration_ms": round((perf_counter() - preload_started_at) * 1000, 3),
                "error": {
                    "type": error.__class__.__name__,
                    "message": str(error),
                },
            }
        )
    return startup_state


def create_server(
    workspace_root: str | Path | None = None,
    *,
    preload_cache: bool | None = None,
) -> Any:
    """Create and configure the FastMCP server instance."""

    FastMCP = _load_fastmcp()
    resolved_workspace_root = _resolve_server_workspace_root(workspace_root)
    resolved_preload_cache = _parse_bool(
        preload_cache if preload_cache is not None else os.getenv(PRELOAD_CACHE_ENV_VAR),
        default=DEFAULT_PRELOAD_CACHE,
    )

    search_service = SearchService()
    design_system_service = DesignSystemService()
    startup_state = _build_startup_state(
        preload_enabled=resolved_preload_cache,
        search_service=search_service,
        design_system_service=design_system_service,
    )
    persistence_service = PersistenceService(
        design_system_service=design_system_service,
        workspace_root=resolved_workspace_root,
    )
    metadata_service = MetadataService(
        search_service=search_service,
        design_system_service=design_system_service,
        workspace_root=resolved_workspace_root,
        startup_state=startup_state,
    )

    level_name = os.getenv(LOG_LEVEL_ENV_VAR, DEFAULT_LOG_LEVEL).upper()
    server = FastMCP(DEFAULT_SERVER_NAME, json_response=True, log_level=level_name)
    register_all_tools(
        server,
        search_service=search_service,
        design_system_service=design_system_service,
        persistence_service=persistence_service,
        metadata_service=metadata_service,
    )
    register_metadata_resources(server, metadata_service)
    return server


def get_server(workspace_root: str | Path | None = None) -> Any:
    """Backward-compatible server accessor."""

    return create_server(workspace_root=workspace_root)


def main() -> None:
    """Run the stdio MCP server."""

    configure_stdio_utf8()
    configure_logging()

    workspace_root = _resolve_server_workspace_root()
    preload_cache = _parse_bool(os.getenv(PRELOAD_CACHE_ENV_VAR), default=DEFAULT_PRELOAD_CACHE)
    LOGGER.info("Starting %s", DEFAULT_SERVER_NAME)
    LOGGER.info("Workspace root: %s", to_portable_path(workspace_root))
    LOGGER.info("Startup cache preload: %s", preload_cache)

    server = create_server(workspace_root=workspace_root, preload_cache=preload_cache)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
