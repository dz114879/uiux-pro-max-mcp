"""Centralized catalog and manifest helpers for packaged UI/UX assets."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import DATA_DIR

CATALOG_MANIFEST_FILE = DATA_DIR / "catalog-manifest.json"

DOMAIN_CONFIG = {
    "style": {
        "file": "styles.csv",
        "search_cols": ["Style Category", "Keywords", "Best For", "Type", "AI Prompt Keywords"],
        "output_cols": [
            "Style Category",
            "Type",
            "Keywords",
            "Primary Colors",
            "Effects & Animation",
            "Best For",
            "Performance",
            "Accessibility",
            "Framework Compatibility",
            "Complexity",
            "AI Prompt Keywords",
            "CSS/Technical Keywords",
            "Implementation Checklist",
            "Design System Variables",
        ],
    },
    "color": {
        "file": "colors.csv",
        "search_cols": ["Product Type", "Notes"],
        "output_cols": [
            "Product Type",
            "Primary",
            "On Primary",
            "Secondary",
            "On Secondary",
            "Accent",
            "On Accent",
            "Background",
            "Foreground",
            "Card",
            "Card Foreground",
            "Muted",
            "Muted Foreground",
            "Border",
            "Destructive",
            "On Destructive",
            "Ring",
            "Notes",
        ],
    },
    "chart": {
        "file": "charts.csv",
        "search_cols": [
            "Data Type",
            "Keywords",
            "Best Chart Type",
            "When to Use",
            "When NOT to Use",
            "Accessibility Notes",
        ],
        "output_cols": [
            "Data Type",
            "Keywords",
            "Best Chart Type",
            "Secondary Options",
            "When to Use",
            "When NOT to Use",
            "Data Volume Threshold",
            "Color Guidance",
            "Accessibility Grade",
            "Accessibility Notes",
            "A11y Fallback",
            "Library Recommendation",
            "Interactive Level",
        ],
    },
    "landing": {
        "file": "landing.csv",
        "search_cols": ["Pattern Name", "Keywords", "Conversion Optimization", "Section Order"],
        "output_cols": [
            "Pattern Name",
            "Keywords",
            "Section Order",
            "Primary CTA Placement",
            "Color Strategy",
            "Conversion Optimization",
        ],
    },
    "product": {
        "file": "products.csv",
        "search_cols": ["Product Type", "Keywords", "Primary Style Recommendation", "Key Considerations"],
        "output_cols": [
            "Product Type",
            "Keywords",
            "Primary Style Recommendation",
            "Secondary Styles",
            "Landing Page Pattern",
            "Dashboard Style (if applicable)",
            "Color Palette Focus",
        ],
    },
    "ux": {
        "file": "ux-guidelines.csv",
        "search_cols": ["Category", "Issue", "Description", "Platform"],
        "output_cols": [
            "Category",
            "Issue",
            "Platform",
            "Description",
            "Do",
            "Don't",
            "Code Example Good",
            "Code Example Bad",
            "Severity",
        ],
    },
    "typography": {
        "file": "typography.csv",
        "search_cols": [
            "Font Pairing Name",
            "Category",
            "Mood/Style Keywords",
            "Best For",
            "Heading Font",
            "Body Font",
        ],
        "output_cols": [
            "Font Pairing Name",
            "Category",
            "Heading Font",
            "Body Font",
            "Mood/Style Keywords",
            "Best For",
            "Google Fonts URL",
            "CSS Import",
            "Tailwind Config",
            "Notes",
        ],
    },
    "icons": {
        "file": "icons.csv",
        "search_cols": ["Category", "Icon Name", "Keywords", "Best For"],
        "output_cols": ["Category", "Icon Name", "Keywords", "Library", "Import Code", "Usage", "Best For", "Style"],
    },
    "react": {
        "file": "react-performance.csv",
        "search_cols": ["Category", "Issue", "Keywords", "Description"],
        "output_cols": [
            "Category",
            "Issue",
            "Platform",
            "Description",
            "Do",
            "Don't",
            "Code Example Good",
            "Code Example Bad",
            "Severity",
        ],
    },
    "web": {
        "file": "app-interface.csv",
        "search_cols": ["Category", "Issue", "Keywords", "Description"],
        "output_cols": [
            "Category",
            "Issue",
            "Platform",
            "Description",
            "Do",
            "Don't",
            "Code Example Good",
            "Code Example Bad",
            "Severity",
        ],
    },
    "google-fonts": {
        "file": "google-fonts.csv",
        "search_cols": ["Family", "Category", "Stroke", "Classifications", "Keywords", "Subsets", "Designers"],
        "output_cols": [
            "Family",
            "Category",
            "Stroke",
            "Classifications",
            "Styles",
            "Variable Axes",
            "Subsets",
            "Designers",
            "Popularity Rank",
            "Google Fonts URL",
        ],
    },
}

STACK_COMMON_CONFIG = {
    "search_cols": ["Category", "Guideline", "Description", "Do", "Don't"],
    "output_cols": ["Category", "Guideline", "Description", "Do", "Don't", "Code Good", "Code Bad", "Severity", "Docs URL"],
}

DEFAULT_STACK_ORDER = (
    "html-tailwind",
    "react",
    "nextjs",
    "astro",
    "vue",
    "nuxtjs",
    "nuxt-ui",
    "svelte",
    "swiftui",
    "react-native",
    "flutter",
    "shadcn",
    "jetpack-compose",
)

AVAILABLE_DOMAINS = tuple(DOMAIN_CONFIG.keys())


def _ordered_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def _build_domain_manifest_entries() -> list[dict[str, Any]]:
    return [
        {
            "slug": domain,
            "file": config["file"],
            "search_cols": list(config["search_cols"]),
            "output_cols": list(config["output_cols"]),
            "required_columns": _ordered_unique([*config["search_cols"], *config["output_cols"]]),
        }
        for domain, config in DOMAIN_CONFIG.items()
    ]


def _build_default_stack_manifest_entries() -> list[dict[str, Any]]:
    required_columns = ["No", *STACK_COMMON_CONFIG["output_cols"]]
    return [
        {
            "slug": slug,
            "file": f"stacks/{slug}.csv",
            "search_cols": list(STACK_COMMON_CONFIG["search_cols"]),
            "output_cols": list(STACK_COMMON_CONFIG["output_cols"]),
            "required_columns": list(required_columns),
            "source_relative_path": f"data/stacks/{slug}.csv",
        }
        for slug in DEFAULT_STACK_ORDER
    ]


def _build_fallback_manifest() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "generated_at": None,
        "source_of_truth": {
            "kind": "fallback",
            "skill_root": ".claude/skills/ui-ux-pro-max",
            "stack_config_file": ".claude/skills/ui-ux-pro-max/scripts/core.py",
            "sync_script": "mcp/scripts/sync_cli_skill_assets.py",
        },
        "domains": _build_domain_manifest_entries(),
        "stacks": _build_default_stack_manifest_entries(),
        "validation": {
            "stack_required_columns": ["No", *STACK_COMMON_CONFIG["output_cols"]],
            "stack_count": len(DEFAULT_STACK_ORDER),
        },
    }


@lru_cache(maxsize=1)
def load_catalog_manifest() -> dict[str, Any]:
    if not CATALOG_MANIFEST_FILE.exists():
        return _build_fallback_manifest()

    try:
        payload = json.loads(CATALOG_MANIFEST_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:  # pragma: no cover - defensive corruption path
        raise RuntimeError(f"Invalid catalog manifest JSON: {CATALOG_MANIFEST_FILE}") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("stacks"), list) or not payload["stacks"]:
        raise RuntimeError(f"Catalog manifest is missing stack definitions: {CATALOG_MANIFEST_FILE}")

    return payload


def _build_stack_specs() -> tuple[dict[str, Any], ...]:
    manifest = load_catalog_manifest()
    stack_entries = manifest.get("stacks") or _build_default_stack_manifest_entries()
    default_required_columns = ["No", *STACK_COMMON_CONFIG["output_cols"]]
    normalized_specs: list[dict[str, Any]] = []

    for entry in stack_entries:
        slug = str(entry["slug"])
        normalized_specs.append(
            {
                "slug": slug,
                "file": str(entry.get("file") or f"stacks/{slug}.csv"),
                "search_cols": list(entry.get("search_cols") or STACK_COMMON_CONFIG["search_cols"]),
                "output_cols": list(entry.get("output_cols") or STACK_COMMON_CONFIG["output_cols"]),
                "required_columns": list(entry.get("required_columns") or default_required_columns),
                "row_count": int(entry.get("row_count") or 0),
                "source_relative_path": entry.get("source_relative_path"),
            }
        )

    return tuple(normalized_specs)


_STACK_SPECS = _build_stack_specs()
STACK_CONFIG = {
    spec["slug"]: {
        "file": spec["file"],
        "search_cols": list(spec["search_cols"]),
        "output_cols": list(spec["output_cols"]),
        "required_columns": list(spec["required_columns"]),
    }
    for spec in _STACK_SPECS
}
AVAILABLE_STACKS = tuple(spec["slug"] for spec in _STACK_SPECS)


def iter_domain_specs() -> list[dict[str, Any]]:
    return [
        {
            "slug": domain,
            "file": config["file"],
            "search_cols": list(config["search_cols"]),
            "output_cols": list(config["output_cols"]),
            "required_columns": _ordered_unique([*config["search_cols"], *config["output_cols"]]),
        }
        for domain, config in DOMAIN_CONFIG.items()
    ]


def iter_stack_specs() -> list[dict[str, Any]]:
    return [dict(spec) for spec in _STACK_SPECS]


def get_domain_spec(domain: str) -> dict[str, Any]:
    config = DOMAIN_CONFIG[domain]
    return {
        "slug": domain,
        "file": config["file"],
        "search_cols": list(config["search_cols"]),
        "output_cols": list(config["output_cols"]),
        "required_columns": _ordered_unique([*config["search_cols"], *config["output_cols"]]),
    }


def get_stack_spec(stack: str) -> dict[str, Any]:
    spec = STACK_CONFIG[stack]
    return {
        "slug": stack,
        "file": spec["file"],
        "search_cols": list(spec["search_cols"]),
        "output_cols": list(spec["output_cols"]),
        "required_columns": list(spec["required_columns"]),
    }


def get_domain_file(domain: str, data_dir: Path | None = None) -> Path:
    resolved_data_dir = data_dir or DATA_DIR
    return resolved_data_dir / DOMAIN_CONFIG[domain]["file"]


def get_stack_file(stack: str, data_dir: Path | None = None) -> Path:
    resolved_data_dir = data_dir or DATA_DIR
    return resolved_data_dir / STACK_CONFIG[stack]["file"]


def get_catalog_source_of_truth() -> dict[str, Any]:
    source_of_truth = load_catalog_manifest().get("source_of_truth")
    return dict(source_of_truth) if isinstance(source_of_truth, dict) else {}


__all__ = [
    "AVAILABLE_DOMAINS",
    "AVAILABLE_STACKS",
    "CATALOG_MANIFEST_FILE",
    "DEFAULT_STACK_ORDER",
    "DOMAIN_CONFIG",
    "STACK_COMMON_CONFIG",
    "STACK_CONFIG",
    "get_catalog_source_of_truth",
    "get_domain_file",
    "get_domain_spec",
    "get_stack_file",
    "get_stack_spec",
    "iter_domain_specs",
    "iter_stack_specs",
    "load_catalog_manifest",
]
