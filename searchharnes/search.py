"""Subscription-Free, Zero-Dependency Search Engine for AI Agents.

Supports DuckDuckGo, SearXNG, and Wikipedia with automatic cascade failover.
Zero API keys, zero rate-limit lockouts, and 100% pure standard library.
"""

from __future__ import annotations
import re
import json
import urllib.request
import urllib.parse
from html.parser import HTMLParser
from typing import List, Dict, Any, Optional

from .types import SearchResult

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Standard public SearXNG instances for distributed meta-search
SEARXNG_INSTANCES = [
    "https://searx.be",
    "https://search.ononoki.org",
    "https://searxng.site",
]


class _DDGHTMLParser(HTMLParser):
    """Fast in-memory parser for DuckDuckGo HTML results."""

    def __init__(self):
        super().__init__()
        self.results: List[SearchResult] = []
        self._in_result_title = False
        self._in_result_snippet = False
        self._current_title = []
        self._current_snippet = []
        self._current_url = ""

    def handle_starttag(self, tag: str, attrs: list):
        attr_dict = dict(attrs)
        tag_class = attr_dict.get("class", "")

        # Target link
        if tag == "a" and "result__url" in tag_class:
            href = attr_dict.get("href", "")
            self._current_url = self._extract_clean_url(href)

        if tag == "a" and "result__snippet" in tag_class:
            self._in_result_snippet = True
            href = attr_dict.get("href", "")
            if not self._current_url and href:
                self._current_url = self._extract_clean_url(href)

        if tag == "a" and "result__title" in tag_class:
            self._in_result_title = True
            href = attr_dict.get("href", "")
            if href:
                self._current_url = self._extract_clean_url(href)

        if tag == "a" and "result__a" in tag_class:
            self._in_result_title = True
            href = attr_dict.get("href", "")
            if href:
                self._current_url = self._extract_clean_url(href)

        if tag == "td" and "result-snippet" in tag_class:
            self._in_result_snippet = True

    def handle_endtag(self, tag: str):
        if tag == "a" and self._in_result_title:
            self._in_result_title = False

        if (tag in ("a", "td", "div")) and self._in_result_snippet:
            self._in_result_snippet = False

            # If we accumulated a full result, store it
            title_text = " ".join("".join(self._current_title).split()).strip()
            snippet_text = " ".join("".join(self._current_snippet).split()).strip()

            if title_text and self._current_url:
                self.results.append(
                    SearchResult(
                        title=title_text,
                        url=self._current_url,
                        snippet=snippet_text,
                        source_engine="duckduckgo",
                    )
                )
                self._current_title = []
                self._current_snippet = []
                self._current_url = ""

    def handle_data(self, data: str):
        if self._in_result_title:
            self._current_title.append(data)
        elif self._in_result_snippet:
            self._current_snippet.append(data)

    def _extract_clean_url(self, raw_href: str) -> str:
        """Extract un-redirected target URL from DuckDuckGo wrapper."""
        if "uddg=" in raw_href:
            try:
                parsed = urllib.parse.urlparse(raw_href)
                query_params = urllib.parse.parse_qs(parsed.query)
                if "uddg" in query_params:
                    return query_params["uddg"][0]
            except Exception:
                pass
        if raw_href.startswith("//"):
            return "https:" + raw_href
        return raw_href


class DDGEngine:
    """DuckDuckGo Free Search Engine."""

    @staticmethod
    def search(query: str, max_results: int = 5, timeout: int = 6) -> List[SearchResult]:
        url = "https://html.duckduckgo.com/html/"
        data = urllib.parse.urlencode({"q": query, "b": ""}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Referer": "https://html.duckduckgo.com/",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                html_content = response.read().decode("utf-8", errors="replace")

            parser = _DDGHTMLParser()
            parser.feed(html_content)
            results = parser.results[:max_results]
            return results
        except Exception:
            return []


class SearXNGEngine:
    """Public Distributed SearXNG Meta-Search Engine."""

    @staticmethod
    def search(query: str, max_results: int = 5, timeout: int = 6) -> List[SearchResult]:
        encoded = urllib.parse.quote(query)

        for base_url in SEARXNG_INSTANCES:
            endpoint = f"{base_url}/search?q={encoded}&format=json&language=auto"
            req = urllib.request.Request(
                endpoint,
                headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 200:
                        raw = json.loads(resp.read().decode("utf-8"))
                        items = raw.get("results", [])
                        results = []
                        for item in items[:max_results]:
                            title = item.get("title", "").strip()
                            url = item.get("url", "").strip()
                            snippet = item.get("content", "").strip()
                            if title and url:
                                results.append(
                                    SearchResult(
                                        title=title,
                                        url=url,
                                        snippet=snippet,
                                        source_engine="searxng",
                                    )
                                )
                        if results:
                            return results
            except Exception:
                continue

        return []


class WikipediaEngine:
    """Wikipedia Free Knowledge API Engine."""

    @staticmethod
    def search(query: str, max_results: int = 3, timeout: int = 5) -> List[SearchResult]:
        encoded = urllib.parse.quote(query)
        endpoint = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={encoded}&format=json&utf8=1"
        )
        req = urllib.request.Request(
            endpoint,
            headers={"User-Agent": f"WebHarness/0.1.0 ({_USER_AGENT})"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                search_items = data.get("query", {}).get("search", [])
                results = []
                for item in search_items[:max_results]:
                    title = item.get("title", "")
                    clean_snippet = re.sub(r"<[^>]+>", "", item.get("snippet", ""))
                    page_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
                    results.append(
                        SearchResult(
                            title=title,
                            url=page_url,
                            snippet=clean_snippet,
                            source_engine="wikipedia",
                        )
                    )
                return results
        except Exception:
            return []


class SearchOrchestrator:
    """Central Search Controller with Automatic Failover Cascade."""

    def __init__(self, default_engine: str = "auto", timeout: int = 6):
        self.default_engine = default_engine
        self.timeout = timeout

    def search(
        self,
        query: str,
        max_results: int = 5,
        engine: Optional[str] = None,
    ) -> List[SearchResult]:
        """Execute web search with automated multi-engine failover cascade."""
        eng = (engine or self.default_engine).lower().strip()

        if eng == "duckduckgo":
            res = DDGEngine.search(query, max_results=max_results, timeout=self.timeout)
            if res:
                return res

        if eng == "searxng":
            res = SearXNGEngine.search(query, max_results=max_results, timeout=self.timeout)
            if res:
                return res

        if eng == "wikipedia":
            return WikipediaEngine.search(query, max_results=max_results, timeout=self.timeout)

        # "auto" cascade: DDG -> SearXNG -> Wikipedia
        res = DDGEngine.search(query, max_results=max_results, timeout=self.timeout)
        if res:
            return res

        res = SearXNGEngine.search(query, max_results=max_results, timeout=self.timeout)
        if res:
            return res

        return WikipediaEngine.search(query, max_results=max_results, timeout=self.timeout)
