"""High-Performance In-Memory HTML-to-Markdown Scraper for AI Agents.

A zero-dependency, zero-Docker, pure-Python alternative to Firecrawl.
Converts noisy HTML into clean, token-efficient GitHub Flavored Markdown in <1ms.
"""

from __future__ import annotations
import re
import urllib.request
import urllib.parse
from html.parser import HTMLParser
from typing import List, Dict, Any, Optional, Tuple

from .types import ScrapeResult

_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Tags whose entire subtree should be eliminated
_DISCARD_TAGS = {
    "script", "style", "noscript", "svg", "iframe", "canvas",
    "form", "button", "input", "select", "textarea",
}

# Layout noise tags to strip
_NOISE_CONTAINERS = {"nav", "footer", "aside"}


class _HTMLToMarkdownParser(HTMLParser):
    """Fast SAX-style HTML parser converting DOM elements into clean Markdown."""

    def __init__(self, base_url: str = ""):
        super().__init__()
        self.base_url = base_url
        self.output: List[str] = []
        self.title = ""
        self.links: List[str] = []
        self.headings: List[str] = []

        self._tag_stack: List[str] = []
        self._discard_stack: List[str] = []
        self._in_title = False
        self._in_pre = False
        self._in_code = False
        self._current_link_url = ""
        self._current_link_text: List[str] = []

        # Table state
        self._in_table = False
        self._in_row = False
        self._is_header_row = False
        self._current_table_headers: List[str] = []
        self._current_table_row: List[str] = []
        self._table_rows: List[List[str]] = []

    def handle_starttag(self, tag: str, attrs: list):
        attr_dict = dict(attrs)
        tag_lower = tag.lower()

        # If already inside a discarded branch, track nested tags to pop properly
        if self._discard_stack:
            self._discard_stack.append(tag_lower)
            return

        # Check for noise classes or IDs
        tag_class = attr_dict.get("class", "").lower()
        tag_id = attr_dict.get("id", "").lower()
        is_noise_attr = any(
            noise in tag_class or noise in tag_id
            for noise in ["cookie", "banner", "modal", "popup", "ad-", "ad_"]
        )

        if tag_lower in _DISCARD_TAGS or tag_lower in _NOISE_CONTAINERS or is_noise_attr:
            self._discard_stack.append(tag_lower)
            return

        self._tag_stack.append(tag_lower)

        if tag_lower == "title":
            self._in_title = True
        elif tag_lower in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag_lower[1])
            self.output.append(f"\n\n{'#' * level} ")
        elif tag_lower == "p":
            self.output.append("\n\n")
        elif tag_lower == "br":
            self.output.append("\n")
        elif tag_lower == "hr":
            self.output.append("\n\n---\n\n")
        elif tag_lower in ("strong", "b"):
            self.output.append("**")
        elif tag_lower in ("em", "i"):
            self.output.append("*")
        elif tag_lower == "code":
            if self._in_pre:
                cls_name = attr_dict.get("class", "")
                if "language-" in cls_name:
                    lang = cls_name.split("language-")[-1].split()[0]
                    if self.output and self.output[-1] == "\n\n```\n":
                        self.output[-1] = f"\n\n```{lang}\n"
            else:
                self.output.append("`")
                self._in_code = True
        elif tag_lower == "pre":
            self._in_pre = True
            lang = ""
            cls_name = attr_dict.get("class", "")
            if "language-" in cls_name:
                lang = cls_name.split("language-")[-1].split()[0]
            self.output.append(f"\n\n```{lang}\n")
        elif tag_lower == "blockquote":
            self.output.append("\n\n> ")
        elif tag_lower == "li":
            self.output.append("\n- ")
        elif tag_lower == "a":
            href = attr_dict.get("href", "")
            if href:
                abs_url = urllib.parse.urljoin(self.base_url, href)
                self._current_link_url = abs_url
                self._current_link_text = []
                self.links.append(abs_url)
        elif tag_lower == "table":
            self._in_table = True
            self._table_rows = []
            self._current_table_headers = []
        elif tag_lower == "tr":
            self._in_row = True
            self._current_table_row = []
            self._is_header_row = any(t == "th" for t in self._tag_stack)

    def handle_endtag(self, tag: str):
        tag_lower = tag.lower()

        if self._discard_stack:
            self._discard_stack.pop()
            return

        if self._tag_stack and self._tag_stack[-1] == tag_lower:
            self._tag_stack.pop()

        if tag_lower == "title":
            self._in_title = False
        elif tag_lower in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.output.append("\n")
        elif tag_lower in ("strong", "b"):
            self.output.append("**")
        elif tag_lower in ("em", "i"):
            self.output.append("*")
        elif tag_lower == "code" and self._in_code:
            self.output.append("`")
            self._in_code = False
        elif tag_lower == "pre":
            self.output.append("\n```\n")
            self._in_pre = False
        elif tag_lower == "a" and self._current_link_url:
            anchor_text = "".join(self._current_link_text).strip()
            if anchor_text:
                self.output.append(f"[{anchor_text}]({self._current_link_url})")
            self._current_link_url = ""
            self._current_link_text = []
        elif tag_lower == "tr" and self._in_table:
            self._in_row = False
            if self._current_table_row:
                if self._is_header_row:
                    self._current_table_headers = list(self._current_table_row)
                else:
                    self._table_rows.append(list(self._current_table_row))
        elif tag_lower == "table" and self._in_table:
            self._in_table = False
            self._render_table()

    def handle_data(self, data: str):
        if self._discard_stack:
            return

        if self._in_title:
            self.title += data
            return

        if self._current_link_url:
            self._current_link_text.append(data)
            return

        if self._in_table and self._in_row:
            cell_text = data.strip().replace("\n", " ")
            if cell_text:
                self._current_table_row.append(cell_text)
            return

        if self._tag_stack and self._tag_stack[-1] in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(data.strip())

        self.output.append(data)

    def _render_table(self):
        """Format captured table into clean GFM table syntax."""
        if not self._current_table_headers and not self._table_rows:
            return

        lines: List[str] = ["\n"]
        headers = self._current_table_headers if self._current_table_headers else [f"Col {i+1}" for i in range(len(self._table_rows[0]))]
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

        for row in self._table_rows:
            padded_row = row + [""] * (len(headers) - len(row))
            lines.append("| " + " | ".join(padded_row[:len(headers)]) + " |")

        lines.append("\n")
        self.output.append("\n".join(lines))

    def get_markdown(self) -> str:
        """Post-process and clean generated Markdown string."""
        raw = "".join(self.output)
        # Normalize excessive newlines
        cleaned = re.sub(r"\n{3,}", "\n\n", raw)
        # Normalize spaces
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        return cleaned.strip()


