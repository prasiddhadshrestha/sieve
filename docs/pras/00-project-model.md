# 00: Project Mental Model (`sieve`)

**Status:** `PARTIAL` (high-level flow understood; downstream modules `segmenter.py` and `benchmark.py` still `UNVERIFIED`)

## Core Idea
`sieve` answers one question: given Archive PDFs and Target PDFs, which STEM questions are repeats and which are new?

## 5-Stage Pipeline
1. **Extract (`extractor.py`):** Pull text lines (`y_ratio`), embedded/vector diagrams (`dHash`), and flag image-only scans as `NEEDS_OCR`.
2. **Strip Boilerplate (`boilerplate.py`):** Drop recurring headers/footers/logos across documents without erasing numbered problem stems.
3. **Slice (`segmenter.py`):** Split each page into individual problem blocks.
4. **Normalize (`normalizer.py`):** Standardize math symbols and alpha-rename variables (`x -> v0`, `t -> v0`).
5. **Match (`matcher.py`):** Combine prose similarity, math signature overlap, and diagram `dHash` checks (vetoing text matches when diagrams disagree).
