# 01: Extractor (`src/sieve/extractor.py`)

**Scope:** Core text/vector-drawing extraction and 64-bit perceptual `dHash` diagram fingerprinting

## Mental Model
`extractor.py` is the reader at the front of `sieve`. It turns a visual PDF page into structured text lines, vertical positions (`y_ratio` from `0.00` top to `1.00` bottom), diagram fingerprints (`dHash`), and an explicit `NEEDS_OCR` warning if a page is just a flat image scan (`< 30` chars).

## Important Discovery (2026-12-02)
When we ran `extract_pdf` live on a real 9-page calculus exam PDF, Page 2 literally said *"For the function f whose graph is shown..."*, yet `dhashes=[]`.
Why: LaTeX/TikZ drew that graph using **PDF vector paths** (`page.get_drawings()`), not an embedded PNG/JPEG (`page.get_images()`).

## Fix & Verification
- Added `_extract_vector_diagrams()` to cluster non-trivial vector drawing paths (`>= 4` paths, `>= 48x48` pt), render the clipped box, and run `compute_dhash()`.
- Re-ran on the 9-page exam PDF:
  - Page 1 (cover scoring boxes): `dhashes=[]` (ignored)
  - Page 2 (actual vector graph): `dhashes=[('319396d4d2d04844', 743, 516, 0.2984)]` (captured)
  - Page 3 (fraction lines): `dhashes=[]` (ignored)
- Added regression test `test_extract_pdf_hashes_vector_drawn_diagrams` (`13/13` pytest passing).

## What I Still Need to Understand
- Exact `9x8` grayscale pixel gradient calculation inside `compute_dhash()` and how `dHash` behaves under horizontal flips.
