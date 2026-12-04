# sieve

Finds duplicate and near-duplicate STEM questions across digital PDFs without calling an LLM API.

[![CI](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml/badge.svg)](https://github.com/prasiddhadshrestha/sieve/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#quickstart)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Why normal text diff fails here

Comparing two STEM exam PDFs sounds like a 10-line text-diff script, until you run it on real math or physics tests. In practice, naive string matching fails in both directions because STEM document comparison is a **symbolic and visual problem**, not just a text problem:

1. **Shared headers and footers:** Page numbers, course headers, and exam instructions repeat across every file and inflate naive similarity scores.
2. **Renamed math variables:** `x^2 + 3x` and `t^2 + 3t` are the same problem, but raw string matching treats them as different.
3. **Same prompt, different figure:** Two questions can share identical text (*"Determine intervals of continuity for the plotted figure below"*) while showing completely different graphs.

---

## How it works

1. **Extract (`extractor.py`):** Reads text lines, bounding coordinates, embedded images, and clustered vector-drawn figures via PyMuPDF. Image-only or low-text pages (`< 30` chars) are flagged explicitly as `NEEDS_OCR`.
2. **Strip boilerplate (`boilerplate.py`):** Learns lines and margin logos that repeat across most documents in a corpus and strips them, while protecting numbered problem stems and 2-document clones.
3. **Slice (`segmenter.py`):** Splits each cleaned page into individual problem blocks.
4. **Normalize (`normalizer.py`):** Standardizes Unicode math operators, repairs PDF-collapsed exponents (`3x2 -> 3x^2`), and alpha-renames single-letter variables to canonical placeholders (`v0`, `v1`, ...).
5. **Match and check diagrams (`matcher.py`):** Combines prose TF-IDF cosine, math-token overlap, and a 64-bit perceptual image hash (`dHash`). If text matches (`VISUAL_MATCH` / prose overlap) but the diagram hash differs by `>= 15` bits, the match is vetoed (`DIAGRAM_CONFLICT`).

---

## What is verified (and what is not)

* **Unit tests and lint:** `14/14` passing (`pytest`), `0` lint issues (`ruff`).
* **Preliminary synthetic benchmark (`uv run sieve bench`):** Evaluated on a self-written 6-PDF, 7-page synthetic suite (ReportLab + Pillow) containing shared boilerplate, 1 exact repeat, 3 variable-renamed repeats, 1 reworded visual match, 1 same-text/different-diagram trap, 2 novel problems, and 1 scanned image-only page:

| Method | Precision | Recall | F1 | Boilerplate FPs | Diagram-Conflict FPs | Speed (ms/page) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Naive Substring Baseline** | 0.333 | 0.200 | 0.250 | 2 | 0 | 22.78 ms |
| **Raw TF-IDF Cosine Baseline** | 0.500 | 0.200 | 0.286 | 0 | 1 | 25.50 ms |
| **Sieve (Full Pipeline)** | **1.000** | **1.000** | **1.000** | **0** | **0** | **22.55 ms** |

* **Caveat:** That benchmark was written alongside the tool to verify these specific failure modes; it is a controlled sanity check, not proof of general accuracy across arbitrary real-world scanned or multi-column textbooks.

---

## So what?

- **Catching base-level traps before an LLM touches them:** Sending raw exam PDFs straight to a Vision LLM invites expensive context bloat and hallucinated matches on look-alike graphs. `sieve` resolves boilerplate, variable renames (`x^2` vs. `t^2`), and diagram mismatches deterministically in `22.55 ms/page` for `$0`, either replacing the LLM call completely or handing upstream tools cleaner, pre-audited blocks.
- **Who benefits:** Students hunting unburned practice problems across large problem banks (`sieve gaps`), and instructors checking for accidental exam repeats offline without leaking unpublished exams to cloud APIs.
- **Trade-off:** Staying deterministic and fast means `sieve` operates lexically on digital PDFs rather than running heavy OCR or full algebraic CAS equivalence (which are intentionally delegated to upstream tools like `ocrmypdf` or `SymPy`).

---

## Known limitations

* **Digital PDFs only:** Does not run OCR internally; scanned pages are flagged `NEEDS_OCR` for upstream tools (`ocrmypdf` / Tesseract).
* **Single-line math normalization:** Stacked multi-line LaTeX fractions or custom Type3 font glyphs are not reconstructed.
* **Lexical, not algebraic:** Matches `x^2 + 3x` with `t^2 + 3t`, not `(x + 1)^2` with `x^2 + 2x + 1`.

---

## Quickstart

```bash
# 1. Install dependencies with uv
uv sync --dev

# 2. Run the synthetic 3-way benchmark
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
├── pyproject.toml                 # Core deps (pymupdf, pillow, pydantic, typer)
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
