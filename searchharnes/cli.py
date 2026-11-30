"""Developer CLI interface for WebHarness.

Usage:
    webharness search "query" [--max 5] [--engine auto]
    webharness scrape "https://..." [--budget 2000]
    webharness crawl "https://..." [--depth 1] [--pages 5]
    webharness audit "query" --answer "candidate text"
    webharness benchmark
"""

from __future__ import annotations
import sys
import time
import argparse
from typing import Optional

from .harness import SearchHarnes, WebHarness
from .scraper import FastScraper

# ANSI styling helpers
BOLD = "\033[1m"
RESET = "\033[0m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
MAGENTA = "\033[35m"


def print_banner():
    print(f"\n{BOLD}{CYAN}╔══════════════════════════════════════════════════════════════════════╗{RESET}")
    print(f"{BOLD}{CYAN}║  SearchHarnes v0.1.0 — Free Web Search, Scraper & Grounding Cockpit  ║{RESET}")
    print(f"{BOLD}{CYAN}╚══════════════════════════════════════════════════════════════════════╝{RESET}\n")


def cmd_search(query: str, max_results: int = 5, engine: str = "auto"):
    print_banner()
    print(f"{BOLD}Searching web for:{RESET} {CYAN}{query}{RESET} (engine: {engine})...\n")

    web = SearchHarnes(default_engine=engine)
    start = time.perf_counter()
    results = web.search(query, max_results=max_results, engine=engine)
    elapsed = (time.perf_counter() - start) * 1000

    if not results:
        print(f"{YELLOW}No results found or network timeout.{RESET}\n")
        return

    print(f"{GREEN}✔ Found {len(results)} results in {elapsed:.1f}ms:{RESET}\n")
    for i, r in enumerate(results, 1):
        print(f" {BOLD}{CYAN}[{i}] {r.title}{RESET}")
        print(f"     {DIM}URL:{RESET} {r.url}")
        print(f"     {DIM}Snippet:{RESET} {r.snippet[:200]}...")
        print(f"     {MAGENTA}Source Engine: {r.source_engine}{RESET}\n")


def cmd_scrape(url: str, budget: int = 2000):
    print_banner()
    print(f"{BOLD}Scraping URL:{RESET} {CYAN}{url}{RESET} (token budget: {budget})...\n")

    web = WebHarness()
    start = time.perf_counter()
    res = web.scrape(url, token_budget=budget)
    elapsed = (time.perf_counter() - start) * 1000

    print(f"{GREEN}✔ Scraped '{res.title}' in {elapsed:.1f}ms{RESET}")
    print(f"{DIM}Tokens: ~{res.token_estimate} | Characters: {res.char_count} | Status: {res.status_code}{RESET}\n")
    print(f"{CYAN}--- Extracted Markdown ---{RESET}\n")
    print(res.markdown[:2500])
    if len(res.markdown) > 2500:
        print(f"\n{DIM}... ({len(res.markdown) - 2500} more characters truncated) ...{RESET}")
    print()


def cmd_crawl(url: str, depth: int = 1, pages: int = 5):
    print_banner()
    print(f"{BOLD}Crawling domain:{RESET} {CYAN}{url}{RESET} (max depth: {depth}, max pages: {pages})...\n")

    web = WebHarness()
    res = web.crawl(url, max_depth=depth, max_pages=pages)

    print(f"\n{GREEN}✔ Crawl Complete: {res.total_pages} pages in {res.duration_s:.2f}s{RESET}\n")
    for i, p in enumerate(res.pages, 1):
        print(f" {CYAN}[{i}] {p.title}{RESET} ({p.token_estimate} tokens)")
        print(f"     {DIM}{p.url}{RESET}")
    print()


def cmd_audit(query: str, candidate_answer: str):
    print_banner()
    print(f"{BOLD}Auditing answer against live web query:{RESET} {CYAN}{query}{RESET}\n")

    web = WebHarness()
    res = web.grounded_search(query, candidate_answer)

    status_color = GREEN if res.is_grounded else RED
    status_text = "CERTIFIED GROUNDED" if res.is_grounded else "HALLUCINATION / DRIFT DETECTED"

    print(f"  {BOLD}Status:{RESET} {status_color}{status_text}{RESET}")
    print(f"  {BOLD}Grounding Score:{RESET} {res.grounding_score * 100:.1f}%")
    print(f"  {BOLD}Audit Latency:{RESET} {res.audit_latency_ms:.2f}ms\n")

    if res.violations:
        print(f"{RED}Detected Violations ({len(res.violations)}):{RESET}")
        for v in res.violations:
            print(f"  ✖ {v}")
        print()

    print(f"{CYAN}Certified Output:{RESET}")
    print(res.certified_answer)
    print()


