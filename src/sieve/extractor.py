"""PyMuPDF document extractor with scanned-page detection and 64-bit Pillow dHash."""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from PIL import Image

from sieve.models import DiagramHash, DocumentExtract, PageExtract, PageStatus, TextLine

MIN_TEXT_CHARS_FOR_DIGITAL = 30
MIN_DIAGRAM_PX = 48
MIN_VECTOR_PATHS_PER_FIGURE = 4
VECTOR_CLUSTER_PAD_PT = 14.0


def compute_dhash(image_bytes: bytes) -> tuple[str, int, int] | None:
    """Compute a 64-bit perceptual difference hash (16 hex chars) from image bytes."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            if width < MIN_DIAGRAM_PX or height < MIN_DIAGRAM_PX:
                return None
            gray = img.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            if hasattr(gray, "get_flattened_data"):
                pixels = list(gray.get_flattened_data())
            else:
                pixels = list(gray.getdata())
    except Exception:
        return None

    bits = 0
    for row in range(8):
        offset = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
    return f"{bits:016x}", width, height


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Return bit-level Hamming distance between two 16-char hex dHashes (0..64)."""
    return (int(hash_a, 16) ^ int(hash_b, 16)).bit_count()


def _extract_vector_diagrams(
    page: pymupdf.Page, page_num: int, page_h: float
) -> list[DiagramHash]:
    """Cluster non-trivial PDF vector drawing paths and hash each rendered figure."""
    drawings = page.get_drawings()
    if len(drawings) < MIN_VECTOR_PATHS_PER_FIGURE:
        return []

    clusters: list[tuple[pymupdf.Rect, int]] = []
    for d in drawings:
        rect = pymupdf.Rect(d["rect"])
        if max(rect.width, rect.height) < 2.0:
            continue
        padded = pymupdf.Rect(
            rect.x0 - VECTOR_CLUSTER_PAD_PT,
            rect.y0 - VECTOR_CLUSTER_PAD_PT,
            rect.x1 + VECTOR_CLUSTER_PAD_PT,
            rect.y1 + VECTOR_CLUSTER_PAD_PT,
        )
        merged_idx: int | None = None
        for idx, (crect, count) in enumerate(clusters):
            crect_padded = pymupdf.Rect(
                crect.x0 - VECTOR_CLUSTER_PAD_PT,
                crect.y0 - VECTOR_CLUSTER_PAD_PT,
                crect.x1 + VECTOR_CLUSTER_PAD_PT,
                crect.y1 + VECTOR_CLUSTER_PAD_PT,
            )
            if crect_padded.intersects(padded):
                clusters[idx] = (crect | rect, count + 1)
                merged_idx = idx
                break
        if merged_idx is None:
            clusters.append((rect, 1))

    diagrams: list[DiagramHash] = []
    for crect, count in clusters:
        if count < MIN_VECTOR_PATHS_PER_FIGURE:
            continue
        if crect.width < MIN_DIAGRAM_PX or crect.height < MIN_DIAGRAM_PX:
            continue
        clip = crect & page.rect
        if clip.is_empty:
            continue
        pix = page.get_pixmap(clip=clip, dpi=144, alpha=False)
        hashed = compute_dhash(pix.tobytes("png"))
        if hashed is None:
            continue
        dhash_hex, w, h = hashed
        y_ratio = max(0.0, min(1.0, ((clip.y0 + clip.y1) / 2.0) / page_h))
        diagrams.append(
            DiagramHash(
                page=page_num,
                dhash=dhash_hex,
                width=w,
                height=h,
                y_ratio=round(y_ratio, 4),
            )
        )
    return diagrams


def extract_pdf(pdf_path: str | Path) -> DocumentExtract:
    """Extract positioned text lines, embedded diagram dHashes, and OCR status per page."""
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    pages: list[PageExtract] = []
    ocr_pages: list[int] = []

    with pymupdf.open(path) as doc:
        for page_idx in range(len(doc)):
            page_num = page_idx + 1
            page = doc[page_idx]
            page_h = max(1.0, float(page.rect.height))

            raw_dict = page.get_text("dict")
            lines: list[TextLine] = []
            for block in raw_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    text = "".join(span.get("text", "") for span in spans).strip()
                    if not text:
                        continue
                    bbox = line.get("bbox", (0.0, 0.0, 0.0, 0.0))
                    y_mid = max(0.0, min(1.0, ((bbox[1] + bbox[3]) / 2.0) / page_h))
                    lines.append(TextLine(page=page_num, text=text, y_ratio=round(y_mid, 4)))

            char_count = sum(len(ln.text) for ln in lines)
            raw_images = page.get_images(full=True)
            img_count = len(raw_images)

            diagrams: list[DiagramHash] = []
            seen_xrefs: set[int] = set()
            for img_info in raw_images:
                xref = int(img_info[0])
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    extracted = doc.extract_image(xref)
                except Exception:
                    continue
                img_bytes = extracted.get("image")
                if not img_bytes:
                    continue
                hashed = compute_dhash(img_bytes)
                if hashed is None:
                    continue
                dhash_hex, w, h = hashed

                y_ratio = 0.5
                rects = page.get_image_rects(xref)
                if rects:
                    r0 = rects[0]
                    y_ratio = max(0.0, min(1.0, ((r0.y0 + r0.y1) / 2.0) / page_h))

                diagrams.append(
                    DiagramHash(
                        page=page_num,
                        dhash=dhash_hex,
                        width=w,
                        height=h,
                        y_ratio=round(y_ratio, 4),
                    )
                )

            if not diagrams:
                diagrams.extend(_extract_vector_diagrams(page, page_num, page_h))

            status: PageStatus
            if char_count < MIN_TEXT_CHARS_FOR_DIGITAL and img_count > 0:
                status = "NEEDS_OCR"
                ocr_pages.append(page_num)
            elif char_count == 0 and img_count == 0:
                status = "EMPTY"
            else:
                status = "OK"

            pages.append(
                PageExtract(
                    page=page_num,
                    status=status,
                    char_count=char_count,
                    image_count=img_count,
                    lines=lines,
                    diagrams=diagrams,
                )
            )

    return DocumentExtract(
        path=str(path),
        name=path.name,
        page_count=len(pages),
        ocr_warning_pages=ocr_pages,
        pages=pages,
    )


def discover_pdfs(paths: list[Path]) -> list[Path]:
    """Expand files and directories into a sorted, deduplicated list of PDF paths."""
    found: list[Path] = []
    seen: set[Path] = set()
    for p in paths:
        if not p.exists():
            raise FileNotFoundError(f"Input path not found: {p}")
        candidates = sorted(p.rglob("*.pdf")) if p.is_dir() else [p]
        for c in candidates:
            resolved = c.resolve()
            if resolved.suffix.lower() == ".pdf" and resolved not in seen:
                seen.add(resolved)
                found.append(resolved)
    return found
