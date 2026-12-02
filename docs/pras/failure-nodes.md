# Failure Nodes (`sieve`)

## FN-01: Raster-Only Extraction Missed LaTeX/TikZ Vector Graphs
- **Observed:** `Exam_1_Fall_2025.pdf` Page 2 asked about a plotted graph, but `extractor.py` returned `dhashes=[]`.
- **Root Cause:** `extract_pdf()` only inspected `page.get_images()` (embedded PNG/JPEG), missing vector paths (`page.get_drawings()`).
- **Fix:** Added `_extract_vector_diagrams()` to cluster `get_drawings()` (`>= 4` paths, `>= 48x48` pt) and hash the rendered clip.

## FN-02: PyMuPDF Empty-Rect Bug on Pure Axis Lines
- **Observed:** `test_extract_pdf_hashes_vector_drawn_diagrams` failed with `diagrams=[]` even though 4 vector drawings existed on the page.
- **Root Cause:** A pure horizontal line (`y0 == y1`) or vertical line (`x0 == x1`) has `height=0` or `width=0`. PyMuPDF flags zero-thickness rectangles as `is_empty=True`, causing `crect.intersects(padded)` to always return `False` when an axis line was the first path in a cluster.
- **Fix:** Padded `crect` (`crect_padded`) by `14.0` pt on all sides before checking `.intersects(padded)` (`13/13` pytest passing).
