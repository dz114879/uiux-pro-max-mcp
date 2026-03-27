"""Import-friendly engine exports reused from the original UI UX Pro Max source."""

from ..catalog import AVAILABLE_DOMAINS, AVAILABLE_STACKS, DOMAIN_CONFIG, STACK_CONFIG
from .core import CSV_CONFIG, MAX_RESULTS, get_search_cache_stats, preload_search_indices, search, search_stack
from .design_system import (
    DesignSystemGenerator,
    format_ascii_box,
    format_markdown,
    format_master_md,
    format_page_override_md,
    generate_design_system,
    persist_design_system,
)

__all__ = [
    "AVAILABLE_DOMAINS",
    "AVAILABLE_STACKS",
    "CSV_CONFIG",
    "DOMAIN_CONFIG",
    "STACK_CONFIG",
    "MAX_RESULTS",
    "get_search_cache_stats",
    "preload_search_indices",
    "search",
    "search_stack",
    "DesignSystemGenerator",
    "format_ascii_box",
    "format_markdown",
    "format_master_md",
    "format_page_override_md",
    "generate_design_system",
    "persist_design_system",
]
