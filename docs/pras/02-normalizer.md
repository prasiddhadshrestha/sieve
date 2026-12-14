# 02: Normalizer (`src/sieve/normalizer.py`)

**Scope:** Unicode math normalization, alpha-renaming, and constant protection

## Mental Model
Turns messy PDF math text into canonical signatures so `f(x) = 3x^2 + 2x` and `g(t) = 3t^2 + 2t` produce the exact same signature (`3v0^2+2v0`).

## What I Understand
1. Maps Unicode math glyphs (`−`, `²`, `×`) to plain ASCII.
2. Drops leading `f(x) =` / `g(t) =` wrappers.
3. Repairs PDF-collapsed exponents (`3x2` -> `3x^2`).
4. Renames single-letter variables left-to-right (`v0`, `v1`, ...), while protecting math words (`sin`, `cos`, `ln`, `lim`) and Euler's number `"e"` so `e^x` and `e^t` both become `e^v0`.

## Known Edge Cases / Notes
- Integration constants like `+ C` vs `+ k` get renamed (`v1`), which helps matching, whereas `e` used as a generic variable would stay `e`.
- Lexical only: does not expand `(x + 1)^2` into `x^2 + 2x + 1`.
