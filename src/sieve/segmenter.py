"""Atomic problem block segmenter with cover-page filtering and diagram binding."""

from __future__ import annotations

import re

from sieve.models import DiagramHash, DocumentExtract, ProblemBlock, TextLine
from sieve.normalizer import extract_math_signatures, extract_prose_tokens

# Matches clean numbered starts: "1.", "1)", "(1)", "Problem 1:", "Question 2."
_PROB_START_RE = re.compile(
    r"^(?:(?:problem|question|exercise|example)\s+(\d{1,3})[\.\:\)]?|"
    r"\((\d{1,2})\)(?:\s*(?:\[|\(|[A-Z])|$)|"
    r"(\d{1,2})[\.\)](?:\s+(?:\[|\(|[A-Z])|$))",
    re.IGNORECASE,
)


def _match_problem_header(text: str) -> str | None:
    m = _PROB_START_RE.match(text.strip())
    if not m:
        return None
    num = m.group(1) or m.group(2) or m.group(3)
    return f"Problem {num}"


def _attach_diagrams(
    diagrams_by_page: dict[int, list[DiagramHash]],
    block_lines: list[TextLine],
    next_start_y_by_page: dict[int, float],
) -> list[DiagramHash]:
    """Associate diagrams on covered pages whose vertical position falls inside the block."""
    if not block_lines:
        return []

    pages_covered = sorted({ln.page for ln in block_lines})
    attached: list[DiagramHash] = []

    for pg in pages_covered:
        pg_diags = diagrams_by_page.get(pg, [])
        if not pg_diags:
            continue
        pg_lines = [ln for ln in block_lines if ln.page == pg]
        min_y = min(ln.y_ratio for ln in pg_lines) - 0.04
        max_y = next_start_y_by_page.get(pg, 1.0)
        for diag in pg_diags:
            if min_y <= diag.y_ratio <= max_y:
                attached.append(diag)

    return attached


def segment_document(doc: DocumentExtract) -> list[ProblemBlock]:
    """Split a boilerplate-cleaned DocumentExtract into atomic ProblemBlocks."""
    all_lines: list[TextLine] = []
    diagrams_by_page: dict[int, list[DiagramHash]] = {}

    for page in doc.pages:
        if page.status != "OK":
            continue
        all_lines.extend(page.lines)
        if page.diagrams:
            diagrams_by_page[page.page] = list(page.diagrams)

    if not all_lines:
        return []

    raw_chunks: list[tuple[str, list[TextLine]]] = []
    current_label: str | None = None
    current_lines: list[TextLine] = []

    for ln in all_lines:
        hdr = _match_problem_header(ln.text)
        if hdr is not None:
            if current_label is not None and current_lines:
                raw_chunks.append((current_label, current_lines))
            current_label = hdr
            current_lines = [ln]
        elif current_label is not None:
            current_lines.append(ln)
        # Lines before the first numbered problem (cover/intro) are intentionally skipped.

    if current_label is not None and current_lines:
        raw_chunks.append((current_label, current_lines))

    # Fallback: if no numbered headings existed at all, keep full document as 1 block.
    if not raw_chunks:
        raw_chunks = [("Full Document", all_lines)]

    blocks: list[ProblemBlock] = []
    for idx, (label, lines) in enumerate(raw_chunks):
        raw_text = "\n".join(ln.text for ln in lines).strip()
        if len(raw_text) < 20:
            continue

        next_start_y_by_page: dict[int, float] = {}
        if idx + 1 < len(raw_chunks):
            next_first = raw_chunks[idx + 1][1][0]
            next_start_y_by_page[next_first.page] = max(0.0, next_first.y_ratio - 0.02)

        attached_diags = _attach_diagrams(diagrams_by_page, lines, next_start_y_by_page)
        blocks.append(
            ProblemBlock(
                doc_name=doc.name,
                doc_path=doc.path,
                problem_label=label,
                page_start=lines[0].page,
                page_end=lines[-1].page,
                raw_text=raw_text,
                prose_tokens=extract_prose_tokens(raw_text),
                math_signatures=extract_math_signatures(raw_text),
                diagrams=attached_diags,
            )
        )

    return blocks
