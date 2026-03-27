"""Formatting helpers and structured normalization for design-system output."""

from __future__ import annotations

import re
from typing import Any

from ..config import SUPPORTED_OUTPUT_FORMATS
from ..engine.design_system import format_ascii_box, format_markdown
from ..models import JsonDict
from .errors import UnsupportedOutputFormatError


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def split_section_list(raw_sections: str) -> list[str]:
    """Normalize section strings into a predictable list representation."""

    text = str(raw_sections or "").strip()
    if not text:
        return []

    if ">" in text:
        return [section.strip() for section in text.split(">") if section.strip()]

    enumerated_sections = [
        section.strip(" ,")
        for section in re.split(r"(?:^|,\s*)(?:\d+\.\s*)", text)
        if section.strip(" ,")
    ]
    if len(enumerated_sections) > 1:
        return enumerated_sections

    comma_sections = [section.strip() for section in text.split(",") if section.strip()]
    if len(comma_sections) > 1:
        return comma_sections

    return [text]


def normalize_design_system(design_system: JsonDict, *, query: str | None = None) -> JsonDict:
    """Ensure the design-system payload has a stable JSON-friendly schema."""

    pattern = _as_dict(design_system.get("pattern"))
    style = _as_dict(design_system.get("style"))
    colors = _as_dict(design_system.get("colors"))
    typography = _as_dict(design_system.get("typography"))
    decision_rules = _as_dict(design_system.get("decision_rules"))

    section_list = split_section_list(str(pattern.get("sections", "")))

    return {
        "project_name": str(design_system.get("project_name") or (query.upper() if query else "PROJECT")),
        "category": str(design_system.get("category") or "General"),
        "pattern": {
            "name": str(pattern.get("name") or "Hero + Features + CTA"),
            "sections": str(pattern.get("sections") or "Hero > Features > CTA"),
            "section_list": section_list or ["Hero", "Features", "CTA"],
            "cta_placement": str(pattern.get("cta_placement") or "Above fold"),
            "color_strategy": str(pattern.get("color_strategy") or ""),
            "conversion": str(pattern.get("conversion") or ""),
        },
        "style": {
            "name": str(style.get("name") or "Minimalism"),
            "type": str(style.get("type") or "General"),
            "effects": str(style.get("effects") or ""),
            "keywords": str(style.get("keywords") or ""),
            "best_for": str(style.get("best_for") or ""),
            "performance": str(style.get("performance") or ""),
            "accessibility": str(style.get("accessibility") or ""),
        },
        "colors": {
            "primary": str(colors.get("primary") or "#2563EB"),
            "secondary": str(colors.get("secondary") or "#3B82F6"),
            "cta": str(colors.get("cta") or "#F97316"),
            "background": str(colors.get("background") or "#F8FAFC"),
            "text": str(colors.get("text") or "#1E293B"),
            "notes": str(colors.get("notes") or ""),
        },
        "typography": {
            "heading": str(typography.get("heading") or "Inter"),
            "body": str(typography.get("body") or "Inter"),
            "mood": str(typography.get("mood") or ""),
            "best_for": str(typography.get("best_for") or ""),
            "google_fonts_url": str(typography.get("google_fonts_url") or ""),
            "css_import": str(typography.get("css_import") or ""),
        },
        "key_effects": str(design_system.get("key_effects") or ""),
        "anti_patterns": str(design_system.get("anti_patterns") or ""),
        "decision_rules": decision_rules,
        "severity": str(design_system.get("severity") or "MEDIUM"),
    }


def render_design_system(design_system: JsonDict, output_format: str) -> str | None:
    """Render a structured design system into markdown/ascii when requested."""

    if output_format not in SUPPORTED_OUTPUT_FORMATS:
        raise UnsupportedOutputFormatError(
            details={
                "output_format": output_format,
                "supported_output_formats": list(SUPPORTED_OUTPUT_FORMATS),
            }
        )

    if output_format == "structured":
        return None
    if output_format == "markdown":
        return format_markdown(design_system)
    return format_ascii_box(design_system)
