"""Concurrent Domain & Documentation Crawler for AI Agents.

Recursively discovers and converts documentation pages into structured
Markdown within domain bounds using standard library ThreadPoolExecutor.
"""

from __future__ import annotations
import time
import urllib.parse
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Set, Optional, Dict, Any

from .types import ScrapeResult, CrawlResult
from .scraper import FastScraper


class DomainCrawler:
    """Bounded recursive crawler for documentation and website directories."""

    def __init__(
        self,
        max_depth: int = 1,
        max_pages: int = 8,
        token_budget_per_page: int = 1500,
        max_workers: int = 4,
        timeout: int = 8,
    ):
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.token_budget = token_budget_per_page
        self.max_workers = max_workers
        self.timeout = timeout

    def crawl(self, start_url: str) -> CrawlResult:
        """Execute breadth-first crawl starting at start_url within domain bounds."""
        start_time = time.perf_counter()
        parsed_start = urllib.parse.urlparse(start_url)
        target_domain = parsed_start.netloc.lower()

        visited: Set[str] = set()
        results: List[ScrapeResult] = []

        # Queue contains (url, depth)
        queue: deque = deque([(start_url, 0)])
        visited.add(self._normalize_url(start_url))

        while queue and len(results) < self.max_pages:
            current_batch = []
            while queue and len(current_batch) < self.max_workers and (len(results) + len(current_batch)) < self.max_pages:
                url, depth = queue.popleft()
                if depth <= self.max_depth:
                    current_batch.append((url, depth))

            if not current_batch:
                break

            # Scrape batch concurrently
            with ThreadPoolExecutor(max_workers=len(current_batch)) as executor:
                future_map = {
                    executor.submit(
                        FastScraper.scrape_url,
                        item[0],
                        token_budget=self.token_budget,
                        timeout=self.timeout,
                    ): item
                    for item in current_batch
                }

                for future in as_completed(future_map):
                    url, depth = future_map[future]
                    try:
                        scrape_res = future.result()
                        if scrape_res.status_code == 200:
                            results.append(scrape_res)

                            # Enqueue child links if within depth limit
                            if depth < self.max_depth:
                                for child_link in scrape_res.links:
                                    norm = self._normalize_url(child_link)
                                    parsed_child = urllib.parse.urlparse(norm)

                                    # Stay within same domain and avoid media/archives
                                    if parsed_child.netloc.lower() == target_domain:
                                        if not self._is_binary_link(norm) and norm not in visited:
                                            visited.add(norm)
                                            queue.append((norm, depth + 1))
                    except Exception:
                        continue

        duration = time.perf_counter() - start_time
        return CrawlResult(
            start_url=start_url,
            pages=results,
            total_pages=len(results),
            duration_s=duration,
        )

    def _normalize_url(self, raw_url: str) -> str:
        """Strip query fragments and trailing slashes for deduplication."""
        parsed = urllib.parse.urlparse(raw_url)
        clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        return clean.rstrip("/")

    def _is_binary_link(self, url: str) -> bool:
        """Filter out non-HTML assets (PDF, images, zip, mp4)."""
        lower = url.lower()
        extensions = [
            ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
            ".pdf", ".zip", ".tar", ".gz", ".mp4", ".mp3", ".wav",
            ".exe", ".dmg", ".iso", ".css", ".js",
        ]
        return any(lower.endswith(ext) for ext in extensions)