class FastScraper:
    """Zero-dependency local Markdown scraper for AI agents."""

    @classmethod
    def scrape_html(
        cls,
        html_content: str,
        base_url: str = "",
        token_budget: Optional[int] = None,
    ) -> ScrapeResult:
        """Parse raw HTML string and return clean, token-budgeted Markdown."""
        parser = _HTMLToMarkdownParser(base_url=base_url)
        parser.feed(html_content)

        markdown = parser.get_markdown()
        title = parser.title.strip()
        if not title and parser.headings:
            title = parser.headings[0]

        # Calculate tokens (~4 characters per token heuristic)
        token_estimate = max(1, len(markdown) // 4)

        if token_budget is not None and token_estimate > token_budget:
            char_limit = token_budget * 4
            cut_idx = markdown.rfind("\n", 0, char_limit)
            if cut_idx == -1:
                cut_idx = char_limit
            markdown = markdown[:cut_idx] + "\n\n[... truncated to fit token budget ...]"
            token_estimate = token_budget

        return ScrapeResult(
            url=base_url,
            title=title or "Untitled Webpage",
            markdown=markdown,
            token_estimate=token_estimate,
            char_count=len(markdown),
            links=parser.links,
            headings=parser.headings,
        )

    @classmethod
    def scrape_url(
        cls,
        url: str,
        token_budget: Optional[int] = 2000,
        timeout: int = 8,
        use_jina_fallback: bool = True,
    ) -> ScrapeResult:
        """Fetch URL over network and convert to clean Markdown.

        If the page has empty/stub HTML (JavaScript SPA), seamlessly
        falls back to free Jina Reader (r.jina.ai) proxy.
        """
        headers = {
            "User-Agent": _DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        req = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.status
                html_bytes = resp.read()
                encoding = resp.headers.get_content_charset() or "utf-8"
                html_text = html_bytes.decode(encoding, errors="replace")

            result = cls.scrape_html(html_text, base_url=url, token_budget=token_budget)
            result.status_code = status_code

            # Check if page is an empty client-side SPA (< 150 chars content)
            if len(result.markdown) < 150 and use_jina_fallback:
                jina_res = cls._fetch_jina_reader(url, timeout=timeout)
                if jina_res:
                    return jina_res

            return result
        except Exception as e:
            if use_jina_fallback:
                jina_res = cls._fetch_jina_reader(url, timeout=timeout)
                if jina_res:
                    return jina_res

            return ScrapeResult(
                url=url,
                title="Scrape Error",
                markdown=f"Error scraping {url}: {e}",
                token_estimate=10,
                char_count=len(str(e)),
                status_code=500,
            )

    @classmethod
    def _fetch_jina_reader(cls, url: str, timeout: int = 8) -> Optional[ScrapeResult]:
        """Free proxy fallback for dynamic JavaScript SPAs (zero API key needed)."""
        jina_url = f"https://r.jina.ai/{url}"
        req = urllib.request.Request(
            jina_url,
            headers={
                "User-Agent": _DEFAULT_USER_AGENT,
                "Accept": "text/plain",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                content = resp.read().decode("utf-8", errors="replace")
                token_est = max(1, len(content) // 4)
                return ScrapeResult(
                    url=url,
                    title=f"Extracted via Reader: {url}",
                    markdown=content.strip(),
                    token_estimate=token_est,
                    char_count=len(content),
                    status_code=200,
                )
        except Exception:
            return None
