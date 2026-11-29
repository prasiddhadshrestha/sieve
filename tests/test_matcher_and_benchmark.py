"""Tests for dual-channel matcher and synthetic 3-way empirical benchmark."""

from __future__ import annotations

from sieve.benchmark import run_synthetic_benchmark


def test_synthetic_benchmark_sieve_beats_baselines() -> None:
    results = run_synthetic_benchmark()
    methods = {m["name"]: m for m in results["methods"]}

    naive = methods["naive_substring"]
    tfidf = methods["raw_tfidf"]
    sieve = methods["sieve_full"]

    # Sieve should achieve zero boilerplate FPs and zero diagram-conflict FPs
    assert sieve["boilerplate_fps"] == 0
    assert sieve["diagram_conflict_fps"] == 0
    assert sieve["f1"] > naive["f1"]
    assert sieve["f1"] > tfidf["f1"]
    assert sieve["f1"] == 1.0

    # Scanned page in target_01.pdf must be explicitly flagged NEEDS_OCR
    ocr_map = results["synthetic_corpus"]["ocr_pages_detected"]
    assert "target_01.pdf" in ocr_map
    assert len(ocr_map["target_01.pdf"]) == 1
