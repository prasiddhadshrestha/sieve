"""Cross-document frequency and spatial margin boilerplate pruning."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from sieve.models import DocumentExtract, PageExtract

_PAGE_NUM_RE = re.compile(r"^(?:page\s*)?\d+(?:\s*(?:of|/)\s*\d+)?$", re.IGNORECASE)
_NAME_LINE_RE = re.compile(r"^(?:your\s+)?name\s*[:_]", re.IGNORECASE)
_PROB_PREFIX_RE = re.compile(
    r"^(?:(?:problem|question|exercise|example)\s+\d+|\(\d{1,2}\)|\d{1,2}[\.\)]\s+)",
    re.IGNORECASE,
)
_WS_RE = re.compile(r"\s+")
_NUM_NORM_RE = re.compile(r"\b\d+\b")


@dataclass(frozen=True)
class BoilerplateProfile:
    """Learned recurring boilerplate lines and repeated header/footer logos across a corpus."""

    line_keys: frozenset[str]
    logo_hashes: frozenset[str]


def _canonical_line_key(text: str) -> str:
    """Normalize a line for cross-document repetition counting (ignoring page/quiz digits)."""
    cleaned = _WS_RE.sub(" ", text.strip().lower())
    return _NUM_NORM_RE.sub("#", cleaned)


def learn_boilerplate(
    docs: list[DocumentExtract],
    min_body_ratio: float = 0.5,
    margin_band: float = 0.14,
) -> BoilerplateProfile:
    """Identify recurring administrative lines and repeated margin logos across a PDF corpus.

    Numbered problem lines and mid-page diagrams that appear in only 2 documents (i.e. real
    clones) are preserved; only true corpus-wide headers, footers, rules, and logos are pruned.
    """
    if len(docs) < 2:
        return BoilerplateProfile(line_keys=frozenset(), logo_hashes=frozenset())

    doc_line_counts: Counter[str] = Counter()
    margin_line_counts: Counter[str] = Counter()
    body_logo_counts: Counter[str] = Counter()
    margin_logo_counts: Counter[str] = Counter()

    for doc in docs:
        seen_lines: set[str] = set()
        seen_margin: set[str] = set()
        seen_body_logos: set[str] = set()
        seen_margin_logos: set[str] = set()

        for page in doc.pages:
            if page.status != "OK":
                continue
            for ln in page.lines:
                stripped = ln.text.strip()
                if _PROB_PREFIX_RE.match(stripped):
                    continue
                key = _canonical_line_key(stripped)
                if len(key) < 4:
                    continue
                seen_lines.add(key)
                if ln.y_ratio <= margin_band or ln.y_ratio >= (1.0 - margin_band):
                    seen_margin.add(key)
            for diag in page.diagrams:
                seen_body_logos.add(diag.dhash)
                if diag.y_ratio <= margin_band or diag.y_ratio >= (1.0 - margin_band):
                    seen_margin_logos.add(diag.dhash)

        doc_line_counts.update(seen_lines)
        margin_line_counts.update(seen_margin)
        body_logo_counts.update(seen_body_logos)
        margin_logo_counts.update(seen_margin_logos)

    body_threshold = max(3, math.ceil(len(docs) * min_body_ratio))
    margin_threshold = max(2, math.ceil(len(docs) * 0.4))

    pruned_lines = {
        key
        for key, count in doc_line_counts.items()
        if count >= body_threshold or margin_line_counts.get(key, 0) >= margin_threshold
    }
    pruned_logos = {
        h
        for h, count in body_logo_counts.items()
        if count >= body_threshold or margin_logo_counts.get(h, 0) >= margin_threshold
    }

    return BoilerplateProfile(
        line_keys=frozenset(pruned_lines),
        logo_hashes=frozenset(pruned_logos),
    )


def strip_boilerplate(
    doc: DocumentExtract, profile: BoilerplateProfile
) -> tuple[DocumentExtract, int, int]:
    """Remove boilerplate lines and repeated logos from a DocumentExtract.

    Returns (cleaned_doc, lines_removed, logos_removed).
    """
    lines_removed = 0
    logos_removed = 0
    cleaned_pages: list[PageExtract] = []

    for page in doc.pages:
        if page.status != "OK":
            cleaned_pages.append(page)
            continue

        kept_lines = []
        for ln in page.lines:
            stripped = ln.text.strip()
            key = _canonical_line_key(stripped)
            if (
                not _PROB_PREFIX_RE.match(stripped)
                and (
                    key in profile.line_keys
                    or _PAGE_NUM_RE.match(stripped)
                    or _NAME_LINE_RE.match(stripped)
                )
            ):
                lines_removed += 1
                continue
            kept_lines.append(ln)

        kept_diagrams = []
        for diag in page.diagrams:
            if diag.dhash in profile.logo_hashes:
                logos_removed += 1
                continue
            kept_diagrams.append(diag)

        cleaned_pages.append(
            page.model_copy(update={"lines": kept_lines, "diagrams": kept_diagrams})
        )

    cleaned_doc = doc.model_copy(update={"pages": cleaned_pages})
    return cleaned_doc, lines_removed, logos_removed
