"""Pydantic v2 data models for extracted PDF pages, problem blocks, and diff reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

PageStatus = Literal["OK", "NEEDS_OCR", "EMPTY"]
MatchKind = Literal["EXACT_CLONE", "RENAMED_CLONE", "VISUAL_MATCH", "NOVEL"]


class DiagramHash(BaseModel):
    """Perceptual 64-bit dHash fingerprint for an embedded diagram image."""

    page: int = Field(ge=1)
    dhash: str = Field(min_length=16, max_length=16)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    y_ratio: float = Field(default=0.5, ge=0.0, le=1.0)


class TextLine(BaseModel):
    """Single extracted PDF line with normalized vertical page position."""

    page: int = Field(ge=1)
    text: str
    y_ratio: float = Field(ge=0.0, le=1.0)


class PageExtract(BaseModel):
    """Raw extracted lines, diagrams, and OCR-readiness status for one PDF page."""

    page: int = Field(ge=1)
    status: PageStatus
    char_count: int = Field(ge=0)
    image_count: int = Field(ge=0)
    lines: list[TextLine] = Field(default_factory=list)
    diagrams: list[DiagramHash] = Field(default_factory=list)


class DocumentExtract(BaseModel):
    """Complete extraction result for one PDF document."""

    path: str
    name: str
    page_count: int = Field(ge=0)
    ocr_warning_pages: list[int] = Field(default_factory=list)
    pages: list[PageExtract] = Field(default_factory=list)


class ProblemBlock(BaseModel):
    """Atomic numbered problem segmented from a cleaned PDF document."""

    doc_name: str
    doc_path: str
    problem_label: str
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    raw_text: str
    prose_tokens: list[str] = Field(default_factory=list)
    math_signatures: list[str] = Field(default_factory=list)
    diagrams: list[DiagramHash] = Field(default_factory=list)


class MatchCandidate(BaseModel):
    """Best archive match found for a target problem block."""

    archive_doc: str
    archive_label: str
    archive_page: int = Field(ge=1)
    archive_snippet: str
    combined_score: float = Field(ge=0.0, le=1.0)
    text_score: float = Field(ge=0.0, le=1.0)
    math_score: float = Field(ge=0.0, le=1.0)
    diagram_hamming: int | None = None
    diagram_conflict: bool = False


class BlockComparison(BaseModel):
    """Classification result for one target problem compared against an archive corpus."""

    target_doc: str
    target_label: str
    target_page: int = Field(ge=1)
    target_snippet: str
    kind: MatchKind
    best_match: MatchCandidate | None = None


class CompareReport(BaseModel):
    """Top-level report comparing target PDFs against an archive corpus."""

    target_docs: int = Field(ge=0)
    archive_docs: int = Field(ge=0)
    total_target_blocks: int = Field(ge=0)
    total_archive_blocks: int = Field(ge=0)
    boilerplate_lines_pruned: int = Field(ge=0)
    boilerplate_logos_pruned: int = Field(ge=0)
    ocr_warnings: dict[str, list[int]] = Field(default_factory=dict)
    counts: dict[str, int] = Field(default_factory=dict)
    comparisons: list[BlockComparison] = Field(default_factory=list)
