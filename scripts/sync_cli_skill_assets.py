#!/usr/bin/env python3
"""Sync audited UI UX Pro Max assets from SKILL/cli/assets into the packaged MCP runtime."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_PATH = Path(__file__).resolve()
MCP_ROOT = SCRIPT_PATH.parents[1]
REPO_ROOT = MCP_ROOT.parent
SRC_ROOT = MCP_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from uiux_pro_max_mcp.catalog import (  # noqa: E402
    CATALOG_MANIFEST_FILE,
    DEFAULT_STACK_ORDER,
    DOMAIN_CONFIG,
    RETAINED_RUNTIME_DOMAIN_OVERRIDES,
    STACK_COMMON_CONFIG,
    build_template_manifest_entry,
    iter_domain_specs,
)

DEFAULT_SOURCE_ROOT = REPO_ROOT / "SKILL" / "cli" / "assets"
DEFAULT_DEST_DATA_DIR = MCP_ROOT / "src" / "uiux_pro_max_mcp" / "data"
DEFAULT_DEST_TEMPLATE_DIR = MCP_ROOT / "src" / "uiux_pro_max_mcp" / "templates"
DEFAULT_MANIFEST_PATH = CATALOG_MANIFEST_FILE

EXPECTED_STACK_HEADERS = ["No", *STACK_COMMON_CONFIG["output_cols"]]
EXPECTED_STACK_HEADERS_WITHOUT_NO = list(STACK_COMMON_CONFIG["output_cols"])


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _repo_relative(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _ordered_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def _read_csv_rows(filepath: Path) -> tuple[list[str], list[dict[str, str]]]:
    with open(filepath, "r", encoding="utf-8", newline="") as file_handle:
        reader = csv.DictReader(file_handle)
        headers = list(reader.fieldnames or [])
        rows = [{key: value or "" for key, value in row.items()} for row in reader]
    return headers, rows


def _write_csv_rows(filepath: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", encoding="utf-8", newline="") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _normalize_stack_rows(source_csv: Path) -> tuple[list[dict[str, str]], dict[str, Any]]:
    headers, rows = _read_csv_rows(source_csv)
    missing_columns = [column for column in STACK_COMMON_CONFIG["output_cols"] if column not in headers]
    unexpected_columns = [column for column in headers if column not in set(EXPECTED_STACK_HEADERS)]

    if missing_columns:
        raise RuntimeError(
            f"Stack CSV {source_csv} is missing required columns: {missing_columns}. "
            f"Expected at least {STACK_COMMON_CONFIG['output_cols']!r}."
        )
    if unexpected_columns:
        raise RuntimeError(
            f"Stack CSV {source_csv} includes unexpected columns: {unexpected_columns}."
        )

    normalization = "canonical"
    if headers == EXPECTED_STACK_HEADERS_WITHOUT_NO:
        normalization = "inject_row_numbers"
    elif headers != EXPECTED_STACK_HEADERS:
        normalization = "reorder_columns"

    normalized_rows: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        normalized_row = {"No": str(index)}
        for column in STACK_COMMON_CONFIG["output_cols"]:
            normalized_row[column] = row.get(column, "")
        normalized_rows.append(normalized_row)

    return normalized_rows, {
        "source_headers": headers,
        "runtime_headers": list(EXPECTED_STACK_HEADERS),
        "row_count": len(normalized_rows),
        "normalization": normalization,
    }


def _stack_slug_sort_key(slug: str) -> tuple[int, int | str]:
    if slug in DEFAULT_STACK_ORDER:
        return (0, DEFAULT_STACK_ORDER.index(slug))
    return (1, slug)


def _sync_stack_assets(source_root: Path, dest_data_dir: Path, *, dry_run: bool) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    source_stack_dir = source_root / "data" / "stacks"
    dest_stack_dir = dest_data_dir / "stacks"
    source_stack_paths = sorted(source_stack_dir.glob("*.csv"), key=lambda path: _stack_slug_sort_key(path.stem))
    source_stack_slugs = [path.stem for path in source_stack_paths]

    if not source_stack_paths:
        raise FileNotFoundError(f"No source stack CSV files found under {source_stack_dir}")

    extra_destination_files = sorted(
        path for path in dest_stack_dir.glob("*.csv") if path.stem not in set(source_stack_slugs)
    )
    removed_files: list[str] = []
    if not dry_run:
        for filepath in extra_destination_files:
            filepath.unlink(missing_ok=True)
            removed_files.append(_repo_relative(filepath))

    stack_entries: list[dict[str, Any]] = []
    copied_files: list[str] = []
    for source_csv in source_stack_paths:
        slug = source_csv.stem
        runtime_rows, normalization_details = _normalize_stack_rows(source_csv)
        dest_csv = dest_stack_dir / f"{slug}.csv"

        if not dry_run:
            _write_csv_rows(dest_csv, EXPECTED_STACK_HEADERS, runtime_rows)
            copied_files.append(_repo_relative(dest_csv))

        stack_entries.append(
            {
                "slug": slug,
                "file": f"stacks/{slug}.csv",
                "search_cols": list(STACK_COMMON_CONFIG["search_cols"]),
                "output_cols": list(STACK_COMMON_CONFIG["output_cols"]),
                "required_columns": list(EXPECTED_STACK_HEADERS),
                "row_count": normalization_details["row_count"],
                "source_relative_path": _repo_relative(source_csv),
                "normalization": normalization_details["normalization"],
                "source_headers": normalization_details["source_headers"],
                "runtime_headers": normalization_details["runtime_headers"],
            }
        )

    return stack_entries, copied_files, removed_files


def _domain_source_file(source_root: Path, spec: dict[str, Any]) -> Path:
    return source_root / "data" / spec["file"]


def _sync_domain_assets(source_root: Path, dest_data_dir: Path, *, dry_run: bool) -> tuple[list[dict[str, Any]], list[str]]:
    copied_files: list[str] = []
    domain_entries: list[dict[str, Any]] = []

    for spec in iter_domain_specs():
        slug = spec["slug"]
        source_csv = _domain_source_file(source_root, spec)
        dest_csv = dest_data_dir / spec["file"]
        retained_runtime_reason = RETAINED_RUNTIME_DOMAIN_OVERRIDES.get(slug)

        if retained_runtime_reason is None:
            if not source_csv.exists():
                raise FileNotFoundError(f"Missing source domain CSV: {source_csv}")
            source_headers, source_rows = _read_csv_rows(source_csv)
            runtime_headers = source_headers
            row_count = len(source_rows)
            if not dry_run:
                dest_csv.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_csv, dest_csv)
                copied_files.append(_repo_relative(dest_csv))
            source_relative_path = _repo_relative(source_csv)
            sync_status = "synced"
            sync_reason = None
        else:
            if not dest_csv.exists():
                raise FileNotFoundError(
                    f"Retained runtime domain CSV is missing and cannot be preserved: {dest_csv}"
                )
            runtime_headers, runtime_rows = _read_csv_rows(dest_csv)
            row_count = len(runtime_rows)
            source_relative_path = _repo_relative(dest_csv)
            sync_status = "retained_runtime"
            sync_reason = retained_runtime_reason

        missing_required_columns = [
            column
            for column in spec["required_columns"]
            if column not in set(runtime_headers)
        ]
        if missing_required_columns:
            raise RuntimeError(
                f"Domain CSV validation failed for '{slug}': missing columns {missing_required_columns!r}."
            )

        domain_entries.append(
            {
                "slug": slug,
                "file": spec["file"],
                "search_cols": list(spec["search_cols"]),
                "output_cols": list(spec["output_cols"]),
                "required_columns": list(spec["required_columns"]),
                "row_count": row_count,
                "source_relative_path": source_relative_path,
                "upstream_relative_path": _repo_relative(source_csv) if source_csv.exists() else None,
                "sync_status": sync_status,
                "sync_reason": sync_reason,
                "runtime_headers": runtime_headers,
            }
        )

    return domain_entries, copied_files


def _discover_template_relative_files(source_root: Path) -> list[str]:
    templates_root = source_root / "templates"
    if not templates_root.exists():
        raise FileNotFoundError(f"Missing templates directory: {templates_root}")

    discovered = {
        path.relative_to(templates_root).as_posix()
        for path in templates_root.rglob("*")
        if path.is_file()
    }
    priority = ["base/quick-reference.md", "base/skill-content.md"]
    ordered = [relative_file for relative_file in priority if relative_file in discovered]
    ordered.extend(sorted(relative_file for relative_file in discovered if relative_file not in set(priority)))
    return ordered


def _sync_template_assets(
    source_root: Path,
    dest_template_dir: Path,
    *,
    dry_run: bool,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    templates_root = source_root / "templates"
    relative_files = _discover_template_relative_files(source_root)
    source_relative_set = set(relative_files)

    extra_destination_files = sorted(
        path
        for path in dest_template_dir.rglob("*")
        if path.is_file() and path.relative_to(dest_template_dir).as_posix() not in source_relative_set
    )
    removed_files: list[str] = []
    if not dry_run:
        for filepath in extra_destination_files:
            filepath.unlink(missing_ok=True)
            removed_files.append(_repo_relative(filepath))

    template_entries: list[dict[str, Any]] = []
    copied_files: list[str] = []
    for relative_file in relative_files:
        source_file = templates_root / Path(relative_file)
        dest_file = dest_template_dir / Path(relative_file)
        if not source_file.exists():
            raise FileNotFoundError(f"Missing source template asset: {source_file}")

        if not dry_run:
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_file, dest_file)
            copied_files.append(_repo_relative(dest_file))

        template_entries.append(
            build_template_manifest_entry(
                relative_file,
                source_relative_path=_repo_relative(source_file),
            )
        )

    return template_entries, copied_files, removed_files


def sync_assets(
    *,
    source_root: Path,
    dest_data_dir: Path,
    dest_template_dir: Path,
    manifest_path: Path,
    dry_run: bool,
) -> dict[str, Any]:
    stack_entries, stack_copied_files, removed_stack_files = _sync_stack_assets(
        source_root,
        dest_data_dir,
        dry_run=dry_run,
    )
    domain_entries, domain_copied_files = _sync_domain_assets(
        source_root,
        dest_data_dir,
        dry_run=dry_run,
    )
    template_entries, template_copied_files, removed_template_files = _sync_template_assets(
        source_root,
        dest_template_dir,
        dry_run=dry_run,
    )

    manifest = {
        "schema_version": 2,
        "generated_at": _utcnow_iso(),
        "source_of_truth": {
            "kind": "cli_assets",
            "skill_root": _repo_relative(source_root),
            "data_root": _repo_relative(source_root / "data"),
            "templates_root": _repo_relative(source_root / "templates"),
            "reference_root": _repo_relative(REPO_ROOT / "SKILL" / "src" / "ui-ux-pro-max"),
            "historical_reference_root": _repo_relative(REPO_ROOT / ".claude" / "skills" / "ui-ux-pro-max"),
            "sync_script": _repo_relative(SCRIPT_PATH),
            "stack_discovery": {
                "mode": "scan_glob",
                "glob": "data/stacks/*.csv",
                "required_runtime_headers": list(EXPECTED_STACK_HEADERS),
                "compatibility_strategies": [
                    "inject_row_numbers_when_no_column_is_missing",
                    "reorder_known_columns_to_canonical_order",
                ],
            },
            "domain_sync_policy": {
                "mode": "audited",
                "retained_runtime_domains": sorted(RETAINED_RUNTIME_DOMAIN_OVERRIDES),
            },
        },
        "domains": [
            {key: value for key, value in entry.items() if key != "runtime_headers"}
            for entry in domain_entries
        ],
        "stacks": [
            {key: value for key, value in entry.items() if key not in {"source_headers", "runtime_headers"}}
            for entry in stack_entries
        ],
        "templates": template_entries,
        "validation": {
            "stack_required_columns": list(EXPECTED_STACK_HEADERS),
            "stack_count": len(stack_entries),
            "normalized_stack_files": {
                entry["slug"]: entry["normalization"]
                for entry in stack_entries
                if entry["normalization"] != "canonical"
            },
            "domain_count": len(domain_entries),
            "domain_required_columns": {
                spec["slug"]: list(_ordered_unique([*spec["search_cols"], *spec["output_cols"]]))
                for spec in iter_domain_specs()
            },
            "retained_runtime_domains": sorted(RETAINED_RUNTIME_DOMAIN_OVERRIDES),
            "template_count": len(template_entries),
            "template_platform_count": sum(1 for entry in template_entries if entry["kind"] == "platform"),
            "removed_destination_stack_files": [_repo_relative(path) for path in []],
        },
    }

    manifest["validation"]["removed_destination_stack_files"] = removed_stack_files
    manifest["validation"]["removed_destination_template_files"] = removed_template_files

    if not dry_run:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "dry_run" if dry_run else "success",
        "copied_files": [
            *stack_copied_files,
            *domain_copied_files,
            *template_copied_files,
        ],
        "removed_files": [*removed_stack_files, *removed_template_files],
        "manifest_path": _repo_relative(manifest_path),
        "stack_count": len(stack_entries),
        "domain_count": len(domain_entries),
        "template_count": len(template_entries),
        "source_root": _repo_relative(source_root),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT, help="CLI assets root to sync from.")
    parser.add_argument("--dest-data-dir", type=Path, default=DEFAULT_DEST_DATA_DIR, help="Destination MCP data directory.")
    parser.add_argument(
        "--dest-template-dir",
        type=Path,
        default=DEFAULT_DEST_TEMPLATE_DIR,
        help="Destination MCP templates directory.",
    )
    parser.add_argument("--manifest-path", type=Path, default=DEFAULT_MANIFEST_PATH, help="Catalog manifest output path.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without copying files or writing the manifest.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = sync_assets(
        source_root=args.source_root.resolve(),
        dest_data_dir=args.dest_data_dir.resolve(),
        dest_template_dir=args.dest_template_dir.resolve(),
        manifest_path=args.manifest_path.resolve(),
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
