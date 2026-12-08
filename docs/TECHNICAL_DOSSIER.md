# `sieve`: Technical & Engineering Dossier (`v0.1.0`)

Complete technical specification, architectural rationale, verified benchmark outputs, real-world failure nodes (`FN-01`..`FN-03`), and explicit boundary ledger for `prasiddhadshrestha/sieve` (`PUBLIC`, `14/14` pytest, `0` ruff, `OWNGIT` `CERT-003` `ZONE 2: OWNED`).

> **Epistemic Discipline:** This dossier separates (1) **Verified Implementation Facts**, (2) **Historically Documented Decisions**, (3) **Retrospective Engineering Analysis**, and (4) **Proposed Future Directions**.

---

## 1. Central Engineering Theme (Retrospective Framing)

**Core Question:**
> *How do we establish reliable equivalence between documents when their textual, mathematical, and visual representations are inconsistent?*

In STEM PDF comparison, naive text diffing breaks in both directions:
- Identical administrative headers inflate similarity across unrelated documents.
- Variable renaming (`f(x) = x^2 + 3x` vs. `g(t) = t^2 + 3t`) causes false negatives.
- Identical problem stems paired with different plotted figures cause false positives (`1.0` text similarity masking a visual mismatch).
- Vector-drawn LaTeX/TikZ graphs are invisible to raster image extractors (`get_images()`).

`sieve` addresses this as a **deterministic, zero-LLM 5-stage pipeline** (`v0.1.0`) operating in `~19-23 ms/page` at `$0` API cost.

---

## 2. Verified Five-Stage Architecture (`src/sieve/`)

| Stage & File | Preserves | Discards | Key Constants / Rules (Verified in Source) |
| :--- | :--- | :--- | :--- |
| **1. `extractor.py`** | Text lines + `y_ratio`, raster images, clustered vector figures, `64`-bit `dHash`, `NEEDS_OCR` flag. | Micro-paths (`< 2.0` pt) & tiny icons (`< 48` px). | `MIN_TEXT_CHARS_FOR_DIGITAL = 30`, `MIN_DIAGRAM_PX = 48`, `MIN_VECTOR_PATHS_PER_FIGURE = 4`, `VECTOR_CLUSTER_PAD_PT = 14.0`. |
| **2. `boilerplate.py`** | Numbered stems (`_PROB_PREFIX_RE`) and 2-doc clones. | Recurring headers, footers, margin logos. | `#` digit masking; `margin_band = 0.14`; `body_threshold = max(3, ceil(0.5 * N))`; `margin_threshold = max(2, ceil(0.4 * N))`. |
| **3. `segmenter.py`** | Atomic `ProblemBlock`s + vertically bound diagrams (`y_ratio`). | Cover/intro text before the first numbered heading; `< 20`-char blocks. | Matches `Problem/Question/Exercise/Example N`, `(N)`, and `N.` / `N)` including standalone end-of-line (`$`). |
| **4. `normalizer.py`** | Normalized prose tokens + alpha-renamed math signatures (`v0`, `v1`, ...). | `f(x) =` prefixes, whitespace, raw variable letters. | Repairs `3x2 -> 3x^2`; protects `_MATH_FUNCS` (`sin`, `cos`, `ln`, `lim`, etc.) and Euler's `e`. |
| **5. `matcher.py`** | `EXACT_CLONE`, `RENAMED_CLONE`, `VISUAL_MATCH`, or `NOVEL`. | Matches with conflicting diagrams (`>= 15` bits). | `0.45 * text_sim + 0.55 * math_sim` (default threshold `0.65`); `dHash <= 8` boosts to `>= 0.85`; `dHash >= 15` multiplies by `0.45` and forces `NOVEL`. |

*(Plumbing at `D1`: `cli.py`, `models.py`, `report.py`.)*

---

## 3. Retrospective Engineering Analysis: Why These Decisions Matter

1. **Why a Multiplicative Visual Veto (`combined *= 0.45` + Forced `NOVEL`) Instead of Additive Weighting:**
   If diagram similarity were merely averaged into the score (`e.g. 0.7 * text + 0.3 * image`), two questions with `text_sim = 1.0` would still score `0.70 >= 0.65` and pass as duplicates even when their graphs completely disagree. Treating `hamming >= 15` as a **hard structural veto** enforces the invariant that identical prose cannot override conflicting geometry.
