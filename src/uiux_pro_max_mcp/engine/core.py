#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UI/UX Pro Max Core - BM25 search engine for UI/UX style guides."""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from math import log
from pathlib import Path
from threading import RLock
from time import perf_counter
from typing import Any

from ..catalog import DOMAIN_CONFIG, STACK_CONFIG
from ..config import DATA_DIR

# ============ CONFIGURATION ============
MAX_RESULTS = 3
CSV_CONFIG = DOMAIN_CONFIG
AVAILABLE_STACKS = list(STACK_CONFIG.keys())


# ============ SEARCH CACHE ============
@dataclass(slots=True)
class SearchIndexEntry:
    """Cached BM25 search index for a single CSV file."""

    cache_key: str
    filepath: Path
    search_cols: tuple[str, ...]
    data: list[dict[str, str]]
    documents: list[str]
    bm25: "BM25"
    row_count: int
    file_size: int
    file_mtime_ns: int
    loaded_at: str
    build_duration_ms: float

    def is_fresh(self) -> bool:
        stat = self.filepath.stat()
        return stat.st_size == self.file_size and stat.st_mtime_ns == self.file_mtime_ns


_CACHE_LOCK = RLock()
_SEARCH_INDEX_CACHE: dict[str, SearchIndexEntry] = {}
_SEARCH_RUNTIME_METRICS: dict[str, Any] = {
    "started_at": datetime.now(timezone.utc).isoformat(),
    "hits": 0,
    "misses": 0,
    "reloads": 0,
    "queries": 0,
    "preload_runs": 0,
    "last_query_at": None,
    "last_query_duration_ms": 0.0,
    "last_preload_at": None,
    "last_preload_duration_ms": 0.0,
}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_data_dir(data_dir: Path | None = None) -> Path:
    return data_dir or DATA_DIR


