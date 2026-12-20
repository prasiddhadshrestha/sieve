# Failure Nodes (`sieve`)

## FN-01: Raster-Only Extraction Missed LaTeX/TikZ Vector Graphs
- **Observed:** On a real 9-page calculus exam PDF, Page 2 asked about a plotted graph, but `extractor.py` returned `dhashes=[]`.
- **Root Cause:** `extract_pdf()` only inspected `page.get_images()` (embedded PNG/JPEG), missing vector paths (`page.get_drawings()`).
- **Fix:** Added `_extract_vector_diagrams()` to cluster `get_drawings()` (`>= 4` paths, `>= 48x48` pt) and hash the rendered clip.

## FN-02: PyMuPDF Empty-Rect Bug on Pure Axis Lines
- **Observed:** `test_extract_pdf_hashes_vector_drawn_diagrams` failed with `diagrams=[]` even though 4 vector drawings existed on the page.
- **Root Cause:** A pure horizontal line (`y0 == y1`) or vertical line (`x0 == x1`) has `height=0` or `width=0`. PyMuPDF flags zero-thickness rectangles as `is_empty=True`, causing `crect.intersects(padded)` to always return `False` when an axis line was the first path in a cluster.
- **Fix:** Padded `crect` (`crect_padded`) by `14.0` pt on all sides before checking `.intersects(padded)` (`13/13` pytest passing).

## FN-03: Standalone `3)` / `4)` Headings Swallowed Into Previous Problem
- **Observed:** On a 9-page calculus exam PDF, `segmenter.py` returned `3` blocks (`Problem 1`, `Problem 2`, `Problem 6`) instead of `6`, merging Pages 3-6 into `Problem 2`.
- **Root Cause:** `_PROB_START_RE` required `[`, `(`, or `[A-Z]` on the same line after `3)` / `3.`, missing standalone headings like `"3)"`.
- **Fix & Limitation:** Allowed end-of-line (`$`) after `(\d{1,2})[\.\)]` (`14/14` pytest passing). Note: this is a targeted edge-case fix, not a universal parser. Multi-column layouts, `Q1.`/`Part I` headings, and nested `(1)` subparts remain known v1 boundaries.

## Next Test (Held-Out Generalization)
- Score the frozen matcher thresholds (`0.45 / 0.55`, `0.65` cut-off, `15`-bit dHash veto) on a held-out set of real digital exams that were not used to tune them.
