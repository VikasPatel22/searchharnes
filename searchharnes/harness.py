"""Master WebHarness Controller.

Unified orchestrator combining subscription-free web search,
local Firecrawl-killer markdown scraping, recursive crawling,
and automated GroundAnchor factuality verification for AI agents.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Union

from .types import SearchResult, ScrapeResult, CrawlResult, GroundedResult
from .search import SearchOrchestrator
from .scraper import FastScraper
from .crawler import DomainCrawler
from .grounding import GroundingAuditor
from .agent_tools import AGENT_TOOL_SCHEMAS, execute_agent_tool


class SearchHarnes:
    """Enterprise-grade, zero-dependency Web Search & Extraction Cockpit for AI Agents."""

    def __init__(self, default_engine: str = "auto", timeout: int = 6):
        self.orchestrator = SearchOrchestrator(default_engine=default_engine, timeout=timeout)
        self.timeout = timeout

    def search(
        self,
        query: str,
        max_results: int = 5,
        engine: Optional[str] = None,
    ) -> List[SearchResult]:
        """Search the live web with zero API keys and automatic engine cascade."""
        return self.orchestrator.search(query, max_results=max_results, engine=engine)

    def scrape(
        self,
        url: str,
        token_budget: Optional[int] = 2000,
        use_jina_fallback: bool = True,
    ) -> ScrapeResult:
        """Fetch URL and extract clean, token-efficient GitHub Flavored Markdown."""
        return FastScraper.scrape_url(
            url,
            token_budget=token_budget,
            timeout=self.timeout,
            use_jina_fallback=use_jina_fallback,
        )

    def scrape_html(
        self,
        html_content: str,
        base_url: str = "",
        token_budget: Optional[int] = None,
    ) -> ScrapeResult:
        """Convert raw HTML string into clean Markdown in-memory (<1ms)."""
        return FastScraper.scrape_html(
            html_content,
            base_url=base_url,
            token_budget=token_budget,
        )

    def crawl(
        self,
        start_url: str,
        max_depth: int = 1,
        max_pages: int = 6,
        token_budget_per_page: int = 1500,
        max_workers: int = 4,
    ) -> CrawlResult:
        """Recursively crawl documentation links within domain bounds."""
        crawler = DomainCrawler(
            max_depth=max_depth,
            max_pages=max_pages,
            token_budget_per_page=token_budget_per_page,
            max_workers=max_workers,
            timeout=self.timeout,
        )
        return crawler.crawl(start_url)

    def audit(
        self,
        sources: Union[List[SearchResult], List[str], str],
        candidate_answer: str,
        threshold: float = 0.75,
    ) -> GroundedResult:
        """Audit an LLM candidate response against retrieved sources in sub-10ms."""
        return GroundingAuditor.audit_response(
            sources=sources,
            candidate_answer=candidate_answer,
            threshold=threshold,
        )

    def grounded_search(
        self,
        query: str,
        candidate_answer: str,
        max_results: int = 5,
        threshold: float = 0.75,
    ) -> GroundedResult:
        """Search the web and certify the candidate response with GroundAnchor."""
        sources = self.search(query, max_results=max_results)
        res = self.audit(sources, candidate_answer, threshold=threshold)
        res.query = query
        return res

    def get_agent_tools(self) -> List[Dict[str, Any]]:
        """Return drop-in JSON function calling schemas for LLM agents."""
        return AGENT_TOOL_SCHEMAS

    def execute_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool call by name and return serializable JSON dictionary."""
        return execute_agent_tool(name, arguments, search_engine=self.orchestrator)


# Alias for backward compatibility
WebHarness = SearchHarnes