# ============ BM25 IMPLEMENTATION ============
class BM25:
    """BM25 ranking algorithm for text search."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.corpus: list[list[str]] = []
        self.doc_lengths: list[int] = []
        self.avgdl = 0.0
        self.idf: dict[str, float] = {}
        self.doc_freqs: defaultdict[str, int] = defaultdict(int)
        self.N = 0

    def tokenize(self, text: str) -> list[str]:
        """Lowercase, split, remove punctuation, filter short words."""

        text = re.sub(r"[^\w\s]", " ", str(text).lower())
        return [word for word in text.split() if len(word) > 2]

    def fit(self, documents: list[str]) -> None:
        """Build BM25 index from documents."""

        self.corpus = [self.tokenize(doc) for doc in documents]
        self.N = len(self.corpus)
        if self.N == 0:
            return
        self.doc_lengths = [len(doc) for doc in self.corpus]
        self.avgdl = sum(self.doc_lengths) / self.N

        for doc in self.corpus:
            seen = set()
            for word in doc:
                if word not in seen:
                    self.doc_freqs[word] += 1
                    seen.add(word)

        for word, freq in self.doc_freqs.items():
            self.idf[word] = log((self.N - freq + 0.5) / (freq + 0.5) + 1)

    def score(self, query: str) -> list[tuple[int, float]]:
        """Score all documents against query."""

        query_tokens = self.tokenize(query)
        scores: list[tuple[int, float]] = []
        normalized_avgdl = self.avgdl or 1.0

        for idx, doc in enumerate(self.corpus):
            score = 0.0
            doc_len = self.doc_lengths[idx] if idx < len(self.doc_lengths) else 0
            term_freqs: defaultdict[str, int] = defaultdict(int)
            for word in doc:
                term_freqs[word] += 1

            for token in query_tokens:
                if token in self.idf:
                    tf = term_freqs[token]
                    idf = self.idf[token]
                    numerator = tf * (self.k1 + 1)
                    denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / normalized_avgdl)
                    if denominator > 0:
                        score += idf * numerator / denominator

            scores.append((idx, score))

        return sorted(scores, key=lambda item: item[1], reverse=True)


# ============ SEARCH FUNCTIONS ============
def _load_csv(filepath: Path) -> list[dict[str, str]]:
    """Load CSV and return list of dicts."""

    with open(filepath, "r", encoding="utf-8") as file_handle:
        return list(csv.DictReader(file_handle))


def _build_cache_key(filepath: Path, search_cols: list[str] | tuple[str, ...]) -> str:
    return f"{filepath.resolve(strict=False).as_posix()}::{','.join(search_cols)}"


def _build_search_index(filepath: Path, search_cols: list[str] | tuple[str, ...]) -> SearchIndexEntry:
    build_started_at = perf_counter()
    data = _load_csv(filepath)
    documents = [" ".join(str(row.get(col, "")) for col in search_cols) for row in data]
    bm25 = BM25()
    bm25.fit(documents)
    stat = filepath.stat()
    return SearchIndexEntry(
        cache_key=_build_cache_key(filepath, search_cols),
        filepath=filepath,
        search_cols=tuple(search_cols),
        data=data,
        documents=documents,
        bm25=bm25,
        row_count=len(data),
        file_size=stat.st_size,
        file_mtime_ns=stat.st_mtime_ns,
        loaded_at=_utcnow_iso(),
        build_duration_ms=round((perf_counter() - build_started_at) * 1000, 3),
    )


def _get_or_build_search_index(
    filepath: Path,
    search_cols: list[str] | tuple[str, ...],
    *,
    force_reload: bool = False,
) -> tuple[SearchIndexEntry, str]:
    cache_key = _build_cache_key(filepath, search_cols)

    with _CACHE_LOCK:
        cached_entry = _SEARCH_INDEX_CACHE.get(cache_key)
        if cached_entry is not None and not force_reload:
            try:
                if cached_entry.is_fresh():
                    _SEARCH_RUNTIME_METRICS["hits"] += 1
                    return cached_entry, "hit"
            except FileNotFoundError:
                cached_entry = None

        cache_state = "miss" if cached_entry is None else "reload"
        if cache_state == "miss":
            _SEARCH_RUNTIME_METRICS["misses"] += 1
        else:
            _SEARCH_RUNTIME_METRICS["reloads"] += 1

    built_entry = _build_search_index(filepath, search_cols)
    with _CACHE_LOCK:
        _SEARCH_INDEX_CACHE[cache_key] = built_entry
    return built_entry, cache_state


def _record_query_metrics(duration_ms: float) -> None:
    with _CACHE_LOCK:
        _SEARCH_RUNTIME_METRICS["queries"] += 1
        _SEARCH_RUNTIME_METRICS["last_query_at"] = _utcnow_iso()
        _SEARCH_RUNTIME_METRICS["last_query_duration_ms"] = round(duration_ms, 3)


def _search_csv(filepath: Path, search_cols: list[str], output_cols: list[str], query: str, max_results: int) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Core search function using cached BM25 indexes."""

    if not filepath.exists():
        return [], {
            "cache_state": "unavailable",
            "cache_hit": False,
            "row_count": 0,
            "index_loaded_at": None,
            "index_build_duration_ms": 0.0,
            "query_duration_ms": 0.0,
        }

    query_started_at = perf_counter()
    entry, cache_state = _get_or_build_search_index(filepath, search_cols)
    ranked = entry.bm25.score(query)

    results: list[dict[str, str]] = []
    for idx, score in ranked[:max_results]:
        if score > 0:
            row = entry.data[idx]
            results.append({col: row.get(col, "") for col in output_cols if col in row})

    query_duration_ms = round((perf_counter() - query_started_at) * 1000, 3)
    _record_query_metrics(query_duration_ms)
    return results, {
        "cache_state": cache_state,
        "cache_hit": cache_state == "hit",
        "row_count": entry.row_count,
        "index_loaded_at": entry.loaded_at,
        "index_build_duration_ms": entry.build_duration_ms,
        "query_duration_ms": query_duration_ms,
        "file_mtime_ns": entry.file_mtime_ns,
    }


