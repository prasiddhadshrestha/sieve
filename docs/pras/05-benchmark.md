# 05: Synthetic Benchmark (`src/sieve/benchmark.py`)

**Scope:** Controlled 6-PDF synthetic trap benchmark (`1.000 F1`, `22.55 ms/page`)

## Mental Model
`benchmark.py` generates a controlled, labeled `6`-PDF (`7`-page) synthetic exam suite in a temp directory (`4` archive PDFs, `2` target PDFs, `3` PNG diagrams, `1` simulated scanned page) and compares three matchers on the exact same files:
1. **Naive Substring (`0.250 F1`):** Triggered by shared exam rules (`2` boilerplate false positives) and misses renamed variables.
2. **Raw TF-IDF Cosine (`0.286 F1`):** Misses variable renaming (`x` -> `t`) and fails the same-text/different-diagram trap (`1` diagram false positive).
3. **Sieve (`1.000 F1`, `22.55 ms/page`):** Clears all `5` true repeats and `3` non-repeats (`0` FPs, `0` FNs).

## Honest Caveat
This is a **self-written sanity benchmark** testing the exact 4 failure modes `sieve` was built to solve. It does not prove general accuracy on uncurated real-world textbooks, scanned exams, or multi-column layouts.