2. **Why Corpus-Level Frequency Counting (`>= 3` Body Docs) Instead of Hardcoded Regex Headers:**
   Hardcoded header patterns break on every new course template. Digit-masking (`"Page 1 of 3" -> "page # of #"`) + requiring `>= 3` documents for body lines preserves genuine 2-document problem clones while pruning template headers.
3. **Why Lexical Alpha-Renaming Instead of `SymPy` or LLMs:**
   PDF extraction frequently collapses exponents (`3x2`) and fragments formatting; lexical normalization + left-to-right alpha-renaming handles variable swaps cleanly with zero external CAS fragility or API latency/privacy cost.
4. **Known Coupling Tradeoff (Historically Documented `2026-12-02`):**
   If `3+` exams place `3)` on its own line and share identical plain-English text on the next line, `boilerplate.py` sees the second line without a `3)` prefix and can strip it. Intentionally left decoupled in `v0.1.0`.

---

## 4. Historically Documented Failure Nodes (`docs/pras/failure-nodes.md`)

Running `sieve` against a real 9-page digital calculus exam uncovered three concrete failures:

| ID | Module | Observed Failure | Root Cause | Fix & Verified Scope |
| :--- | :--- | :--- | :--- | :--- |
| **`FN-01`** | `extractor.py` | Page 2 plotted graph returned `dhashes=[]`. | Only inspected `page.get_images()`, missing LaTeX/TikZ vector paths (`page.get_drawings()`). | Added `_extract_vector_diagrams()` (`>= 4` paths, `>= 48x48` pt). |
| **`FN-02`** | `extractor.py` | Vector cluster test returned `diagrams=[]` despite 4 paths. | Pure horizontal/vertical axis lines have `0` height/width; PyMuPDF sets `is_empty=True`, so `crect.intersects()` returned `False`. | Padded `crect` by `14.0` pt before `.intersects()` (`13/13` pytest). |
| **`FN-03`** | `segmenter.py` | 9-page exam merged Pages 3-6 into `Problem 2` (`3` blocks instead of `6`). | `_PROB_START_RE` required text on the same line after `3)` / `3.`, missing standalone `"3)"` headings. | Added `$` end-of-line match (`14/14` pytest). Targeted v1 fix; multi-column & `Q1.`/`Part I` remain v2 limits. |

---

## 5. Verified Benchmark & Honest Caveats

- **Test & Lint (`2026-12-07`):** `14/14` passing (`uv run pytest -v`, `6.30s`), `0` lint issues (`uv run ruff check src tests`), GitHub Actions CI green.
- **Controlled 6-PDF / 7-Page Synthetic Benchmark (`uv run sieve bench`, `8` target blocks):**

| Method | Precision | Recall | F1 | Boilerplate FPs | Diagram-Conflict FPs | Live Speed (`2026-12-07`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Naive Substring** | 0.333 | 0.200 | 0.250 | 2 | 0 | 19.68 ms/page |
| **Raw TF-IDF Cosine** | 0.500 | 0.200 | 0.286 | 0 | 1 | 18.29 ms/page |
| **`sieve` Full Pipeline** | **1.000** | **1.000** | **1.000** | **0** | **0** | **18.87 ms/page** |

**Explicit Epistemic Boundary:** This benchmark is a **self-written sanity check** testing the exact 4 failure modes `sieve` was built to solve. It is **not** general accuracy proof on uncurated scanned textbooks, multi-column layouts, or noisy real-world archives.

---

## 6. Proposed Future Directions (Unbuilt / Deferred)
1. **Multi-Column & Nested Subpart Segmentation (`segmenter.py` v2):** Reading-order sorting and `Q1.`/`Part I`/`(a)` subpart handling.
2. **Optional Algebraic Equivalence Adapter (`SymPy`):** Only if real-world corpora demonstrate frequent false negatives from expanded vs. factored polynomials (`(x+1)^2` vs. `x^2+2x+1`).
3. **Real-Corpus Evaluation Suite:** Evaluating precision/recall on an uncurated multi-course archive beyond the 6-PDF synthetic sanity suite.