def preload_search_indices(
    *, include_stacks: bool = True, force_reload: bool = False, data_dir: Path | None = None
) -> dict[str, Any]:
    """Preload all supported search indexes into memory for faster repeated queries."""

    preload_started_at = perf_counter()
    resolved_data_dir = _resolve_data_dir(data_dir)
    indexes: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    for domain, config in sorted(CSV_CONFIG.items()):
        filepath = resolved_data_dir / config["file"]
        if not filepath.exists():
            failed.append(
                {
                    "kind": "domain",
                    "name": domain,
                    "file": config["file"],
                    "path": filepath.as_posix(),
                    "reason": "file_not_found",
                }
            )
            continue

        entry, cache_state = _get_or_build_search_index(filepath, config["search_cols"], force_reload=force_reload)
        indexes.append(
            {
                "kind": "domain",
                "name": domain,
                "file": config["file"],
                "path": filepath.as_posix(),
                "cache_state": cache_state,
                "row_count": entry.row_count,
                "loaded_at": entry.loaded_at,
                "build_duration_ms": entry.build_duration_ms,
            }
        )

    if include_stacks:
        for stack, config in sorted(STACK_CONFIG.items()):
            filepath = resolved_data_dir / config["file"]
            if not filepath.exists():
                failed.append(
                    {
                        "kind": "stack",
                        "name": stack,
                        "file": config["file"],
                        "path": filepath.as_posix(),
                        "reason": "file_not_found",
                    }
                )
                continue

            entry, cache_state = _get_or_build_search_index(filepath, config["search_cols"], force_reload=force_reload)
            indexes.append(
                {
                    "kind": "stack",
                    "name": stack,
                    "file": config["file"],
                    "path": filepath.as_posix(),
                    "cache_state": cache_state,
                    "row_count": entry.row_count,
                    "loaded_at": entry.loaded_at,
                    "build_duration_ms": entry.build_duration_ms,
                }
            )

    duration_ms = round((perf_counter() - preload_started_at) * 1000, 3)
    with _CACHE_LOCK:
        _SEARCH_RUNTIME_METRICS["preload_runs"] += 1
        _SEARCH_RUNTIME_METRICS["last_preload_at"] = _utcnow_iso()
        _SEARCH_RUNTIME_METRICS["last_preload_duration_ms"] = duration_ms

    return {
        "status": "success" if not failed else "partial",
        "include_stacks": include_stacks,
        "force_reload": force_reload,
        "preloaded_count": len(indexes),
        "failed_count": len(failed),
        "duration_ms": duration_ms,
        "indexes": indexes,
        "failed": failed,
    }


def get_search_cache_stats() -> dict[str, Any]:
    """Return cache and runtime statistics for diagnostics and observability."""

    with _CACHE_LOCK:
        indexes = [
            {
                "cache_key": cache_key,
                "path": entry.filepath.as_posix(),
                "row_count": entry.row_count,
                "search_cols": list(entry.search_cols),
                "loaded_at": entry.loaded_at,
                "build_duration_ms": entry.build_duration_ms,
                "file_size": entry.file_size,
                "file_mtime_ns": entry.file_mtime_ns,
            }
            for cache_key, entry in sorted(_SEARCH_INDEX_CACHE.items())
        ]
        runtime_metrics = dict(_SEARCH_RUNTIME_METRICS)

    return {
        **runtime_metrics,
        "entry_count": len(indexes),
        "indexes": indexes,
    }


