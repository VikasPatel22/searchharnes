"""Data models and type definitions for WebHarness."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass
class SearchResult:
    """Represents a single verified web search result."""
    title: str
    url: str
    snippet: str
    source_engine: str = "auto"
    score: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "source_engine": self.source_engine,
            "score": self.score,
        }


@dataclass
class ScrapeResult:
    """Represents the clean extracted Markdown output of a webpage."""
    url: str
    title: str
    markdown: str
    token_estimate: int
    char_count: int
    status_code: int = 200
    links: List[str] = field(default_factory=list)
    headings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "url": self.url,
            "title": self.title,
            "markdown": self.markdown,
            "token_estimate": self.token_estimate,
            "char_count": self.char_count,
            "status_code": self.status_code,
            "links_count": len(self.links),
            "headings_count": len(self.headings),
        }


@dataclass
class CrawlResult:
    """Represents the aggregated result of a recursive domain crawl."""
    start_url: str
    pages: List[ScrapeResult] = field(default_factory=list)
    total_pages: int = 0
    duration_s: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "start_url": self.start_url,
            "total_pages": self.total_pages,
            "duration_s": round(self.duration_s, 3),
            "pages": [p.to_dict() for p in self.pages],
        }


@dataclass
class GroundedResult:
    """Represents a search-grounded, fact-audited, and certified response."""
    query: str
    candidate_answer: str
    certified_answer: str
    is_grounded: bool
    grounding_score: float
    violations: List[str] = field(default_factory=list)
    sources: List[SearchResult] = field(default_factory=list)
    audit_latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "certified_answer": self.certified_answer,
            "is_grounded": self.is_grounded,
            "grounding_score": round(self.grounding_score, 4),
            "violations": self.violations,
            "violations_count": len(self.violations),
            "sources": [s.to_dict() for s in self.sources],
            "audit_latency_ms": round(self.audit_latency_ms, 2),
        }
