# PRAS.md: Engineering Ownership Notebook (`sieve`)

*This is not a README or launch pitch. It is my working engineering notebook: what I understand about `sieve`, what broke, what I verified, and what I still need to audit.*

## Why I Built This
While auditing large sets of STEM PDFs (past exams vs. practice banks), I kept running into two failures:
1. LLMs either burned context or hallucinated repeat/novel counts when asked to cross-check dozens of PDFs.
2. Standard text diffing broke on shared headers/footers, renamed math variables (`x^2` vs `t^2`), and identical prompts with different figures.

So `sieve` is a rule-based, zero-LLM CLI utility (`CHOTE GIT` scoped tool) that compares digital STEM PDFs deterministically.

---

## Ownership Status Map (Honest Audit)

| Module | Status | What I Know / Verified | Notebook Link |
| :--- | :--- | :--- | :--- |
| **System Pipeline** | `UNDERSTOOD` | Understand the 5-stage flow (`extract -> boilerplate -> segment -> normalize -> match`). | [00-project-model.md](docs/pras/00-project-model.md) |
| `extractor.py` | `UNDERSTOOD` *(raster vs vector)* | Traced live on a real 9-page calculus exam PDF; caught & fixed the vector-drawing blind spot (`13/13` pytest). Still need to inspect raw `dHash` bit-math in detail. | [01-extractor.md](docs/pras/01-extractor.md) |
| `normalizer.py` | `UNDERSTOOD` *(alpha-renaming)* | Understand `e` constant protection, squished-exponent repair (`3x2 -> 3x^2`), and `v0, v1` variable renaming. | [02-normalizer.md](docs/pras/02-normalizer.md) |
| `boilerplate.py` | `UNDERSTOOD` | Understand `#` digit masking, `2` margin / `3` body thresholds, prefix guard, and second-line tradeoff. | [04-boilerplate.md](docs/pras/04-boilerplate.md) |
| `segmenter.py` | `UNDERSTOOD` *(heading split fix)* | Traced live on a 9-page exam PDF; caught & fixed standalone `3)`/`4)`/`5)` line-split edge case (`14/14` pytest). | [03-segmenter.md](docs/pras/03-segmenter.md) |
| `matcher.py` | `UNDERSTOOD` | Verified 3-channel match (`0.45 * text + 0.55 * math`) and `dHash` visual veto (`<= 8` bits match boost, `>= 15` bits conflict forces `NOVEL` even at `1.0` text similarity). | [src/sieve/matcher.py](src/sieve/matcher.py) |
| `benchmark.py` | `UNDERSTOOD` | Audited the `6`-PDF synthetic generator and why `1.000 F1` is a controlled sanity check, not general proof. | [05-benchmark.md](docs/pras/05-benchmark.md) |
| `cli.py`, `models.py`, `report.py` | `D1` | Plumbing layer: Typer/CLI entrypoints, dataclasses (`ProblemBlock`, `CompareReport`), and markdown/JSON report formatting. | *(D1 plumbing)* |
| **Failure Nodes** | `ACTIVE` | Logged the PyMuPDF vector-drawing + empty-rect axis bug caught during live testing. | [failure-nodes.md](docs/pras/failure-nodes.md) |

---

## What I Still Need to Investigate
- Trace `segmenter.py` on multi-column or nested `(a)`, `(b)`, `(c)` subparts.
- Inspect `benchmark.py` directly so I can verify how positive/negative pairs were labeled.
- Understand exact `dHash` bit-comparison (`hamming_distance`) on rotated or flipped figures.
