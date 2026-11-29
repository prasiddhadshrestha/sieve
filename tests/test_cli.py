"""End-to-end CLI tests via Typer CliRunner."""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from typer.testing import CliRunner

from sieve.cli import app

runner = CliRunner()


def _write_pdf(path: Path, lines: list[str]) -> Path:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 740
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 24
    c.save()
    return path


def test_cli_version_and_bench(tmp_path: Path) -> None:
    v_res = runner.invoke(app, ["version"])
    assert v_res.exit_code == 0
    assert "sieve" in v_res.stdout

    out_json = tmp_path / "bench.json"
    b_res = runner.invoke(app, ["bench", "--out", str(out_json)])
    assert b_res.exit_code == 0
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(data["methods"]) == 3


def test_cli_inspect_compare_and_gaps(tmp_path: Path) -> None:
    arch = tmp_path / "archive"
    targ = tmp_path / "target"
    arch.mkdir()
    targ.mkdir()

    _write_pdf(
        arch / "past_1.pdf",
        [
            "Exam Rules: No calculators permitted.",
            "1. Compute the derivative of f(x) = (x^2 - 4)/(x - 2).",
        ],
    )
    _write_pdf(
        arch / "past_2.pdf",
        [
            "Exam Rules: No calculators permitted.",
            "1. Prove that p(x) = x^3 + e^x - 2 has a root on [0, 1].",
        ],
    )
    _write_pdf(
        targ / "new_1.pdf",
        [
            "Exam Rules: No calculators permitted.",
            "1. Compute the derivative of g(t) = (t^2 - 4)/(t - 2).",
            "2. Explain false sharing across CPU L1 cache lines.",
        ],
    )

    insp = runner.invoke(app, ["inspect", str(targ)])
    assert insp.exit_code == 0
    assert "new_1.pdf" in insp.stdout

    json_out = tmp_path / "diff.json"
    md_out = tmp_path / "diff.md"
    html_out = tmp_path / "diff.html"
    cmp_res = runner.invoke(
        app,
        [
            "compare",
            "--target",
            str(targ),
            "--archive",
            str(arch),
            "--json",
            str(json_out),
            "--md",
            str(md_out),
            "--html",
            str(html_out),
        ],
    )
    assert cmp_res.exit_code == 0
    assert json_out.exists()
    assert md_out.exists()
    assert html_out.exists()
    assert "http://" not in html_out.read_text(encoding="utf-8")

    gaps_res = runner.invoke(app, ["gaps", "--bank", str(targ), "--tested", str(arch)])
    assert gaps_res.exit_code == 0
    assert "Untested / Novel Problems: 1 of 2" in gaps_res.stdout
