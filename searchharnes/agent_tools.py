"""AI Agent Tool Definitions & Function Calling Adapters for WebHarness.

Drop-in tool schemas and execution dispatchers compatible with
FrontierHarness, OpenAI, Anthropic Claude, and Gemini agents.
"""

from __future__ import annotations
import json
from typing import Dict, Any, List, Optional, Callable

from .types import SearchResult, ScrapeResult, GroundedResult
from .search import SearchOrchestrator
from .scraper import FastScraper
from .crawler import DomainCrawler
from .grounding import GroundingAuditor


AGENT_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the live web for real-time information, documentation, and technical articles with zero subscription fees.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query string (e.g. 'FastAPI lifespan context manager syntax')",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of search results to return (default: 5)",
                        "default": 5,
                    },
                    "engine": {
                        "type": "string",
                        "description": "Search engine to use: 'auto', 'duckduckgo', 'searxng', 'wikipedia' (default: 'auto')",
                        "enum": ["auto", "duckduckgo", "searxng", "wikipedia"],
                        "default": "auto",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_scrape",
            "description": "Fetch any webpage and extract clean, token-efficient GitHub Flavored Markdown (stripping scripts, ads, cookie banners, and navbars).",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The target website URL to scrape (e.g. 'https://docs.python.org/3/')",
                    },
                    "token_budget": {
                        "type": "integer",
                        "description": "Maximum token limit for the extracted markdown to avoid context pollution (default: 2000)",
                        "default": 2000,
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_crawl",
            "description": "Recursively crawl documentation links within a website domain and return structured Markdown pages.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_url": {
                        "type": "string",
                        "description": "The root URL to begin crawling from",
                    },
                    "max_depth": {
                        "type": "integer",
                        "description": "Maximum link depth to traverse (default: 1)",
                        "default": 1,
                    },
                    "max_pages": {
                        "type": "integer",
                        "description": "Maximum total pages to scrape (default: 5)",
                        "default": 5,
                    },
                },
                "required": ["start_url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grounded_search",
            "description": "Search the web and audit an LLM candidate response against retrieved sources using GroundAnchor to certify 100% zero hallucinations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to verify against",
                    },
                    "candidate_answer": {
                        "type": "string",
                        "description": "The candidate LLM answer to audit for numerical drift and hallucinations",
                    },
                    "threshold": {
                        "type": "number",
                        "description": "Minimum grounding score threshold (default: 0.75)",
                        "default": 0.75,
                    },
                },
                "required": ["query", "candidate_answer"],
            },
        },
    },
]


def execute_agent_tool(
    name: str,
    arguments: Dict[str, Any],
    search_engine: Optional[SearchOrchestrator] = None,
) -> Dict[str, Any]:
    """Execute an agent tool by name and return serializable JSON dictionary."""
    orchestrator = search_engine or SearchOrchestrator()

    if name == "web_search":
        query = arguments.get("query", "")
        max_results = int(arguments.get("max_results", 5))
        engine = arguments.get("engine", "auto")
        results = orchestrator.search(query, max_results=max_results, engine=engine)
        return {
            "query": query,
            "results_count": len(results),
            "results": [r.to_dict() for r in results],
        }

    elif name == "web_scrape":
        url = arguments.get("url", "")
        budget = arguments.get("token_budget", 2000)
        res = FastScraper.scrape_url(url, token_budget=budget)
        return res.to_dict()

    elif name == "web_crawl":
        start_url = arguments.get("start_url", "")
        depth = int(arguments.get("max_depth", 1))
        pages = int(arguments.get("max_pages", 5))
        crawler = DomainCrawler(max_depth=depth, max_pages=pages)
        res = crawler.crawl(start_url)
        return res.to_dict()

    elif name == "grounded_search":
        query = arguments.get("query", "")
        cand = arguments.get("candidate_answer", "")
        thresh = float(arguments.get("threshold", 0.75))

        search_res = orchestrator.search(query, max_results=5)
        audit_res = GroundingAuditor.audit_response(search_res, cand, threshold=thresh)
        audit_res.query = query
        return audit_res.to_dict()

    else:
        return {"error": f"Unknown tool name '{name}'"}
