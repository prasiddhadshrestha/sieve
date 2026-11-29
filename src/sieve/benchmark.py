"""Synthetic STEM PDF corpus generator and 3-way precision/recall/latency benchmark."""

from __future__ import annotations

import math
import re
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from sieve.extractor import discover_pdfs, extract_pdf
from sieve.matcher import compare_corpora
from sieve.segmenter import segment_document

SHARED_HEADER = "Department of Mathematical Sciences | Closed-Book Exam"
SHARED_RULES = (
    "Exam Rules: No calculators, smartwatches, or wireless earbuds are permitted during this exam."
)


@dataclass(frozen=True)
class MethodMetrics:
    """Precision, recall, F1, false-positive breakdown, and throughput for one method."""

    name: str
    precision: float
    recall: float
    f1: float
    true_positives: int
    false_positives: int
    false_negatives: int
    boilerplate_fps: int
    diagram_conflict_fps: int
    elapsed_ms: float
    ms_per_page: float


def _make_synthetic_diagram(path: Path, kind: str) -> Path:
    """Render distinct synthetic geometric/graph PNG diagrams via Pillow."""
    img = Image.new("RGB", (320, 200), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    # Axes
    dr.line((25, 175, 295, 175), fill=(30, 30, 30), width=2)
    dr.line((45, 20, 45, 185), fill=(30, 30, 30), width=2)

    if kind == "parabola":
        pts = [(50 + x, int(170 - 0.008 * ((x - 110) ** 2))) for x in range(0, 220, 4)]
        dr.line(pts, fill=(15, 90, 200), width=4)
    elif kind == "step_wave":
        dr.line(
            [(50, 150), (120, 150), (120, 55), (200, 55), (200, 130), (275, 130)],
            fill=(200, 30, 30),
            width=4,
        )
    elif kind == "sine_peak":
        pts = [
            (50 + x, int(105 - 65 * math.sin(x / 35.0)))
            for x in range(0, 225, 4)
        ]
        dr.line(pts, fill=(20, 140, 70), width=4)
    elif kind == "scan_page":
        # Simulated scanned page image (no PDF text layer)
        img = Image.new("RGB", (500, 650), (245, 245, 242))
        dr = ImageDraw.Draw(img)
        dr.rectangle((30, 30, 470, 620), outline=(80, 80, 80), width=2)
        for y in range(70, 560, 45):
            dr.line((60, y, 420, y), fill=(120, 120, 120), width=3)

    img.save(path, "PNG")
    return path


def _build_pdf(
    out_path: Path,
    title: str,
    problems: list[tuple[str, Path | None]],
    add_scanned_page: bool = False,
    scan_img: Path | None = None,
) -> Path:
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError(
            "Synthetic benchmark requires reportlab (install with: uv sync --dev)"
        ) from exc

    c = canvas.Canvas(str(out_path), pagesize=letter)
    w, h = letter

    def draw_header(page_num: int) -> float:
        c.setFont("Times-Bold", 10)
        c.drawString(50, h - 38, SHARED_HEADER)
        c.setFont("Times-Italic", 8.5)
        c.drawString(50, h - 52, SHARED_RULES)
        c.drawString(50, h - 66, f"{title} | Name: ______________________")
        c.drawRightString(w - 50, 30, f"Page {page_num}")
        return h - 98

    page_num = 1
    y = draw_header(page_num)

    for text, img_path in problems:
        needed = 135 if img_path else 52
        if y - needed < 60:
            c.showPage()
            page_num += 1
            y = draw_header(page_num)

        c.setFont("Times-Roman", 10.5)
        for line in text.split("\n"):
            c.drawString(50, y, line)
            y -= 15
        if img_path is not None:
            c.drawImage(str(img_path), 65, y - 92, width=165, height=102)
            y -= 110
        y -= 14

    if add_scanned_page and scan_img is not None:
        c.showPage()
        c.drawImage(str(scan_img), 60, 120, width=480, height=580)

    c.save()
    return out_path


def _naive_substring_predict(
    target_dir: Path, archive_dir: Path
) -> tuple[dict[tuple[str, str], bool], int, float]:
    """Baseline 1: Naive substring matcher (mirrors raw script without boilerplate filter)."""
    t0 = time.perf_counter()
    t_docs = [extract_pdf(p) for p in discover_pdfs([target_dir])]
    a_docs = [extract_pdf(p) for p in discover_pdfs([archive_dir])]
    archive_raw = [
        "\n".join(ln.text for pg in doc.pages for ln in pg.lines).lower()
        for doc in a_docs
    ]

    preds: dict[tuple[str, str], bool] = {}
    bp_fps = 0
    for doc in t_docs:
        blocks = segment_document(doc)
        # Also include unfiltered raw header lines to reflect naive document matching
        all_header_text = " ".join(
            ln.text.lower() for pg in doc.pages for ln in pg.lines if pg.status == "OK"
        )
        if SHARED_RULES.lower() in all_header_text and any(
            SHARED_RULES.lower() in raw for raw in archive_raw
        ):
            bp_fps += 1
        for blk in blocks:
            key = (blk.doc_name, blk.problem_label)
            lines = [ln.strip().lower() for ln in blk.raw_text.splitlines() if len(ln.strip()) > 16]
            matched = any(any(ln in raw for raw in archive_raw) for ln in lines)
            preds[key] = matched

    return preds, bp_fps, (time.perf_counter() - t0) * 1000.0


def _raw_tfidf_predict(
    target_dir: Path, archive_dir: Path, threshold: float = 0.65
) -> tuple[dict[tuple[str, str], bool], float]:
    """Baseline 2: Plain word TF-IDF cosine without boilerplate, math renaming, or dHash."""
    t0 = time.perf_counter()
    t_docs = [extract_pdf(p) for p in discover_pdfs([target_dir])]
    a_docs = [extract_pdf(p) for p in discover_pdfs([archive_dir])]
    t_blocks = [b for d in t_docs for b in segment_document(d)]
    a_blocks = [b for d in a_docs for b in segment_document(d)]

    def tok(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    all_toks = [tok(b.raw_text) for b in (t_blocks + a_blocks)]
    df: Counter[str] = Counter()
    for ts in all_toks:
        df.update(set(ts))
    n = len(all_toks)
    idf = {k: math.log((n + 1.0) / (v + 1.0)) + 1.0 for k, v in df.items()}

    def vec(ts: list[str]) -> dict[str, float]:
        if not ts:
            return {}
        tf = Counter(ts)
        v = {k: (c / float(len(ts))) * idf.get(k, 1.0) for k, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values()))
        return {k: x / norm for k, x in v.items()} if norm else {}

    t_vecs = [vec(tok(b.raw_text)) for b in t_blocks]
    a_vecs = [vec(tok(b.raw_text)) for b in a_blocks]

    preds: dict[tuple[str, str], bool] = {}
    for i, tb in enumerate(t_blocks):
        best = 0.0
        for av in a_vecs:
            sim = sum(v * av.get(k, 0.0) for k, v in t_vecs[i].items())
            if sim > best:
                best = sim
        preds[(tb.doc_name, tb.problem_label)] = best >= threshold

    return preds, (time.perf_counter() - t0) * 1000.0


def _score_predictions(
    name: str,
    preds: dict[tuple[str, str], bool],
    ground_truth: dict[tuple[str, str], bool],
    diagram_conflict_keys: set[tuple[str, str]],
    boilerplate_fps: int,
    elapsed_ms: float,
    total_pages: int,
) -> MethodMetrics:
    tp = fp = fn = diag_fps = 0
    for key, is_repeat in ground_truth.items():
        pred = preds.get(key, False)
        if pred and is_repeat:
            tp += 1
        elif pred and not is_repeat:
            fp += 1
            if key in diagram_conflict_keys:
                diag_fps += 1
        elif not pred and is_repeat:
            fn += 1

    fp_total = fp + boilerplate_fps
    prec = tp / float(tp + fp_total) if (tp + fp_total) else 1.0
    rec = tp / float(tp + fn) if (tp + fn) else 1.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0

    return MethodMetrics(
        name=name,
        precision=round(prec, 4),
        recall=round(rec, 4),
        f1=round(f1, 4),
        true_positives=tp,
        false_positives=fp_total,
        false_negatives=fn,
        boilerplate_fps=boilerplate_fps,
        diagram_conflict_fps=diag_fps,
        elapsed_ms=round(elapsed_ms, 1),
        ms_per_page=round(elapsed_ms / max(1, total_pages), 2),
    )


def run_synthetic_benchmark() -> dict[str, object]:
    """Generate a synthetic labeled STEM PDF suite and evaluate all 3 matching methods."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        figs = root / "figs"
        archive_dir = root / "archive"
        target_dir = root / "target"
        figs.mkdir()
        archive_dir.mkdir()
        target_dir.mkdir()

        img_parabola = _make_synthetic_diagram(figs / "parabola.png", "parabola")
        img_step = _make_synthetic_diagram(figs / "step.png", "step_wave")
        img_sine = _make_synthetic_diagram(figs / "sine.png", "sine_peak")
        img_scan = _make_synthetic_diagram(figs / "scan.png", "scan_page")

        # Build 4 archive PDFs sharing boilerplate headers/rules
        _build_pdf(
            archive_dir / "archive_01.pdf",
            "Archive Exam 1",
            [
                ("1. Evaluate the limit of f(x) = (x^2 - 4)/(x - 2) as x approaches 2.", None),
                ("2. Compute the derivative of g(x) = x^3 * sin(4x) using Product Rule.", None),
                ("3. Inspect the curve shown below and identify all local extrema.", img_parabola),
            ],
        )
        _build_pdf(
            archive_dir / "archive_02.pdf",
            "Archive Exam 2",
            [
                ("1. Find dy/dx at (1, 1) for the implicit curve x^2*y + y^3 = 2.", None),
                ("2. Compute the integral of h(u) = 3*u^2 - 6*u + 1 on [0, 2].", None),
                (
                    "3. Determine all intervals of continuity for the plotted figure below.",
                    img_step,
                ),
            ],
        )
        _build_pdf(
            archive_dir / "archive_03.pdf",
            "Archive Exam 3",
            [
                ("1. Prove that p(x) = x^3 + e^x - 2 has at least one root on [0, 1].", None),
                ("2. Find the horizontal asymptote of r(x) = (4x^2 + 1)/(2x^2 - 5).", None),
            ],
        )
        _build_pdf(
            archive_dir / "archive_04.pdf",
            "Archive Exam 4",
            [
                ("1. Calculate the linearization of q(x) = sqrt(x + 9) centered at x = 0.", None),
                ("2. Verify whether an open-addressed hash table degrades near load 0.95.", None),
            ],
        )

        # Build 2 target PDFs with exact ground-truth labels (including 1 scanned page)
        _build_pdf(
            target_dir / "target_01.pdf",
            "Target Exam A",
            [
                # Exact clone of archive_01 Problem 1
                ("1. Evaluate the limit of f(x) = (x^2 - 4)/(x - 2) as x approaches 2.", None),
                # Variable-renamed clone of archive_01 Problem 2 (x -> t, g -> w)
                ("2. Differentiate w(t) = t^3 * sin(4t) carefully.", None),
                # Variable-renamed clone of archive_02 Problem 1 (x,y -> u,v)
                ("3. Find dv/du at (1, 1) on the implicit curve u^2*v + v^3 = 2.", None),
                # Visual match (same parabola diagram, heavily reworded prompt)
                (
                    "4. Sketch tangent slopes and critical points from the plotted curve.",
                    img_parabola,
                ),
                # DIAGRAM CONFLICT TRAP: identical wording to archive_02 #3, DIFFERENT diagram!
                (
                    "5. Determine all intervals of continuity for the plotted figure below.",
                    img_sine,
                ),
                # Truly novel problem
                (
                    "6. Derive Bellman-Ford shortest-path relaxation complexity on sparse graphs.",
                    None,
                ),
            ],
            add_scanned_page=True,
            scan_img=img_scan,
        )
        _build_pdf(
            target_dir / "target_02.pdf",
            "Target Exam B",
            [
                # Variable-renamed clone of archive_03 Problem 2 (x -> z)
                ("1. Determine the horizontal limit of m(z) = (4z^2 + 1)/(2z^2 - 5).", None),
                # Truly novel problem
                (
                    "2. Explain why false sharing stalls adjacent atomic counters across cores.",
                    None,
                ),
            ],
        )

        ground_truth: dict[tuple[str, str], bool] = {
            ("target_01.pdf", "Problem 1"): True,   # exact clone
            ("target_01.pdf", "Problem 2"): True,   # renamed clone
            ("target_01.pdf", "Problem 3"): True,   # renamed implicit clone
            ("target_01.pdf", "Problem 4"): True,   # visual diagram match
            ("target_01.pdf", "Problem 5"): False,  # diagram conflict trap!
            ("target_01.pdf", "Problem 6"): False,  # novel
            ("target_02.pdf", "Problem 1"): True,   # renamed rational clone
            ("target_02.pdf", "Problem 2"): False,  # novel
        }
        diagram_conflict_keys = {("target_01.pdf", "Problem 5")}
        total_pages = sum(
            extract_pdf(p).page_count
            for p in discover_pdfs([target_dir, archive_dir])
        )

        # Method 1: Naive substring
        naive_preds, naive_bp_fps, naive_ms = _naive_substring_predict(target_dir, archive_dir)
        m_naive = _score_predictions(
            "naive_substring",
            naive_preds,
            ground_truth,
            diagram_conflict_keys,
            naive_bp_fps,
            naive_ms,
            total_pages,
        )

        # Method 2: Raw TF-IDF
        tfidf_preds, tfidf_ms = _raw_tfidf_predict(target_dir, archive_dir)
        m_tfidf = _score_predictions(
            "raw_tfidf",
            tfidf_preds,
            ground_truth,
            diagram_conflict_keys,
            0,
            tfidf_ms,
            total_pages,
        )

        # Method 3: Sieve full pipeline
        t0 = time.perf_counter()
        sieve_report = compare_corpora([target_dir], [archive_dir], threshold=0.62)
        sieve_ms = (time.perf_counter() - t0) * 1000.0
        sieve_preds = {
            (c.target_doc, c.target_label): (c.kind != "NOVEL")
            for c in sieve_report.comparisons
        }
        m_sieve = _score_predictions(
            "sieve_full",
            sieve_preds,
            ground_truth,
            diagram_conflict_keys,
            0,
            sieve_ms,
            total_pages,
        )

        return {
            "synthetic_corpus": {
                "archive_pdfs": 4,
                "target_pdfs": 2,
                "total_pages": total_pages,
                "labeled_target_blocks": len(ground_truth),
                "ocr_pages_detected": sieve_report.ocr_warnings,
                "boilerplate_lines_pruned": sieve_report.boilerplate_lines_pruned,
            },
            "methods": [
                m_naive.__dict__,
                m_tfidf.__dict__,
                m_sieve.__dict__,
            ],
            "sieve_breakdown": sieve_report.counts,
        }
