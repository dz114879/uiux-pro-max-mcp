"""Structured MCP tool output models used for schema generation and contract stability."""

from __future__ import annotations

from typing import Literal, NotRequired, TypeAlias, TypedDict

OutputFormat: TypeAlias = Literal["structured", "markdown", "ascii"]
ToolCategory: TypeAlias = Literal["read", "write", "maintenance"]
SearchResultRow: TypeAlias = dict[str, str]
DecisionRules: TypeAlias = dict[str, str]


class ToolDescriptor(TypedDict):
    """Static metadata describing an MCP tool."""

    name: str
    category: ToolCategory
    description: str


class ResourceDescriptor(TypedDict):
    """Static metadata describing an MCP resource."""

    uri: str
    name: str
    mime_type: str
    description: str


class CatalogDescriptor(TypedDict):
    """Metadata describing the packaged asset catalog and its source-of-truth."""

    manifest_file: str
    manifest_generated_at: str | None
    source_of_truth: str
    stack_count: int
    domain_count: int
    template_count: int
    template_platform_count: int


class FileMetadata(TypedDict):
    """Metadata about a packaged CSV or reasoning file."""

    file: str
    path: str
    exists: bool
    row_count: int


class SourceDescriptor(TypedDict):
    """Describes the data source used to answer a search request."""

    file: str
    path: str


class SearchDiagnostics(TypedDict):
    """Search-engine diagnostics returned with successful search queries."""

    cache_state: Literal["hit", "miss", "reload"]
    cache_hit: bool
    row_count: int
    index_loaded_at: str
    index_build_duration_ms: float
    query_duration_ms: float
    file_mtime_ns: int


class KnowledgeSearchOutput(TypedDict):
    """Structured response for the domain-aware knowledge search tool."""

    kind: Literal["knowledge_search"]
    query: str
    requested_domain: str | None
    domain: str
    max_results: int
    count: int
    results: list[SearchResultRow]
    source: SourceDescriptor
    diagnostics: SearchDiagnostics


class StackGuidelineSearchOutput(TypedDict):
    """Structured response for the stack-guideline search tool."""

    kind: Literal["stack_guideline_search"]
    domain: Literal["stack"]
    stack: str
    query: str
    max_results: int
    count: int
    results: list[SearchResultRow]
    source: SourceDescriptor
    diagnostics: SearchDiagnostics


class DesignPatternOutput(TypedDict):
    """Pattern and IA recommendations for a design system."""

    name: str
    sections: str
    section_list: list[str]
    cta_placement: str
    color_strategy: str
    conversion: str


class DesignStyleOutput(TypedDict):
    """Stylistic recommendation summary for a design system."""

    name: str
    type: str
    effects: str
    keywords: str
    best_for: str
    performance: str
    accessibility: str


class DesignColorOutput(TypedDict):
    """Color-token recommendations for a design system."""

    primary: str
    secondary: str
    cta: str
    background: str
    text: str
    notes: str


class DesignTypographyOutput(TypedDict):
    """Typography recommendations for a design system."""

    heading: str
    body: str
    mood: str
    best_for: str
    google_fonts_url: str
    css_import: str


class StructuredDesignSystemOutput(TypedDict):
    """Normalized structured design-system payload."""

    project_name: str
    category: str
    pattern: DesignPatternOutput
    style: DesignStyleOutput
    colors: DesignColorOutput
    typography: DesignTypographyOutput
    key_effects: str
    anti_patterns: str
    decision_rules: DecisionRules
    severity: str


class DesignSystemGenerationDiagnostics(TypedDict):
    """Runtime metadata produced during a design-system generation request."""

    generation_count: int
    last_generation_at: str | None
    last_generation_duration_ms: float


class GeneratedDesignSystemOutput(StructuredDesignSystemOutput):
    """Response for read-only design-system generation requests."""

    query: str
    output_format: OutputFormat
    rendered: str | None
    diagnostics: DesignSystemGenerationDiagnostics


class WriteDesignSystemFilesOutput(TypedDict):
    """Response for persisted design-system generation requests."""

    status: Literal["success"]
    design_system_dir: str
    created_files: list[str]
    overwritten_files: list[str]
    created_directories: list[str]
    page: str | None
    overwrite: bool
    output_dir: str
    workspace_root: str
    design_system: StructuredDesignSystemOutput


class SearchPreloadIndexEntry(TypedDict):
    """A successfully preloaded search index."""

    kind: Literal["domain", "stack"]
    name: str
    file: str
    path: str
    cache_state: Literal["hit", "miss", "reload"]
    row_count: int
    loaded_at: str
    build_duration_ms: float


class SearchPreloadFailure(TypedDict):
    """A search index that could not be preloaded."""

    kind: Literal["domain", "stack"]
    name: str
    file: str
    path: str
    reason: str


