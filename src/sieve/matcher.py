"""Dual-channel matcher combining TF-IDF prose, canonical math signatures, and dHash diagrams."""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from sieve.boilerplate import learn_boilerplate, strip_boilerplate
from sieve.extractor import discover_pdfs, extract_pdf, hamming_distance
from sieve.models import (
    BlockComparison,
    CompareReport,
    DocumentExtract,
    MatchCandidate,
    MatchKind,
    ProblemBlock,
)
from sieve.segmenter import segment_document

VISUAL_MATCH_MAX_HAMMING = 8
VISUAL_CONFLICT_MIN_HAMMING = 15


def _snippet(text: str, max_len: int = 180) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def _build_idf(blocks: list[ProblemBlock]) -> dict[str, float]:
    n_docs = len(blocks)
    df: Counter[str] = Counter()
    for blk in blocks:
        df.update(set(blk.prose_tokens))
    return {tok: math.log((n_docs + 1.0) / (freq + 1.0)) + 1.0 for tok, freq in df.items()}


def _tfidf_vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    if not tokens:
        return {}
    tf = Counter(tokens)
    vec = {tok: (count / float(len(tokens))) * idf.get(tok, 1.0) for tok, count in tf.items()}
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm == 0.0:
        return {}
    return {tok: val / norm for tok, val in vec.items()}


