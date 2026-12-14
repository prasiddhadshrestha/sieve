# 03: Segmenter (`src/sieve/segmenter.py`)

**Scope:** Problem-block slicing, vertical diagram binding, and standalone-heading parsing

## Mental Model
`segmenter.py` slices a document's cleaned text lines into individual `ProblemBlock`s (`Problem 1`, `Problem 2`, ...) and attaches any diagrams whose vertical position (`y_ratio`) falls inside that problem's boundaries.

## Failure Node Caught Live (2026-12-02)
- On a real 9-page calculus exam PDF, `segmenter.py` initially returned only `3` blocks (`Problem 1`, `Problem 2`, `Problem 6`) — swallowing Problems `3`, `4`, and `5` into `Problem 2`.
- **Why:** LaTeX placed `3)`, `4)`, and `5)` on their own lines, while `_PROB_START_RE` required text starting with `[`, `(`, or `[A-Z]` on the **same** line.
- **Fix & Verification:** Updated `_PROB_START_RE` to also match standalone `3)` / `4.` at end-of-line (`$`). Re-running on the same PDF split all `6` problems cleanly (`Problem 1` through `Problem 6`), and added `test_segmenter_splits_standalone_numbered_headings` (`14/14` pytest).

## Honest Scope & v2 Limitation
This is a **targeted edge-case fix**, not a universal PDF segmenter. Other layouts can still break `_PROB_START_RE` in v1 (multi-column reading order, lettered headers like `Q1.`/`Part I`, nested `(1)` subparts mistaken for top-level problems, or detached margin numbers). Those remain v2 candidates if broader layout support is needed.
