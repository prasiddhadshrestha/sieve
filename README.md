# Sieve (`sieve-diff`)

**Deterministic, zero-LLM PDF repeat detector and gap checker for STEM documents.**

[![CI](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml/badge.svg)](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#10-second-quickstart)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Give Sieve a folder of archive PDFs (past exams, worksheets, question banks) and a target PDF. Without calling an LLM API, Sieve identifies exact repeats, math problems disguised by renamed variables (`x^2 + 3x` vs. `t^2 + 3t`), visually reused diagrams, and genuinely novel/untested problems, while flagging scanned image-only pages as `NEEDS_OCR`.

---

## System Pipeline

```mermaid
flowchart LR
    PDF["Archive + Target PDFs"] --> EXT["PyMuPDF Extractor (Text + dHash + NEEDS_OCR)"]
    EXT --> BP["Cross-Doc Boilerplate & Logo Sieve"]
    BP --> SEG["Atomic Problem Segmenter"]
    SEG --> NORM["Prose TF-IDF + Math Variable Renamer"]
    NORM --> MATCH["Dual-Channel Matcher & Diagram Guard"]
    MATCH --> OUT["JSON / Markdown / Offline HTML Diff"]
```

### Why Standard Search Fails on Technical PDFs
1. **Boilerplate Poisoning:** Shared headers, page numbers, and cover rules (`"No calculators or wireless earbuds permitted"`) trigger false matches across unrelated PDFs. Sieve learns recurring headers, footers, and repeated margin logos automatically across the corpus without hardcoded rules, while preserving numbered problem lines and 2-document clones.
2. **Variable-Renamed Math:** Changing `f(x) = (x^2 - 4)/(x - 2)` to `g(t) = (t^2 - 4)/(t - 2)` breaks literal search and drops raw TF-IDF similarity. Sieve normalizes Unicode operators, repairs PDF-collapsed exponents (`3x2 -> 3x^2`), and alpha-renames single-letter variables canonically (`v0, v1, ...`).
3. **Diagram-Heavy Traps:** Two different graph questions often share identical prompt wording (*"Determine intervals of continuity for the plotted figure below"*). Sieve hashes embedded figures with a 64-bit perceptual difference hash (`dHash` via Pillow): matching diagrams catch reworded visual repeats (`VISUAL_MATCH`), while conflicting diagrams block false clone matches (`DIAGRAM_CONFLICT`).
4. **Silent Failure on Scans:** Image-only scanned pages extract zero text. Sieve detects low-text pages (`< 30 chars` with embedded images) and flags them explicitly as `NEEDS_OCR` in CLI, JSON, Markdown, and HTML outputs.

---

## Verified Synthetic Benchmark

Reproducible via `uv run sieve bench` (synthesizes a 6-PDF, 7-page labeled STEM suite using ReportLab + Pillow containing shared boilerplate rules, exact clones, 3 variable-renamed math clones, 1 reworded visual match, 1 same-text/different-diagram trap, 2 novel problems, and 1 scanned image-only page; measured on Python 3.12.13):

| Method | Precision | Recall | F1 | Boilerplate FPs | Diagram-Conflict FPs | Speed (ms/page) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Naive Substring Baseline** | 0.333 | 0.200 | 0.250 | 2 | 0 | 22.78 ms |
| **Raw TF-IDF Cosine Baseline** | 0.500 | 0.200 | 0.286 | 0 | 1 | 25.50 ms |
| **Sieve (Full Pipeline)** | **1.000** | **1.000** | **1.000** | **0** | **0** | **22.55 ms** |

* **Sieve Classifications:** `EXACT_CLONE=1`, `RENAMED_CLONE=3`, `VISUAL_MATCH=1`, `NOVEL=3`
* **Boilerplate Pruned:** `22` recurring header/rule/footer lines stripped automatically
* **OCR Guard:** Flagged `target_01.pdf` page `2` (`NEEDS_OCR`) cleanly

---

## What's the Catch? (Known Limitations)

* **Digital PDFs Only (No Built-in OCR):** Sieve is built for selectable-text digital PDFs (LaTeX, Word, ReportLab, Google Docs exports) with embedded figures. It intentionally refuses to run slow OCR internally; scanned pages are flagged `NEEDS_OCR` so you can run `ocrmypdf` or Tesseract upstream if needed.
* **Complex Two-Line PDF Math Layouts:** Some LaTeX/Type3 PDFs break stacked fractions across separate text spans (`x^2 - 1` on one line, `x - 1` on the next). Sieve normalizes single-line operators and collapsed exponents, not full 2D optical math reconstruction.
* **Lexical Alpha-Renaming, Not Algebraic Simplification:** Sieve matches `x^2 + 3x` against `t^2 + 3t`, but does not algebraically expand `(x + 1)^2` into `x^2 + 2x + 1` (by design, to stay fast and dependency-light without a CAS solver).

---

## 10-Second Quickstart

```bash
# 1. Install dependencies with uv
uv sync --dev

# 2. Run the reproducible 3-way synthetic benchmark
uv run sieve bench

# 3. Inspect a folder of PDFs for page counts, diagrams, and NEEDS_OCR pages
uv run sieve inspect ./past_exams/

# 4. Compare target PDF(s) against an archive and generate reports
uv run sieve compare \
  --target ./new_exam.pdf \
  --archive ./past_exams/ \
  --json out/diff.json \
  --md out/diff.md \
  --html out/diff.html

# 5. Find practice problems that have never appeared in past exams
uv run sieve gaps --bank ./practice_bank/ --tested ./past_exams/

# 6. Run test suite and linter
uv run pytest -v
uv run ruff check src tests
```

---

## Repository Layout

```text
sieve/
├── .github/workflows/ci.yml       # Ruff + Pytest + synthetic benchmark CI
├── .gitattributes                 # Cross-platform LF normalization
├── pyproject.toml                 # Lean core deps (pymupdf, pillow, pydantic, typer)
├── src/sieve/
│   ├── benchmark.py               # Synthetic PDF generator & 3-way evaluator
│   ├── boilerplate.py             # Cross-doc frequency + spatial margin sieve
│   ├── cli.py                     # Typer CLI (inspect, compare, gaps, bench)
│   ├── extractor.py               # PyMuPDF text/image extraction + 64-bit dHash
│   ├── matcher.py                 # Dual-channel TF-IDF + math + diagram conflict guard
│   ├── models.py                  # Pydantic v2 schemas
│   ├── normalizer.py              # Unicode math cleanup + variable alpha-renamer
│   ├── report.py                  # JSON, Markdown, and zero-CDN HTML diff emitters
│   └── segmenter.py               # Atomic numbered problem splitter
└── tests/                         # Unit, integration, benchmark, and CLI tests
```

## License

MIT License. See [LICENSE](LICENSE).