def cmd_benchmark():
    print_banner()
    print(f"{BOLD}=== Running WebHarness Latency Benchmark (1,000 iterations) ==={RESET}\n")

    sample_html = """
    <!DOCTYPE html>
    <html>
      <head><title>Test Page</title><script>var x = 1;</script></head>
      <body>
        <nav><a href="/home">Home</a></nav>
        <article>
          <h1>Neural Formant Synthesis</h1>
          <p>The acoustic pitch is modulated by <b>harmonic ratios</b>.</p>
          <pre><code class="language-python">def synthesize(f0: float = 440.0) -> bytes: pass</code></pre>
          <table>
            <tr><th>Param</th><th>Value</th></tr>
            <tr><td>Sample Rate</td><td>24,000 Hz</td></tr>
          </table>
        </article>
        <footer><p>Copyright 2026</p></footer>
      </body>
    </html>
    """

    # 1. HTML-to-Markdown Parse Benchmark
    start = time.perf_counter()
    for _ in range(1000):
        FastScraper.scrape_html(sample_html, base_url="https://example.com")
    parse_p50 = ((time.perf_counter() - start) / 1000) * 1000
    print(f"• HTML to Markdown Parse Latency: {parse_p50:.3f} ms / document")
    print(f"• Parse Throughput:              {int(1000 / (parse_p50 / 1000)):,} docs / sec")

    # 2. Local Grounding Audit Benchmark
    web = WebHarness()
    sources = "The baseline speed is 24,000 Hz and accuracy is 99.8%."
    cand = "The speed is 24,000 Hz and accuracy is 99.8%."
    start = time.perf_counter()
    for _ in range(1000):
        web.audit(sources, cand)
    audit_p50 = ((time.perf_counter() - start) / 1000) * 1000
    print(f"• Deterministic Grounding Audit:  {audit_p50:.3f} ms / verification")
    print(f"• Audit Throughput:              {int(1000 / (audit_p50 / 1000)):,} audits / sec")
    print(f"\n{GREEN}=== Benchmark Completed Successfully ==={RESET}\n")


def main():
    parser = argparse.ArgumentParser(description="WebHarness: Subscription-Free Web Search, Scraper & Grounding Cockpit")
    subparsers = parser.add_subparsers(dest="command")

    # search
    p_search = subparsers.add_parser("search", help="Search the web with zero API keys")
    p_search.add_argument("query", help="Search query string")
    p_search.add_argument("--max", type=int, default=5, help="Max results (default: 5)")
    p_search.add_argument("--engine", default="auto", choices=["auto", "duckduckgo", "searxng", "wikipedia"])

    # scrape
    p_scrape = subparsers.add_parser("scrape", help="Scrape webpage into clean Markdown")
    p_scrape.add_argument("url", help="Target URL to scrape")
    p_scrape.add_argument("--budget", type=int, default=2000, help="Token budget (default: 2000)")

    # crawl
    p_crawl = subparsers.add_parser("crawl", help="Recursively crawl documentation links")
    p_crawl.add_argument("url", help="Starting URL to crawl")
    p_crawl.add_argument("--depth", type=int, default=1, help="Max depth (default: 1)")
    p_crawl.add_argument("--pages", type=int, default=5, help="Max pages (default: 5)")

    # audit
    p_audit = subparsers.add_parser("audit", help="Audit candidate answer against live web query")
    p_audit.add_argument("query", help="Search query to verify against")
    p_audit.add_argument("--answer", required=True, help="Candidate LLM answer text")

    # benchmark
    subparsers.add_parser("benchmark", help="Measure parse and grounding latency")

    args = parser.parse_args()

    if args.command == "search":
        cmd_search(args.query, max_results=args.max, engine=args.engine)
    elif args.command == "scrape":
        cmd_scrape(args.url, budget=args.budget)
    elif args.command == "crawl":
        cmd_crawl(args.url, depth=args.depth, pages=args.pages)
    elif args.command == "audit":
        cmd_audit(args.query, args.answer)
    elif args.command == "benchmark":
        cmd_benchmark()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
