"""SearchHarnes: Subscription-Free Web Search, Markdown Scraper & GroundAnchor Audit Engine for AI Agents."""

from __future__ import annotations

from .harness import SearchHarnes, WebHarness
from .types import SearchResult, ScrapeResult, CrawlResult, GroundedResult
from .search import SearchOrchestrator, DDGEngine, SearXNGEngine, WikipediaEngine
from .scraper import FastScraper
from .crawler import DomainCrawler
from .grounding import GroundingAuditor
from .agent_tools import AGENT_TOOL_SCHEMAS, execute_agent_tool

__version__ = "0.1.0"
__author__ = "SearchHarnes Core Team"
__license__ = "MIT"

__all__ = [
    "SearchHarnes",
    "WebHarness",
    "SearchResult",
    "ScrapeResult",
    "CrawlResult",
    "GroundedResult",
    "SearchOrchestrator",
    "DDGEngine",
    "SearXNGEngine",
    "WikipediaEngine",
    "FastScraper",
    "DomainCrawler",
    "GroundingAuditor",
    "AGENT_TOOL_SCHEMAS",
    "execute_agent_tool",
]
