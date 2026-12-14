# 04: Boilerplate (`src/sieve/boilerplate.py`)

**Scope:** Cross-document recurring header, footer, and margin-logo filtering

## Mental Model
Instead of hardcoding header text, `boilerplate.py` learns recurring noise by counting across all PDFs in the folder.

## Key Rules
1. **Digit masking (`#`):** Replaces numbers (`"Page 1 of 3"` -> `"page # of #"`) so headers with changing page/quiz numbers still group together.
2. **Margin threshold (`>= 40%`, min `2` docs):** Lines or logos in the top/bottom `14%` of a page repeating across `>= 2` docs are treated as headers/footers/logos.
3. **Body threshold (`>= 50%`, min `3` docs):** Requiring at least `3` docs protects 2-document cloned problems from being deleted.
4. **Prefix guard:** Lines starting with `1.`, `Problem 2`, `(3)` are skipped so real repeated questions survive.

## Known Tradeoff (Logged 2026-12-02)
- If `3+` exams place `3)` on its own line and share the exact same plain-English prompt on the following line, that second line lacks a `3)` prefix and can be stripped as body boilerplate. Left as-is in v1 to avoid coupling `boilerplate.py` to `segmenter.py`.
