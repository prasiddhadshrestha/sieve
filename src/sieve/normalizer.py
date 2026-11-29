"""Unicode math cleanup, prose tokenization, and variable alpha-renaming canonicalizer."""

from __future__ import annotations

import re

_UNICODE_MAP = str.maketrans(
    {
        "\u2212": "-",  # minus sign
        "\u2013": "-",  # en-dash
        "\u2014": "-",  # em-dash
        "\u00d7": "*",  # multiplication sign
        "\u00b7": "*",  # middle dot
        "\u00f7": "/",  # division sign
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2260": "!=",
        "\u221e": " inf ",
        "\u03c0": " pi ",
        "\u03b8": " theta ",
        "\u221a": " sqrt ",
        "\u00b2": "^2",
        "\u00b3": "^3",
        "\u2074": "^4",
        "\u2075": "^5",
    }
)

_MATH_FUNCS = frozenset(
    {
        "sin",
        "cos",
        "tan",
        "sec",
        "csc",
        "cot",
        "arcsin",
        "arccos",
        "arctan",
        "ln",
        "log",
        "exp",
        "sqrt",
        "lim",
        "inf",
        "pi",
        "theta",
        "dx",
        "dy",
        "dt",
        "du",
        "dz",
    }
)

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "your",
        "what",
        "which",
        "where",
        "when",
        "does",
        "have",
        "into",
        "then",
        "than",
        "each",
        "all",
        "are",
        "was",
        "were",
        "its",
        "use",
        "find",
        "compute",
        "evaluate",
        "determine",
        "points",
        "pts",
        "problem",
        "show",
        "work",
        "given",
        "below",
        "following",
        "function",
    }
)

# Matches expressions with math operators or functions (e.g. f(x) = (x^2 - 4)/(x - 2))
_MATH_SPAN_RE = re.compile(
    r"(?:(?:[a-zA-Z]\s*\(\s*[a-zA-Z](?:\s*,\s*[a-zA-Z])?\s*\)\s*=\s*)?"
    r"(?:(?:\b(?:sin|cos|tan|sec|csc|cot|ln|log|exp|sqrt|lim)\b|[a-zA-Z0-9_()\[\]|]+)"
    r"(?:\s*(?:->|<=|>=|!=|[+\-*/^=])\s*"
    r"(?:\b(?:sin|cos|tan|sec|csc|cot|ln|log|exp|sqrt|lim)\b|[a-zA-Z0-9_()\[\]|]+))+))"
)
_FUNC_DEF_PREFIX_RE = re.compile(r"^[a-zA-Z]\s*\(\s*[a-zA-Z](?:\s*,\s*[a-zA-Z])?\s*\)\s*=\s*")
_COLLAPSED_EXP_RE = re.compile(r"\b([a-zA-Z])(\d+)\b")
_COLLAPSED_COEFF_EXP_RE = re.compile(r"\b(\d+)([a-zA-Z])(\d+)\b")
_IDENT_RE = re.compile(r"\b[a-zA-Z]+\b")
_WORD_RE = re.compile(r"[a-zA-Z]{2,}")


def normalize_unicode_math(text: str) -> str:
    """Standardize common Unicode math operators, superscripts, and Greek glyphs."""
    return text.translate(_UNICODE_MAP)


def canonicalize_math_expression(expr: str) -> str:
    """Canonicalize a math expression via variable alpha-renaming (x^2+3x == t^2+3t)."""
    s = normalize_unicode_math(expr).strip().lower()
    # Drop leading function assignment like f(x) = or g(t) =
    s = _FUNC_DEF_PREFIX_RE.sub("", s)
    # Restore PDF-collapsed exponents such as 3x2 -> 3x^2 or t2 -> t^2
    s = _COLLAPSED_COEFF_EXP_RE.sub(r"\1\2^\3", s)
    s = _COLLAPSED_EXP_RE.sub(r"\1^\2", s)

    # Collapse whitespace around operators
    s = re.sub(r"\s+", "", s)
    # Normalize e^var vs exp(var)
    s = re.sub(r"\bd/d[a-z]\b", "d/dv", s)

    var_map: dict[str, str] = {}

    def _rename(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok in _MATH_FUNCS:
            if tok.startswith("d") and len(tok) == 2:
                return "dv"
            return tok
        if tok == "e":
            return "e"
        if len(tok) == 1:
            if tok not in var_map:
                var_map[tok] = f"v{len(var_map)}"
            return var_map[tok]
        return tok

    # Match letters separated from digits/operators (so 3x^2 catches x cleanly)
    canonical = re.sub(r"[a-z]+", _rename, s)
    return canonical


def extract_math_signatures(text: str) -> list[str]:
    """Extract and canonicalize math expressions embedded inside a problem block."""
    norm = normalize_unicode_math(text)
    sigs: list[str] = []
    seen: set[str] = set()

    for match in _MATH_SPAN_RE.finditer(norm):
        raw = match.group(0).strip()
        # Require at least one operator and at least one variable or math function
        if not re.search(r"[+\-*/^=]", raw):
            continue
        if not re.search(r"[a-zA-Z]", raw):
            continue
        # Skip plain English hyphenated compounds like "open-addressed" or "real-time"
        if re.fullmatch(r"[a-zA-Z]{2,}(?:-[a-zA-Z]{2,})+", raw):
            continue
        canon = canonicalize_math_expression(raw)
        if len(canon) >= 3 and canon not in seen:
            seen.add(canon)
            sigs.append(canon)

    return sigs


def extract_prose_tokens(text: str) -> list[str]:
    """Extract normalized non-stopword prose tokens for TF-IDF similarity."""
    norm = normalize_unicode_math(text).lower()
    tokens: list[str] = []
    for word in _WORD_RE.findall(norm):
        if word in _STOPWORDS:
            continue
        tokens.append(word)
    return tokens