class SearchRefreshOutput(TypedDict):
    """Response returned when search indexes are preloaded or refreshed."""

    status: Literal["success", "partial"]
    include_stacks: bool
    force_reload: bool
    preloaded_count: int
    failed_count: int
    duration_ms: float
    indexes: list[SearchPreloadIndexEntry]
    failed: list[SearchPreloadFailure]


class SearchCacheIndexEntry(TypedDict):
    """Diagnostic view of an in-memory search index cache entry."""

    cache_key: str
    path: str
    row_count: int
    search_cols: list[str]
    loaded_at: str
    build_duration_ms: float
    file_size: int
    file_mtime_ns: int


class SearchCacheOutput(TypedDict):
    """Search cache diagnostics exposed to MCP clients."""

    started_at: str
    hits: int
    misses: int
    reloads: int
    queries: int
    preload_runs: int
    last_query_at: str | None
    last_query_duration_ms: float
    last_preload_at: str | None
    last_preload_duration_ms: float
    entry_count: int
    indexes: list[SearchCacheIndexEntry]


class DesignSystemWarmupOutput(TypedDict):
    """Warmup result for design-system reasoning data."""

    status: Literal["success"]
    force_reload: bool
    reasoning_rule_count: int
    warmup_completed_at: str
    warmup_duration_ms: float
    generator_initialized_at: str


class DesignSystemRuntimeOutput(TypedDict):
    """Live design-system runtime diagnostics."""

    generator_initialized_at: str
    warmup_completed_at: str | None
    warmup_duration_ms: float
    reasoning_rule_count: int
    generation_count: int
    last_generation_at: str | None
    last_generation_duration_ms: float
    search_domains: list[str]


class StartupErrorInfo(TypedDict):
    """Error details captured during startup preloading."""

    type: str
    message: str


class StartupState(TypedDict):
    """Server startup preload status reported via diagnostics."""

    preload_enabled: bool
    started_at: str
    status: Literal["skipped", "success", "failed"]
    completed_at: str
    message: NotRequired[str]
    duration_ms: NotRequired[float]
    search: NotRequired[SearchRefreshOutput]
    design_system: NotRequired[DesignSystemWarmupOutput]
    error: NotRequired[StartupErrorInfo]


class RefreshRuntimeOutput(TypedDict):
    """Response returned by the cache-refresh maintenance tool."""

    status: Literal["success"]
    force_reload: bool
    include_stacks: bool
    refreshed_at: str
    search: SearchRefreshOutput
    design_system: DesignSystemWarmupOutput


class EnvironmentVariableOutput(TypedDict):
    """Environment variables relevant to runtime behavior."""

    workspace_root_env_var: str
    log_level_env_var: str
    preload_cache_env_var: str


class MetadataOutput(TypedDict):
    """Capability discovery payload for MCP clients."""

    package_version: str
    server_name: str
    package_root: str
    data_dir: str
    workspace_root: str
    domains: list[str]
    stacks: list[str]
    output_formats: list[OutputFormat]
    tools: list[ToolDescriptor]
    resources: list[ResourceDescriptor]
    domain_files: dict[str, FileMetadata]
    catalog: CatalogDescriptor
    stack_files: dict[str, FileMetadata]
    template_files: dict[str, FileMetadata]
    reasoning_file: FileMetadata


class DiagnosticsOutput(TypedDict):
    """Runtime diagnostics payload for MCP clients."""

    package_version: str
    server_name: str
    workspace_root: str
    python_version: str
    platform: str
    startup: StartupState
    last_refresh: RefreshRuntimeOutput | None
    search_cache: SearchCacheOutput
    design_system_runtime: DesignSystemRuntimeOutput
    resources: list[ResourceDescriptor]
    tools: list[ToolDescriptor]
    environment: EnvironmentVariableOutput


__all__ = [
    "CatalogDescriptor",
    "DesignColorOutput",
    "DesignPatternOutput",
    "DesignStyleOutput",
    "DesignSystemGenerationDiagnostics",
    "DesignSystemRuntimeOutput",
    "DesignSystemWarmupOutput",
    "DesignTypographyOutput",
    "DiagnosticsOutput",
    "EnvironmentVariableOutput",
    "FileMetadata",
    "GeneratedDesignSystemOutput",
    "KnowledgeSearchOutput",
    "MetadataOutput",
    "OutputFormat",
    "RefreshRuntimeOutput",
    "ResourceDescriptor",
    "SearchCacheIndexEntry",
    "SearchCacheOutput",
    "SearchDiagnostics",
    "SearchPreloadFailure",
    "SearchPreloadIndexEntry",
    "SearchRefreshOutput",
    "SearchResultRow",
    "SourceDescriptor",
    "StackGuidelineSearchOutput",
    "StartupErrorInfo",
    "StartupState",
    "StructuredDesignSystemOutput",
    "ToolCategory",
    "ToolDescriptor",
    "WriteDesignSystemFilesOutput",
]
