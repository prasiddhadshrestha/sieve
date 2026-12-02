# 03: Segmenter (`src/sieve/segmenter.py`)

**Status:** `UNDERSTOOD` (core slicing, diagram attachment & standalone-heading fix)

## Mental Model
`segmenter.py` slices a document's cleaned text lines into individual `ProblemBlock`s (`Problem 1`, `Problem 2`, ...) and attaches any diagrams whose vertical position (`y_ratio`) falls inside that problem's boundaries.

## Failure Node Caught Live (2026-12-02)
- On `Exam_1_Fall_2025.pdf` (`9` pages), `segmenter.py` initially returned only `3` blocks (`Problem 1`, `Problem 2`, `Problem 6`) — swallowing Problems `3`, `4`, and `5` into `Problem 2`.
- **Why:** LaTeX placed `3)`, `4)`, and `5)` on their own lines, while `_PROB_START_RE` required text starting with `[`, `(`, or `[A-Z]` on the **same** line.
- **Fix & Verification:** Updated `_PROB_START_RE` to also match standalone `3)` / `4.` at end-of-line (`$`). Re-running on `Exam_1_Fall_2025.pdf` split all `6` problems cleanly (`Problem 1` through `Problem 6`), and added `test_segmenter_splits_standalone_numbered_headings` (`14/14` pytest).
