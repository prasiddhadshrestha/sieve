"""Tests for Unicode math cleanup and variable alpha-renaming canonicalization."""

from __future__ import annotations

from sieve.normalizer import (
    canonicalize_math_expression,
    extract_math_signatures,
    extract_prose_tokens,
    normalize_unicode_math,
)


def test_unicode_math_normalization() -> None:
    raw = "f(x) = x² − 3·x + √x ≤ ∞"
    norm = normalize_unicode_math(raw)
    assert "x^2" in norm
    assert "-" in norm
    assert "*" in norm
    assert "sqrt" in norm
    assert "<=" in norm


def test_variable_alpha_renaming_equivalence() -> None:
    s1 = canonicalize_math_expression("f(x) = (x^2 - 4)/(x - 2)")
    s2 = canonicalize_math_expression("g(t) = (t^2 - 4)/(t - 2)")
    assert s1 == s2

    imp1 = canonicalize_math_expression("x^2*y + y^3 = 2")
    imp2 = canonicalize_math_expression("u^2*v + v^3 = 2")
    assert imp1 == imp2


def test_collapsed_pdf_exponents_match_explicit_carets() -> None:
    s1 = canonicalize_math_expression("3x2 - 6x + 1")
    s2 = canonicalize_math_expression("3t^2 - 6t + 1")
    assert s1 == s2


def test_extract_math_signatures_skips_english_hyphens() -> None:
    prose = "An open-addressed real-time cache stores f(z) = (4z^2 + 1)/(2z^2 - 5)."
    sigs = extract_math_signatures(prose)
    assert len(sigs) == 1
    assert sigs[0] == "(4v0^2+1)/(2v0^2-5)"


def test_prose_tokens_drop_stopwords() -> None:
    toks = extract_prose_tokens("Find the derivative of the following function carefully.")
    assert "derivative" in toks
    assert "carefully" in toks
    assert "the" not in toks
    assert "function" not in toks
