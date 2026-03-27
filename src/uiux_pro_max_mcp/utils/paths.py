"""Path helpers shared across the MCP package."""

from __future__ import annotations

import re
import unicodedata
from os import PathLike
from pathlib import Path

from ..config import DATA_DIR, PACKAGE_ROOT
from .errors import WorkspaceBoundaryError

_SLUG_SANITIZE_RE = re.compile(r"[^\w.-]+", flags=re.UNICODE)


def get_package_root() -> Path:
    return PACKAGE_ROOT


def get_data_dir() -> Path:
    return DATA_DIR


def coerce_path(path: str | PathLike[str] | Path) -> Path:
    return path if isinstance(path, Path) else Path(path)


def to_portable_path(path: str | PathLike[str] | Path) -> str:
    return coerce_path(path).as_posix()


def resolve_workspace_root(workspace_root: str | PathLike[str] | Path | None = None) -> Path:
    root = coerce_path(workspace_root or Path.cwd()).expanduser()
    return root.resolve(strict=False)


def resolve_within_workspace(
    path: str | PathLike[str] | Path,
    *,
    workspace_root: str | PathLike[str] | Path | None = None,
) -> Path:
    resolved_workspace_root = resolve_workspace_root(workspace_root)
    requested_path = coerce_path(path).expanduser()
    candidate = (
        requested_path.resolve(strict=False)
        if requested_path.is_absolute()
        else (resolved_workspace_root / requested_path).resolve(strict=False)
    )

    try:
        candidate.relative_to(resolved_workspace_root)
    except ValueError as error:
        raise WorkspaceBoundaryError(
            details={
                "workspace_root": to_portable_path(resolved_workspace_root),
                "requested_path": to_portable_path(requested_path),
                "resolved_path": to_portable_path(candidate),
            }
        ) from error

    return candidate


def to_relative_workspace_path(
    path: str | PathLike[str] | Path,
    *,
    workspace_root: str | PathLike[str] | Path | None = None,
) -> str:
    resolved_workspace_root = resolve_workspace_root(workspace_root)
    resolved_path = resolve_within_workspace(path, workspace_root=resolved_workspace_root)
    relative_path = resolved_path.relative_to(resolved_workspace_root)
    return relative_path.as_posix() if relative_path.parts else "."


def slugify_path_segment(value: str | None, *, default: str = "untitled") -> str:
    normalized_value = unicodedata.normalize("NFKC", str(value or "").strip())
    slug = _SLUG_SANITIZE_RE.sub("-", normalized_value.casefold())
    slug = re.sub(r"-{2,}", "-", slug).strip("-._")
    return slug or default
