#!/usr/bin/env python3
"""Sync stack CSV assets from the CLI skill into the packaged MCP data directory."""

from __future__ import annotations

import argparse
import ast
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
    DOMAIN_CONFIG,
    STACK_COMMON_CONFIG,
    iter_domain_specs,
)

DEFAULT_SOURCE_ROOT = REPO_ROOT / ".claude" / "skills" / "ui-ux-pro-max"
DEFAULT_DEST_DATA_DIR = MCP_ROOT / "src" / "uiux_pro_max_mcp" / "data"
DEFAULT_MANIFEST_PATH = CATALOG_MANIFEST_FILE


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


def _read_csv_headers_and_count(filepath: Path) -> tuple[list[str], int]:
    with open(filepath, "r", encoding="utf-8", newline="") as file_handle:
        reader = csv.DictReader(file_handle)
        rows = list(reader)
        return list(reader.fieldnames or []), len(rows)


def _load_source_stack_definitions(source_root: Path) -> tuple[dict[str, dict[str, str]], dict[str, list[str]]]:
    core_path = source_root / "scripts" / "core.py"
    module = ast.parse(core_path.read_text(encoding="utf-8"), filename=str(core_path))
    stack_config: dict[str, dict[str, str]] | None = None
    stack_cols: dict[str, list[str]] | None = None

    for node in module.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name):
                continue
            if target.id == "STACK_CONFIG":
                stack_config = ast.literal_eval(node.value)
            elif target.id == "_STACK_COLS":
                stack_cols = ast.literal_eval(node.value)

    if stack_config is None or stack_cols is None:
        raise RuntimeError(f"Failed to parse stack definitions from {core_path}")

    return stack_config, stack_cols


def _build_domain_manifest_entries(source_root: Path, dest_data_dir: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    source_file_overrides = {
        "web": source_root / "data" / "web-interface.csv",
    }

    for spec in iter_domain_specs():
        runtime_path = dest_data_dir / spec["file"]
        source_path = source_file_overrides.get(spec["slug"], source_root / "data" / spec["file"])
        headers, row_count = ([], 0)
        if runtime_path.exists():
            headers, row_count = _read_csv_headers_and_count(runtime_path)

        entries.append(
            {
                "slug": spec["slug"],
                "file": spec["file"],
                "search_cols": list(spec["search_cols"]),
                "output_cols": list(spec["output_cols"]),
                "required_columns": list(spec["required_columns"]),
                "row_count": row_count,
                "source_relative_path": _repo_relative(source_path) if source_path.exists() else None,
                "runtime_headers": headers,
            }
        )

    return entries


def sync_assets(*, source_root: Path, dest_data_dir: Path, manifest_path: Path, dry_run: bool) -> dict[str, Any]:
    stack_config, stack_cols = _load_source_stack_definitions(source_root)
    if stack_cols != STACK_COMMON_CONFIG:
        raise RuntimeError(
            "Stack column definitions drifted between the CLI skill and MCP catalog. "
            f"Expected {STACK_COMMON_CONFIG!r}, got {stack_cols!r}."
        )

    required_stack_columns = ["No", *STACK_COMMON_CONFIG["output_cols"]]
    source_stack_dir = source_root / "data" / "stacks"
    dest_stack_dir = dest_data_dir / "stacks"

    source_stack_names = {Path(config["file"]).name for config in stack_config.values()}
    extra_destination_files = sorted(path.name for path in dest_stack_dir.glob("*.csv") if path.name not in source_stack_names)
    if extra_destination_files:
        raise RuntimeError(f"Unexpected destination stack files: {extra_destination_files}")

    copied_files: list[str] = []
    stack_entries: list[dict[str, Any]] = []
    for slug, config in stack_config.items():
        relative_file = config["file"]
        source_csv = source_root / "data" / relative_file
        dest_csv = dest_data_dir / relative_file

        if not source_csv.exists():
            raise FileNotFoundError(f"Missing source stack CSV: {source_csv}")

        headers, row_count = _read_csv_headers_and_count(source_csv)
        if headers != required_stack_columns:
            raise RuntimeError(
                f"Unexpected columns for stack '{slug}'. Expected {required_stack_columns!r}, got {headers!r}."
            )

        if not dry_run:
            dest_csv.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_csv, dest_csv)
            copied_files.append(_repo_relative(dest_csv))

        stack_entries.append(
            {
                "slug": slug,
                "file": relative_file,
                "search_cols": list(stack_cols["search_cols"]),
                "output_cols": list(stack_cols["output_cols"]),
                "required_columns": list(required_stack_columns),
                "row_count": row_count,
                "source_relative_path": _repo_relative(source_csv),
            }
        )

    domain_entries = _build_domain_manifest_entries(source_root, dest_data_dir)
    domain_mismatches = {
        entry["slug"]: [column for column in entry["required_columns"] if column not in set(entry["runtime_headers"])]
        for entry in domain_entries
        if entry["runtime_headers"]
    }
    domain_mismatches = {slug: columns for slug, columns in domain_mismatches.items() if columns}
    if domain_mismatches:
        raise RuntimeError(f"Domain CSV validation failed: {domain_mismatches}")

    manifest = {
        "schema_version": 1,
        "generated_at": _utcnow_iso(),
        "source_of_truth": {
            "kind": "cli_skill",
            "skill_root": _repo_relative(source_root),
            "stack_config_file": _repo_relative(source_root / "scripts" / "core.py"),
            "sync_script": _repo_relative(SCRIPT_PATH),
        },
        "domains": [
            {
                key: value
                for key, value in entry.items()
                if key != "runtime_headers"
            }
            for entry in domain_entries
        ],
        "stacks": stack_entries,
        "validation": {
            "stack_required_columns": list(required_stack_columns),
            "stack_count": len(stack_entries),
            "extra_destination_stack_files": extra_destination_files,
            "domain_count": len(DOMAIN_CONFIG),
            "domain_required_columns": {
                spec["slug"]: list(_ordered_unique([*spec["search_cols"], *spec["output_cols"]]))
                for spec in iter_domain_specs()
            },
        },
    }

    if not dry_run:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "dry_run" if dry_run else "success",
        "copied_files": copied_files,
        "manifest_path": _repo_relative(manifest_path),
        "stack_count": len(stack_entries),
        "domain_count": len(domain_entries),
        "source_root": _repo_relative(source_root),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT, help="CLI skill root to sync from.")
    parser.add_argument("--dest-data-dir", type=Path, default=DEFAULT_DEST_DATA_DIR, help="Destination MCP data directory.")
    parser.add_argument("--manifest-path", type=Path, default=DEFAULT_MANIFEST_PATH, help="Catalog manifest output path.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without copying files or writing the manifest.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = sync_assets(
        source_root=args.source_root.resolve(),
        dest_data_dir=args.dest_data_dir.resolve(),
        manifest_path=args.manifest_path.resolve(),
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
