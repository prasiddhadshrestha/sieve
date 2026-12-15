# sieve

Deterministic STEM PDF comparison and problem deduplication without calling an LLM API.

**Case Study:** [Why Comparing Two Math PDFs Breaks Text Diffs](https://prasi.dev/notes/sieve-visual-pdf-traps) ([`prasi.dev/projects#sieve`](https://prasi.dev/projects#sieve))

[![CI](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml/badge.svg)](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#quickstart)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Core Engineering Question

**How do you establish reliable equivalence between documents when their prose, math notation, and visual diagrams disagree?**

Comparing two STEM exam PDFs sounds like a 10-line text diff until you run it on real calculus or physics tests. Ordinary string matching and raw TF-IDF fail in both directions because document equivalence here is **multi-modal and structural**, not purely lexical:

1. **False positives from shared boilerplate:** Course headers, grading instructions, and `Page 1 of 3` footers repeat across unrelated exams and inflate naive similarity.
2. **False negatives from renamed variables:** `f(x) = x^2 + 3x` and `g(t) = t^2 + 3t` are the same problem, yet raw string matching treats them as unrelated.
3. **False positives from identical prompts with different figures:** Two questions can share 100% identical prose (*"Determine intervals of continuity for the graph below"*) while plotting completely different functions.
4. **Hidden vector geometry:** LaTeX/TikZ plots live inside PDF vector drawing paths (`get_drawings()`), not embedded PNG/JPEG streams (`get_images()`).

`sieve` handles these traps deterministically on its synthetic test suite at about `20 ms/page` and `$0` API cost, preserving the exact 5-stage `v0.1.0` pipeline (`extractor -> boilerplate -> segmenter -> normalizer -> matcher`) without leaking unpublished exams to cloud endpoints.

---

## Five-Stage Pipeline: What Each Stage Preserves, Discards, and Why

```mermaid
flowchart LR
    E["1. Extract (PyMuPDF + dHash)"] --> B["2. Prune Noise (Margin & Boilerplate)"]
    B --> S["3. Segment (ProblemBlocks)"]
    S --> N["4. Normalize (Alpha-Rename Math)"]
    N --> M["5. Match (0.45 Text + 0.55 Math + dHash Veto)"]
```

| Stage | Module | What It Preserves / Produces | What It Discards / Rejects | Why This Design Exists |
| :--- | :--- | :--- | :--- | :--- |
| **1. Extract** | [`extractor.py`](src/sieve/extractor.py) | Text lines + vertical `y_ratio`, raster images, clustered vector figures (`>= 4` paths, `>= 48x48` pt, `14.0` pt padding), `64`-bit `dHash`, `NEEDS_OCR` flag (`< 30` chars). | Tiny UI rules (`< 2.0` pt) and sub-`48px` icons. | Vector graphs must be clustered and rendered before hashing; `14.0` pt padding prevents PyMuPDF `is_empty=True` drops on pure axis lines (`FN-02`). |
| **2. Prune Noise** | [`boilerplate.py`](src/sieve/boilerplate.py) | Numbered problem starts (`1.`, `Problem 2`, `(3)`) and 2-document clones. | Lines/logos repeating across `>= 50%` (min `3` docs) or margin bands (`>= 40%`, min `2` docs) after `#` digit masking. | Requiring `>= 3` docs for body lines prevents deleting an actual 2-document clone while stripping `Page # of #` headers. |
| **3. Segment** | [`segmenter.py`](src/sieve/segmenter.py) | Atomic `ProblemBlock`s with vertically bound diagrams (`y_ratio`). | Cover/intro lines before the first numbered heading. | Splits exams into problem-level units, including standalone `3)` headings (`FN-03`), without needing full layout OCR. |
| **4. Normalize** | [`normalizer.py`](src/sieve/normalizer.py) | Normalized prose tokens + alpha-renamed math signatures (`3x^2` & `3t^2` -> `3v0^2`), protecting `sin`/`cos`/`ln`/`e`. | `f(x) =` prefixes, whitespace, and raw variable letter names. | Captures variable swaps lexically without pulling in a full symbolic algebra solver (`SymPy`). |
| **5. Match** | [`matcher.py`](src/sieve/matcher.py) | `EXACT_CLONE`, `RENAMED_CLONE`, `VISUAL_MATCH`, or `NOVEL` via `0.45 * text + 0.55 * math` + `dHash` gate. | Any match whose diagrams differ by `>= 15` bits (`combined *= 0.45`, forced `NOVEL`). | A multiplicative **veto** (`>= 15` bits) guarantees `1.0` identical prose cannot pass when the plotted figures disagree. |

---

## Rejected Alternatives & Boundaries (Intentional Scope)

- **Why not an LLM / Vision-LLM?** Sending raw exam PDFs to a VLM burns tokens on repeating headers, leaks unpublished exams to cloud APIs, and still produces non-deterministic false matches on similar graphs.
- **Why not `SymPy` AST equivalence?** PDF text extraction often collapses superscripts (`3x2`) or breaks multi-line formatting; lexical canonicalization + alpha-renaming handles variable swaps cleanly with zero heavy CAS dependencies.
- **Why delegate OCR (`NEEDS_OCR`)?** Bundling Tesseract inside `sieve` adds heavy native dependencies for digital PDFs that already contain clean text streams; scanned pages are flagged explicitly for upstream tools (`ocrmypdf`).

---

## Real-World Failure Nodes (`docs/pras/failure-nodes.md`)

Running `sieve` on a real 9-page digital calculus exam (private test file, not committed) surfaced three concrete failure modes:
1. **`FN-01` (Vector Graphs Invisible):** LaTeX/TikZ plots used `page.get_drawings()`, not `page.get_images()`. Fixed by clustering vector paths and rendering clips before `dHash` (regression test: `tests/test_extractor_and_dhash.py::test_extract_pdf_hashes_vector_drawn_diagrams`).
2. **`FN-02` (PyMuPDF Empty-Rect Axis Bug):** Pure horizontal/vertical axis lines have `height=0` or `width=0`, making `crect.intersects()` return `False`. Fixed by padding cluster rects by `14.0` pt (no regression test yet).
3. **`FN-03` (Standalone `3)` Headings):** Headings sitting on their own line were swallowed into the previous block. Fixed by adding end-of-line (`$`) matching (targeted v1 fix; multi-column & `Q1.`/`Part I` remain v2 limits; regression test: `tests/test_boilerplate_and_segmenter.py::test_segmenter_splits_standalone_numbered_headings`).

---

## What Is Verified (and What Is Not)

* **Unit & regression suite:** `14/14` passing (`uv run pytest -v`), `0` lint issues (`uv run ruff check src tests`), GitHub Actions CI green.
* **Controlled 6-PDF / 7-page synthetic benchmark (`uv run sieve bench`):** Built with ReportLab + Pillow to verify shared boilerplate, `1` exact repeat, `3` variable-renamed repeats, `1` reworded visual match, `1` same-text/different-diagram trap, `2` novel problems, and `1` scanned image-only page:

| Method | Precision | Recall | F1 | Boilerplate FPs | Diagram-Conflict FPs | Speed (ms/page) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Naive Substring Baseline** | 0.333 | 0.200 | 0.250 | 2 | 0 | 19.68 ms* |
| **Raw TF-IDF Cosine Baseline** | 0.500 | 0.200 | 0.286 | 0 | 1 | 18.29 ms* |
| **Sieve (Full Pipeline)** | **1.000** | **1.000** | **1.000** | **0** | **0** | **18.87 ms*** |

*\*Observed locally on `2026-12-07` (`uv run sieve bench`); original release run measured `22.78 / 25.50 / 22.55 ms/page` depending on machine load.*

* **Explicit Caveat:** This benchmark was written alongside `sieve` as a **controlled sanity check** on these specific failure modes. The matcher's weights and thresholds (`0.45 / 0.55` text-math mix, `0.65` match cut-off, `dHash` Hamming veto of `15`) were set by hand while building this suite, so `F1 = 1.000` shows the pipeline catches these designed traps; it is **not** a held-out accuracy estimate across arbitrary scanned textbooks, multi-column layouts, or handwritten exams.

---

## Known Limitations

* **Digital PDFs only:** Scanned pages (`< 30` chars) are flagged `NEEDS_OCR`, not OCR'd internally.
* **Lexical, not algebraic:** Matches `x^2 + 3x` with `t^2 + 3t`, not `(x + 1)^2` with `x^2 + 2x + 1` or stacked multi-line LaTeX fractions.
* **Targeted v1 segmentation:** Handles standard numbered prefixes and standalone `3)` lines; multi-column reading order, `Q1.`/`Part I`, and nested `(1)` subparts remain open v2 work.

---

## Quickstart

```bash
# 1. Install dependencies with uv
uv sync --dev

# 2. Run the synthetic 3-way benchmark
uv run sieve bench

# 3. Inspect PDFs for page counts, diagrams, and NEEDS_OCR pages
uv run sieve inspect ./past_exams/

# 4. Compare target PDF(s) against an archive
uv run sieve compare \
  --target ./new_exam.pdf \
  --archive ./past_exams/ \
  --json out/diff.json \
  --md out/diff.md \
  --html out/diff.html

# 5. Find unburned practice problems not in past exams
uv run sieve gaps --bank ./practice_bank/ --tested ./past_exams/

# 6. Run test suite and linter
uv run pytest -v
uv run ruff check src tests
```

---

## Deeper Documentation
- [Technical & Visionary Dossier](docs/TECHNICAL_DOSSIER.md)
- [Failure Nodes (`FN-01`..`FN-03`)](docs/pras/failure-nodes.md)
