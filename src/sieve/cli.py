"""Typer CLI entrypoint for Sieve."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from sieve import __version__
from sieve.benchmark import run_synthetic_benchmark
from sieve.extractor import discover_pdfs, extract_pdf
from sieve.matcher import compare_corpora
from sieve.report import render_markdown_report, write_html_report, write_json_report

app = typer.Typer(
    name="sieve",
    help="Deterministic, zero-LLM PDF repeat detector and gap checker for STEM documents.",
    no_args_is_help=True,
)


@app.command()
def version() -> None:
    """Print the installed Sieve version."""
    typer.echo(f"sieve {__version__}")


@app.command()
def inspect(
    paths: list[Path] = typer.Argument(..., help="PDF file(s) or directories to inspect."),
) -> None:
    """Inspect PDFs for page counts, extracted diagram hashes, and scanned NEEDS_OCR pages."""
    pdfs = discover_pdfs(paths)
    if not pdfs:
        typer.echo("No PDFs found.")
        raise typer.Exit(code=1)

    for pdf_path in pdfs:
        doc = extract_pdf(pdf_path)
        diags = sum(len(p.diagrams) for p in doc.pages)
        ocr_str = (
            f"NEEDS_OCR pages={doc.ocr_warning_pages}" if doc.ocr_warning_pages else "digital OK"
        )
        typer.echo(f"{doc.name}: {doc.page_count} pages | {diags} diagrams | {ocr_str}")


@app.command()
def compare(
    target: list[Path] = typer.Option(..., "--target", "-t", help="Target PDF file(s) or folder."),
    archive: list[Path] = typer.Option(
        ..., "--archive", "-a", help="Archive PDF file(s) or folder."
    ),
    threshold: float = typer.Option(
        0.62, "--threshold", min=0.1, max=0.99, help="Similarity cutoff for classifying a repeat."
    ),
    json_out: Path | None = typer.Option(None, "--json", help="Write full JSON report."),
    md_out: Path | None = typer.Option(None, "--md", help="Write Markdown report."),
    html_out: Path | None = typer.Option(None, "--html", help="Write standalone HTML diff report."),
) -> None:
    """Compare target PDFs against an archive corpus and classify repeats vs novel problems."""
    report = compare_corpora(target, archive, threshold=threshold)

    typer.echo(
        f"Compared {report.total_target_blocks} target blocks against "
        f"{report.total_archive_blocks} archive blocks "
        f"(pruned {report.boilerplate_lines_pruned} boilerplate lines, "
        f"{report.boilerplate_logos_pruned} logos)."
    )
    typer.echo(
        f"Exact={report.counts['EXACT_CLONE']} | Renamed={report.counts['RENAMED_CLONE']} | "
        f"Visual={report.counts['VISUAL_MATCH']} | Novel={report.counts['NOVEL']}"
    )

    if report.ocr_warnings:
        typer.echo(f"WARNING: Scanned NEEDS_OCR pages detected: {report.ocr_warnings}")

    if json_out is not None:
        write_json_report(report, json_out)
        typer.echo(f"JSON: {json_out}")
    if md_out is not None:
        md_out.parent.mkdir(parents=True, exist_ok=True)
        md_out.write_text(render_markdown_report(report), encoding="utf-8")
        typer.echo(f"Markdown: {md_out}")
    if html_out is not None:
        write_html_report(report, html_out)
        typer.echo(f"HTML: {html_out}")


@app.command()
def gaps(
    bank: list[Path] = typer.Option(
        ..., "--bank", "-b", help="Practice/question-bank PDF file(s) or folder."
    ),
    tested: list[Path] = typer.Option(
        ..., "--tested", "-x", help="Past exam PDF file(s) or folder."
    ),
    threshold: float = typer.Option(
        0.62, "--threshold", min=0.1, max=0.99, help="Similarity cutoff for marking tested."
    ),
    json_out: Path | None = typer.Option(None, "--json", help="Optional JSON output path."),
) -> None:
    """List practice/bank problems that have NOT appeared in the tested exam archive."""
    report = compare_corpora(bank, tested, threshold=threshold)
    novel = [c for c in report.comparisons if c.kind == "NOVEL"]

    typer.echo(f"Untested / Novel Problems: {len(novel)} of {report.total_target_blocks}")
    for item in novel:
        loc = f"[{item.target_doc} | {item.target_label} | p.{item.target_page}]"
        typer.echo(f"- {loc} {item.target_snippet}")

    if json_out is not None:
        write_json_report(report, json_out)
        typer.echo(f"JSON: {json_out}")


@app.command()
def bench(
    out: Path | None = typer.Option(
        None, "--out", "-o", help="Optional path to save JSON metrics."
    ),
) -> None:
    """Run the 100% synthetic STEM PDF benchmark comparing Naive, TF-IDF, and Sieve."""
    results = run_synthetic_benchmark()
    rendered = json.dumps(results, indent=2)
    typer.echo(rendered)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered + "\n", encoding="utf-8")


if __name__ == "__main__":
    app()
