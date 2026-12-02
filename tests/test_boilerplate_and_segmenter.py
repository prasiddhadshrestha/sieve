"""Tests for cross-document boilerplate pruning and atomic problem segmentation."""

from __future__ import annotations

from sieve.boilerplate import learn_boilerplate, strip_boilerplate
from sieve.models import DiagramHash, DocumentExtract, PageExtract, TextLine
from sieve.segmenter import segment_document


def _make_doc(
    name: str,
    body_lines: list[str],
    diagram_hash: str,
    logo_hash: str = "0123456789abcdef",
) -> DocumentExtract:
    lines = [
        TextLine(page=1, text="Department of Math | Closed-Book Exam", y_ratio=0.04),
        TextLine(page=1, text="No calculators or earbuds permitted during exam.", y_ratio=0.08),
        TextLine(page=1, text="Name: ___________________", y_ratio=0.11),
    ]
    for i, text in enumerate(body_lines):
        lines.append(TextLine(page=1, text=text, y_ratio=0.22 + i * 0.1))
    lines.append(TextLine(page=1, text="Page 1 of 2", y_ratio=0.96))

    diagrams = [
        DiagramHash(page=1, dhash=logo_hash, width=100, height=100, y_ratio=0.05),
        DiagramHash(page=1, dhash=diagram_hash, width=200, height=120, y_ratio=0.45),
    ]
    return DocumentExtract(
        path=f"/tmp/{name}",
        name=name,
        page_count=1,
        pages=[
            PageExtract(
                page=1,
                status="OK",
                char_count=300,
                image_count=2,
                lines=lines,
                diagrams=diagrams,
            )
        ],
    )


def test_boilerplate_prunes_headers_and_logos_but_keeps_2doc_clones() -> None:
    d1 = _make_doc("a.pdf", ["1. Compute the limit of x^2 - 1."], diagram_hash="1111111111111111")
    d2 = _make_doc("b.pdf", ["1. Compute the limit of x^2 - 1."], diagram_hash="1111111111111111")
    d3 = _make_doc("c.pdf", ["1. Solve the linear system Ax = b."], diagram_hash="2222222222222222")
    d4 = _make_doc("d.pdf", ["1. Integrate sin(x) from 0 to pi."], diagram_hash="3333333333333333")
    d5 = _make_doc(
        "e.pdf", ["1. Find eigenvalues of a 2x2 matrix."], diagram_hash="4444444444444444"
    )

    profile = learn_boilerplate([d1, d2, d3, d4, d5])
    cleaned, lp, gp = strip_boilerplate(d1, profile)

    assert lp >= 4  # header, rules, name line, page number
    assert gp == 1  # repeated margin crest logo pruned
    # Exact cloned numbered problem & reused mid-page diagram in d1/d2 MUST survive!
    assert any("x^2 - 1" in ln.text for ln in cleaned.pages[0].lines)
    assert len(cleaned.pages[0].diagrams) == 1
    assert cleaned.pages[0].diagrams[0].dhash == "1111111111111111"


def test_segmenter_skips_intro_and_attaches_diagrams() -> None:
    diag = DiagramHash(page=1, dhash="aaaaaaaaaaaaaaaa", width=180, height=110, y_ratio=0.40)
    doc = DocumentExtract(
        path="/tmp/test.pdf",
        name="test.pdf",
        page_count=1,
        pages=[
            PageExtract(
                page=1,
                status="OK",
                char_count=250,
                image_count=1,
                lines=[
                    TextLine(page=1, text="Unnumbered Cover Note Before Questions", y_ratio=0.10),
                    TextLine(page=1, text="1. Analyze the plotted parabola below.", y_ratio=0.25),
                    TextLine(page=1, text="2. Compute the derivative of x^3 + 2x.", y_ratio=0.65),
                ],
                diagrams=[diag],
            )
        ],
    )
    blocks = segment_document(doc)
    assert len(blocks) == 2
    assert blocks[0].problem_label == "Problem 1"
    assert blocks[1].problem_label == "Problem 2"
    assert len(blocks[0].diagrams) == 1


def test_segmenter_splits_standalone_numbered_headings() -> None:
    doc = DocumentExtract(
        path="/tmp/standalone.pdf",
        name="standalone.pdf",
        page_count=1,
        pages=[
            PageExtract(
                page=1,
                status="OK",
                char_count=120,
                image_count=0,
                lines=[
                    TextLine(page=1, text="3)", y_ratio=0.15),
                    TextLine(page=1, text="(i) Compute the limit as x -> 0.", y_ratio=0.22),
                    TextLine(page=1, text="4)", y_ratio=0.55),
                    TextLine(page=1, text="(i) Evaluate the integral of x^2.", y_ratio=0.62),
                ],
                diagrams=[],
            )
        ],
    )
    blocks = segment_document(doc)
    assert [b.problem_label for b in blocks] == ["Problem 3", "Problem 4"]
    assert len(blocks[1].diagrams) == 0
