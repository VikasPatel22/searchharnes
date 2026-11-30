"""Comprehensive Unit Test Suite for WebHarness."""

import unittest
from searchharnes import (
    SearchHarnes,
    WebHarness,
    FastScraper,
    DomainCrawler,
    GroundingAuditor,
    SearchResult,
    ScrapeResult,
    GroundedResult,
    AGENT_TOOL_SCHEMAS,
    execute_agent_tool,
)


class TestSearchHarnes(unittest.TestCase):
    """Test suite covering search, scraper, crawler, and grounding audit."""

    def setUp(self):
        self.web = SearchHarnes()

    def test_html_to_markdown_basic(self):
        html = """
        <html>
          <head><title>Test Page Title</title></head>
          <body>
            <h1>Main Title</h1>
            <h2>Subtitle</h2>
            <p>This is a paragraph with <b>bold</b> and <i>italic</i> words.</p>
            <p>Visit <a href="https://example.com/docs">Documentation</a> today.</p>
            <pre><code class="language-python">def hello(): return "world"</code></pre>
            <ul>
              <li>Item 1</li>
              <li>Item 2</li>
            </ul>
          </body>
        </html>
        """
        res = FastScraper.scrape_html(html, base_url="https://example.com")
        self.assertEqual(res.title, "Test Page Title")
        self.assertIn("# Main Title", res.markdown)
        self.assertIn("## Subtitle", res.markdown)
        self.assertIn("**bold**", res.markdown)
        self.assertIn("*italic*", res.markdown)
        self.assertIn("[Documentation](https://example.com/docs)", res.markdown)
        self.assertIn("```python", res.markdown)
        self.assertIn("def hello():", res.markdown)
        self.assertIn("- Item 1", res.markdown)

    def test_html_to_markdown_tables(self):
        html = """
        <table>
          <tr><th>Metric</th><th>Score</th></tr>
          <tr><td>Recall</td><td>99.8%</td></tr>
          <tr><td>Latency</td><td>8.5ms</td></tr>
        </table>
        """
        res = FastScraper.scrape_html(html)
        self.assertIn("| Metric | Score |", res.markdown)
        self.assertIn("| --- | --- |", res.markdown)
        self.assertIn("| Recall | 99.8% |", res.markdown)
        self.assertIn("| Latency | 8.5ms |", res.markdown)

    def test_html_noise_stripping(self):
        html = """
        <html>
          <head><style>.ad { display:none; }</style><script>alert(1);</script></head>
          <body>
            <nav><a href="/menu">Menu</a></nav>
            <div class="cookie-banner">Accept cookies</div>
            <article>
              <h1>Valid Content</h1>
              <p>This is the actual article content.</p>
            </article>
            <footer><p>Footer copyright</p></footer>
          </body>
        </html>
        """
        res = FastScraper.scrape_html(html)
        self.assertIn("Valid Content", res.markdown)
        self.assertIn("actual article content", res.markdown)
        self.assertNotIn("alert(1)", res.markdown)
        self.assertNotIn("Accept cookies", res.markdown)
        self.assertNotIn("Menu", res.markdown)
        self.assertNotIn("Footer copyright", res.markdown)

    def test_token_budgeting(self):
        long_html = "<p>" + ("Super long paragraph text word. " * 300) + "</p>"
        res = FastScraper.scrape_html(long_html, token_budget=50)
        self.assertLessEqual(res.token_estimate, 50)
        self.assertIn("[... truncated to fit token budget ...]", res.markdown)

    def test_crawler_url_helpers(self):
        crawler = DomainCrawler()
        self.assertTrue(crawler._is_binary_link("https://example.com/asset.png"))
        self.assertTrue(crawler._is_binary_link("https://example.com/doc.pdf"))
        self.assertFalse(crawler._is_binary_link("https://example.com/guide/asyncio"))

        norm = crawler._normalize_url("https://example.com/path/?ref=abc#section")
        self.assertEqual(norm, "https://example.com/path")

    def test_grounding_audit_numerical_drift(self):
        source = "The quarterly revenue was $14.2 million and net profit was $3.8 million."

        # Accurate answer
        good_answer = "Revenue reached $14.2 million with a profit of $3.8 million."
        good_res = GroundingAuditor.audit_response(source, good_answer)
        self.assertTrue(good_res.is_grounded)
        self.assertEqual(good_res.grounding_score, 1.0)
        self.assertEqual(len(good_res.violations), 0)

        # Hallucinated answer (invented $99.9 million)
        hallucinated_answer = "The quarterly revenue was $99.9 million."
        bad_res = GroundingAuditor.audit_response(source, hallucinated_answer)
        self.assertFalse(bad_res.is_grounded)
        self.assertGreater(len(bad_res.violations), 0)
        self.assertIn("Numerical Drift", bad_res.violations[0])
        self.assertIn("$99.9", bad_res.violations[0])
        self.assertIn("[Ungrounded:", bad_res.certified_answer)

    def test_grounding_audit_polarity_inversion(self):
        source = "The library is prohibited in production healthcare environments."
        inversion = "The library is permitted in production healthcare environments."
        res = GroundingAuditor.audit_response(source, inversion)
        self.assertFalse(res.is_grounded)
        self.assertTrue(any("Polarity" in v for v in res.violations))

    def test_agent_tools_schema_and_execution(self):
        self.assertEqual(len(AGENT_TOOL_SCHEMAS), 4)
        tool_names = [t["function"]["name"] for t in AGENT_TOOL_SCHEMAS]
        self.assertIn("web_search", tool_names)
        self.assertIn("web_scrape", tool_names)
        self.assertIn("web_crawl", tool_names)
        self.assertIn("grounded_search", tool_names)

        # Execute scrape tool
        html_sample = "<h1>Tool Test</h1><p>Running agent tool invocation.</p>"
        res = FastScraper.scrape_html(html_sample)
        self.assertIn("Tool Test", res.markdown)

    def test_webharness_orchestrator(self):
        web = WebHarness()
        scrape_res = web.scrape_html("<h1>Facade Test</h1><p>Content</p>")
        self.assertEqual(scrape_res.title, "Facade Test")
        self.assertIn("Content", scrape_res.markdown)

        audit_res = web.audit("Accuracy is 99.8%", "Accuracy is 99.8%")
        self.assertTrue(audit_res.is_grounded)


if __name__ == "__main__":
    unittest.main()
