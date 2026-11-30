"""Automated GroundAnchor Factuality Verification & Hallucination Audit Pipeline.

Deterministically audits web search results against candidate LLM responses.
Detects numerical drift, polarity inversions, and stale date hallucinations
in sub-10ms with zero external API calls.
"""

from __future__ import annotations
import re
import time
from typing import List, Union, Dict, Any, Optional, Tuple

from .types import SearchResult, GroundedResult

# Detect if GroundAnchor is installed in environment
try:
    import groundanchor
    _HAS_GROUNDANCHOR = True
except ImportError:
    _HAS_GROUNDANCHOR = False


class GroundingAuditor:
    """Deterministic Factuality Auditor and Certification Pipeline."""

    @classmethod
    def audit_response(
        cls,
        sources: Union[List[SearchResult], List[str], str],
        candidate_answer: str,
        threshold: float = 0.75,
    ) -> GroundedResult:
        """Audit an LLM candidate response against retrieved search source texts."""
        start_time = time.perf_counter()

        # Normalize sources into list of text chunks and SearchResult objects
        source_texts: List[str] = []
        search_results: List[SearchResult] = []

        if isinstance(sources, str):
            source_texts = [sources]
            search_results = [SearchResult(title="Direct Source", url="", snippet=sources)]
        elif isinstance(sources, list):
            for s in sources:
                if isinstance(s, SearchResult):
                    search_results.append(s)
                    source_texts.append(f"{s.title}\n{s.snippet}")
                elif isinstance(s, str):
                    source_texts.append(s)
                    search_results.append(SearchResult(title="Source Passage", url="", snippet=s))

        combined_source = "\n\n".join(source_texts)

        # 1. Use GroundAnchor if available
        if _HAS_GROUNDANCHOR:
            try:
                report = groundanchor.verify(source_texts, candidate_answer, threshold=threshold)
                violations = [str(v) for v in report.violations]
                sanitized = report.sanitized_response() if hasattr(report, "sanitized_response") else candidate_answer
                latency_ms = (time.perf_counter() - start_time) * 1000

                return GroundedResult(
                    query="",
                    candidate_answer=candidate_answer,
                    certified_answer=sanitized,
                    is_grounded=report.is_grounded,
                    grounding_score=report.grounding_score,
                    violations=violations,
                    sources=search_results,
                    audit_latency_ms=latency_ms,
                )
            except Exception:
                pass

        # 2. Native Built-in Deterministic Auditor (Zero-Dependency Fallback)
        is_grounded, score, violations, sanitized = cls._native_deterministic_audit(
            combined_source, candidate_answer, threshold
        )
        latency_ms = (time.perf_counter() - start_time) * 1000

        return GroundedResult(
            query="",
            candidate_answer=candidate_answer,
            certified_answer=sanitized,
            is_grounded=is_grounded,
            grounding_score=score,
            violations=violations,
            sources=search_results,
            audit_latency_ms=latency_ms,
        )

    @classmethod
    def _native_deterministic_audit(
        cls,
        source_text: str,
        candidate_answer: str,
        threshold: float,
    ) -> Tuple[bool, float, List[str], str]:
        """Pure-Python deterministic auditor checking numerical drift and polarity."""
        violations: List[str] = []
        sanitized_lines: List[str] = []

        # 1. Numerical & Quantitative Entity Extraction (dates, percentages, currency, counts)
        num_pattern = re.compile(r"(\$?\d+(?:\.\d+)?%?|\b\d{4}\b)")
        source_numbers = set(num_pattern.findall(source_text))

        candidate_lines = candidate_answer.splitlines()
        total_claims = 0
        grounded_claims = 0

        for line in candidate_lines:
            line_str = line.strip()
            if not line_str:
                sanitized_lines.append(line)
                continue

            total_claims += 1
            line_numbers = num_pattern.findall(line_str)
            has_numerical_drift = False

            for num in line_numbers:
                if num not in source_numbers:
                    has_numerical_drift = True
                    violations.append(f"Numerical Drift: Value '{num}' in answer not found in source evidence.")

            # 2. Polarity / Negation Inversion Detection
            negations = ["not", "never", "cannot", "no longer", "unsupported", "prohibited"]
            source_has_neg = any(neg in source_text.lower() for neg in negations)
            line_has_neg = any(neg in line_str.lower() for neg in negations)

            if line_has_neg != source_has_neg and any(w in source_text.lower() for w in line_str.lower().split()[:4]):
                # Possible polarity flip
                if line_has_neg and not source_has_neg:
                    violations.append(f"Polarity Inversion: Negation detected in answer but absent in source: '{line_str[:50]}...'")
                elif source_has_neg and not line_has_neg:
                    violations.append(f"Polarity Inversion: Source contains restriction/negation omitted in answer: '{line_str[:50]}...'")

            if has_numerical_drift:
                # Sanitize by prefixing cautionary flag or suppressing unverified line
                sanitized_lines.append(f"[Ungrounded: {line_str}]")
            else:
                grounded_claims += 1
                sanitized_lines.append(line)

        score = (grounded_claims / max(1, total_claims)) if total_claims > 0 else 1.0
        is_grounded = (score >= threshold) and (len(violations) == 0)
        sanitized_output = "\n".join(sanitized_lines)

        return is_grounded, score, violations, sanitized_output