def _cosine_sim(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    dot = sum(val * vec_b.get(tok, 0.0) for tok, val in vec_a.items())
    return max(0.0, min(1.0, dot))


def _char_ngrams(text: str, n: int = 3) -> set[str]:
    if len(text) < n:
        return {text}
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def _math_similarity(sigs_a: list[str], sigs_b: list[str]) -> float:
    """Compute canonical math similarity (exact set overlap + best trigram match)."""
    if not sigs_a or not sigs_b:
        return 0.0
    set_a = set(sigs_a)
    set_b = set(sigs_b)
    exact_jaccard = len(set_a & set_b) / float(len(set_a | set_b))
    if exact_jaccard >= 0.999:
        return 1.0

    # Pairwise best character-trigram Jaccard averaged over target signatures
    pair_scores: list[float] = []
    for sa in set_a:
        ga = _char_ngrams(sa, 3)
        best = 0.0
        for sb in set_b:
            if sa == sb:
                best = 1.0
                break
            gb = _char_ngrams(sb, 3)
            score = len(ga & gb) / float(len(ga | gb))
            if score > best:
                best = score
        pair_scores.append(best)

    avg_best = sum(pair_scores) / float(len(pair_scores))
    return max(exact_jaccard, avg_best)


def _min_diagram_hamming(blk_a: ProblemBlock, blk_b: ProblemBlock) -> int | None:
    if not blk_a.diagrams or not blk_b.diagrams:
        return None
    return min(
        hamming_distance(da.dhash, db.dhash)
        for da in blk_a.diagrams
        for db in blk_b.diagrams
    )


def match_blocks(
    target_blocks: list[ProblemBlock],
    archive_blocks: list[ProblemBlock],
    threshold: float = 0.65,
) -> list[BlockComparison]:
    """Compare every target ProblemBlock against all archive ProblemBlocks."""
    all_blocks = target_blocks + archive_blocks
    idf = _build_idf(all_blocks)
    target_vecs = [_tfidf_vector(b.prose_tokens, idf) for b in target_blocks]
    archive_vecs = [_tfidf_vector(b.prose_tokens, idf) for b in archive_blocks]

    results: list[BlockComparison] = []
    for t_idx, t_blk in enumerate(target_blocks):
        t_vec = target_vecs[t_idx]
        best: MatchCandidate | None = None
        best_kind: MatchKind = "NOVEL"

        for a_idx, a_blk in enumerate(archive_blocks):
            text_sim = _cosine_sim(t_vec, archive_vecs[a_idx])
            has_both_math = bool(t_blk.math_signatures and a_blk.math_signatures)
            math_sim = _math_similarity(t_blk.math_signatures, a_blk.math_signatures)

            if has_both_math:
                combined = 0.45 * text_sim + 0.55 * math_sim
            else:
                combined = text_sim

            hamming = _min_diagram_hamming(t_blk, a_blk)
            diagram_conflict = False
            visual_match = False

            if hamming is not None:
                if hamming <= VISUAL_MATCH_MAX_HAMMING:
                    visual_match = True
                    combined = max(combined, 0.85)
                elif hamming >= VISUAL_CONFLICT_MIN_HAMMING:
                    diagram_conflict = True
                    combined *= 0.45

            combined = round(max(0.0, min(1.0, combined)), 4)

            if best is None or combined > best.combined_score:
                best = MatchCandidate(
                    archive_doc=a_blk.doc_name,
                    archive_label=a_blk.problem_label,
                    archive_page=a_blk.page_start,
                    archive_snippet=_snippet(a_blk.raw_text),
                    combined_score=combined,
                    text_score=round(text_sim, 4),
                    math_score=round(math_sim, 4),
                    diagram_hamming=hamming,
                    diagram_conflict=diagram_conflict,
                )

                if diagram_conflict or combined < threshold:
                    best_kind = "NOVEL"
                elif visual_match and text_sim < 0.82:
                    best_kind = "VISUAL_MATCH"
                elif text_sim >= 0.82 and (not has_both_math or math_sim >= 0.85):
                    # Check if raw text differs mainly by variable renaming
                    raw_t = " ".join(t_blk.raw_text.lower().split())
                    raw_a = " ".join(a_blk.raw_text.lower().split())
                    if has_both_math and raw_t != raw_a and text_sim < 0.96:
                        best_kind = "RENAMED_CLONE"
                    else:
                        best_kind = "EXACT_CLONE"
                elif has_both_math and math_sim >= 0.85:
                    best_kind = "RENAMED_CLONE"
                else:
                    best_kind = "EXACT_CLONE"

        keep_match = best if (best_kind != "NOVEL" or (best and best.diagram_conflict)) else None
        results.append(
            BlockComparison(
                target_doc=t_blk.doc_name,
                target_label=t_blk.problem_label,
                target_page=t_blk.page_start,
                target_snippet=_snippet(t_blk.raw_text),
                kind=best_kind,
                best_match=keep_match,
            )
        )

    return results


def compare_corpora(
    target_paths: list[Path],
    archive_paths: list[Path],
    threshold: float = 0.65,
) -> CompareReport:
    """End-to-end deterministic comparison between target PDFs and an archive corpus."""
    t_files = discover_pdfs(target_paths)
    a_files = discover_pdfs(archive_paths)
    if not t_files:
        raise ValueError("No target PDF files found")
    if not a_files:
        raise ValueError("No archive PDF files found")

    t_docs: list[DocumentExtract] = [extract_pdf(p) for p in t_files]
    a_docs: list[DocumentExtract] = [extract_pdf(p) for p in a_files]

    all_docs = t_docs + a_docs
    profile = learn_boilerplate(all_docs)

    lines_pruned = 0
    logos_pruned = 0
    cleaned_targets: list[DocumentExtract] = []
    cleaned_archives: list[DocumentExtract] = []

    for doc in t_docs:
        cdoc, lp, gp = strip_boilerplate(doc, profile)
        cleaned_targets.append(cdoc)
        lines_pruned += lp
        logos_pruned += gp

    for doc in a_docs:
        cdoc, lp, gp = strip_boilerplate(doc, profile)
        cleaned_archives.append(cdoc)
        lines_pruned += lp
        logos_pruned += gp

    t_blocks = [blk for doc in cleaned_targets for blk in segment_document(doc)]
    a_blocks = [blk for doc in cleaned_archives for blk in segment_document(doc)]

    comparisons = match_blocks(t_blocks, a_blocks, threshold=threshold)

    ocr_warnings: dict[str, list[int]] = {}
    for doc in all_docs:
        if doc.ocr_warning_pages:
            ocr_warnings[doc.name] = doc.ocr_warning_pages

    counts = {
        "EXACT_CLONE": sum(1 for c in comparisons if c.kind == "EXACT_CLONE"),
        "RENAMED_CLONE": sum(1 for c in comparisons if c.kind == "RENAMED_CLONE"),
        "VISUAL_MATCH": sum(1 for c in comparisons if c.kind == "VISUAL_MATCH"),
        "NOVEL": sum(1 for c in comparisons if c.kind == "NOVEL"),
    }

    return CompareReport(
        target_docs=len(t_docs),
        archive_docs=len(a_docs),
        total_target_blocks=len(t_blocks),
        total_archive_blocks=len(a_blocks),
        boilerplate_lines_pruned=lines_pruned,
        boilerplate_logos_pruned=logos_pruned,
        ocr_warnings=ocr_warnings,
        counts=counts,
        comparisons=comparisons,
    )
