"""Tests for PyMuPDF extraction, NEEDS_OCR detection, and Pillow dHash stability."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from sieve.extractor import compute_dhash, extract_pdf, hamming_distance


def _png_image(kind: str) -> Image.Image:
    img = Image.new("RGB", (240, 160), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    if kind == "diag_a":
        dr.line((10, 140, 230, 20), fill=(10, 50, 200), width=6)
        dr.rectangle((20, 20, 90, 80), fill=(20, 20, 20))
    else:
        dr.ellipse((70, 25, 190, 140), fill=(200, 30, 30))
        dr.line((10, 20, 230, 140), fill=(0, 120, 40), width=6)
    return img


def _to_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_dhash_distinguishes_diagrams_and_handles_resizing() -> None:
    base_a = _png_image("diag_a")
    scaled_a = base_a.resize((360, 240), Image.Resampling.LANCZOS)
    base_b = _png_image("diag_b")

    a1 = compute_dhash(_to_bytes(base_a))
    a2 = compute_dhash(_to_bytes(scaled_a))
    b1 = compute_dhash(_to_bytes(base_b))

    assert a1 is not None and a2 is not None and b1 is not None
    assert hamming_distance(a1[0], a2[0]) <= 2
    assert hamming_distance(a1[0], b1[0]) >= 15


def test_extract_pdf_detects_needs_ocr_scanned_page(tmp_path: Path) -> None:
    scan_png = tmp_path / "scan.png"
    scan_png.write_bytes(_to_bytes(_png_image("diag_a").resize((400, 500))))

    pdf_path = tmp_path / "mixed.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    c.drawString(50, 700, "1. Digital problem with plenty of selectable text content.")
    c.showPage()
    # Page 2: flat image only, zero text layer
    c.drawImage(str(scan_png), 50, 200, width=400, height=500)
    c.save()

    doc = extract_pdf(pdf_path)
    assert doc.page_count == 2
    assert doc.pages[0].status == "OK"
    assert doc.pages[1].status == "NEEDS_OCR"
    assert doc.ocr_warning_pages == [2]


def test_extract_pdf_hashes_vector_drawn_diagrams(tmp_path: Path) -> None:
    pdf_a = tmp_path / "vec_a.pdf"
    ca = canvas.Canvas(str(pdf_a), pagesize=letter)
    ca.drawString(50, 700, "1) For the function f whose graph is shown, find the limit.")
    ca.line(80, 450, 280, 450)
    ca.line(180, 360, 180, 560)
    ca.line(90, 380, 270, 540)
    ca.circle(180, 460, 6, stroke=1, fill=1)
    ca.save()

    pdf_b = tmp_path / "vec_b.pdf"
    cb = canvas.Canvas(str(pdf_b), pagesize=letter)
    cb.drawString(50, 700, "1) For the function f whose graph is shown, find the limit.")
    cb.line(80, 450, 280, 450)
    cb.line(180, 360, 180, 560)
    cb.rect(110, 390, 140, 120, stroke=1, fill=1)
    cb.line(90, 540, 270, 380)
    cb.save()

    da = extract_pdf(pdf_a)
    db = extract_pdf(pdf_b)
    assert len(da.pages[0].diagrams) == 1
    assert len(db.pages[0].diagrams) == 1
    assert hamming_distance(da.pages[0].diagrams[0].dhash, db.pages[0].diagrams[0].dhash) >= 15