def detect_domain(query: str) -> str:
    """Auto-detect the most relevant domain from query."""

    query_lower = query.lower()

    domain_keywords = {
        "color": ["color", "palette", "hex", "#", "rgb", "token", "semantic", "accent", "destructive", "muted", "foreground"],
        "chart": ["chart", "graph", "visualization", "trend", "bar", "pie", "scatter", "heatmap", "funnel"],
        "landing": ["landing", "page", "cta", "conversion", "hero", "testimonial", "pricing", "section"],
        "product": ["saas", "ecommerce", "e-commerce", "fintech", "healthcare", "gaming", "portfolio", "crypto", "dashboard", "fitness", "restaurant", "hotel", "travel", "music", "education", "learning", "legal", "insurance", "medical", "beauty", "pharmacy", "dental", "pet", "dating", "wedding", "recipe", "delivery", "ride", "booking", "calendar", "timer", "tracker", "diary", "note", "chat", "messenger", "crm", "invoice", "parking", "transit", "vpn", "alarm", "weather", "sleep", "meditation", "fasting", "habit", "grocery", "meme", "wardrobe", "plant care", "reading", "flashcard", "puzzle", "trivia", "arcade", "photography", "streaming", "podcast", "newsletter", "marketplace", "freelancer", "coworking", "airline", "museum", "theater", "church", "non-profit", "charity", "kindergarten", "daycare", "senior care", "veterinary", "florist", "bakery", "brewery", "construction", "automotive", "real estate", "logistics", "agriculture", "coding bootcamp"],
        "style": ["style", "design", "ui", "minimalism", "glassmorphism", "neumorphism", "brutalism", "dark mode", "flat", "aurora", "prompt", "css", "implementation", "variable", "checklist", "tailwind"],
        "ux": ["ux", "usability", "accessibility", "wcag", "touch", "scroll", "animation", "keyboard", "navigation", "mobile"],
        "typography": ["font pairing", "typography pairing", "heading font", "body font"],
        "google-fonts": ["google font", "font family", "font weight", "font style", "variable font", "noto", "font for", "find font", "font subset", "font language", "monospace font", "serif font", "sans serif font", "display font", "handwriting font", "font", "typography", "serif", "sans"],
        "icons": ["icon", "icons", "lucide", "heroicons", "symbol", "glyph", "pictogram", "svg icon"],
        "react": ["react", "next.js", "nextjs", "suspense", "memo", "usecallback", "useeffect", "rerender", "bundle", "waterfall", "barrel", "dynamic import", "rsc", "server component"],
        "web": ["aria", "focus", "outline", "semantic", "virtualize", "autocomplete", "form", "input type", "preconnect"],
    }

    scores = {
        domain: sum(1 for keyword in keywords if re.search(r"\b" + re.escape(keyword) + r"\b", query_lower))
        for domain, keywords in domain_keywords.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "style"


def search(
    query: str, domain: str | None = None, max_results: int = MAX_RESULTS, data_dir: Path | None = None
) -> dict[str, Any]:
    """Main search function with auto-domain detection and cache diagnostics."""

    if domain is None:
        domain = detect_domain(query)

    config = CSV_CONFIG.get(domain, CSV_CONFIG["style"])
    filepath = _resolve_data_dir(data_dir) / config["file"]

    if not filepath.exists():
        return {"error": f"File not found: {filepath}", "domain": domain}

    results, diagnostics = _search_csv(filepath, config["search_cols"], config["output_cols"], query, max_results)
    return {
        "domain": domain,
        "query": query,
        "file": config["file"],
        "count": len(results),
        "results": results,
        "diagnostics": diagnostics,
    }


def search_stack(
    query: str, stack: str, max_results: int = MAX_RESULTS, data_dir: Path | None = None
) -> dict[str, Any]:
    """Search stack-specific guidelines with cache diagnostics."""

    if stack not in STACK_CONFIG:
        return {"error": f"Unknown stack: {stack}. Available: {', '.join(AVAILABLE_STACKS)}"}

    config = STACK_CONFIG[stack]
    filepath = _resolve_data_dir(data_dir) / config["file"]

    if not filepath.exists():
        return {"error": f"Stack file not found: {filepath}", "stack": stack}

    results, diagnostics = _search_csv(filepath, config["search_cols"], config["output_cols"], query, max_results)
    return {
        "domain": "stack",
        "stack": stack,
        "query": query,
        "file": config["file"],
        "count": len(results),
        "results": results,
        "diagnostics": diagnostics,
    }
