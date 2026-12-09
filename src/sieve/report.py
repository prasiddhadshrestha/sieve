"""JSON, Markdown, and standalone HTML diff report emitters."""

from __future__ import annotations

import html
from pathlib import Path

from sieve.models import CompareReport


def write_json_report(report: CompareReport, out_path: str | Path) -> Path:
    """Serialize a CompareReport cleanly to indented JSON."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return path


def render_markdown_report(report: CompareReport) -> str:
    """Render a scannable Markdown diff report with verbatim snippets and page numbers."""
    lines: list[str] = [
        "# Sieve PDF Comparison Report",
        "",
        f"* **Target PDFs:** {report.target_docs} ({report.total_target_blocks} problem blocks)",
        f"* **Archive PDFs:** {report.archive_docs} ({report.total_archive_blocks} problem blocks)",
        (
            f"* **Boilerplate Pruned:** {report.boilerplate_lines_pruned} lines, "
            f"{report.boilerplate_logos_pruned} repeated logos"
        ),
        (
            f"* **Summary:** Exact={report.counts.get('EXACT_CLONE', 0)} | "
            f"Renamed={report.counts.get('RENAMED_CLONE', 0)} | "
            f"Visual={report.counts.get('VISUAL_MATCH', 0)} | "
            f"Novel={report.counts.get('NOVEL', 0)}"
        ),
        "",
    ]

    if report.ocr_warnings:
        lines.append("## OCR Warnings (Scanned / Low-Text Pages)")
        for fname, pgs in sorted(report.ocr_warnings.items()):
            pg_str = ", ".join(str(p) for p in pgs)
            lines.append(f"* `{fname}`: page(s) {pg_str} flagged `NEEDS_OCR` (skipped text match)")
        lines.append("")

    lines.append("## Block-by-Block Results")
    lines.append("")
    lines.append("| Target | Kind | Score | Matched Archive | Proof |")
    lines.append("| :--- | :--- | :---: | :--- | :--- |")

    for item in report.comparisons:
        target_col = f"`{item.target_doc}` {item.target_label} (p.{item.target_page})"
        if item.best_match is None:
            lines.append(f"| {target_col} | **{item.kind}** | - | None | {item.target_snippet} |")
        else:
            m = item.best_match
            arch_col = f"`{m.archive_doc}` {m.archive_label} (p.{m.archive_page})"
            note = " [DIAGRAM CONFLICT]" if m.diagram_conflict else ""
            score_col = f"{m.combined_score:.2f}"
            proof = f"{m.archive_snippet}{note}"
            lines.append(f"| {target_col} | **{item.kind}** | {score_col} | {arch_col} | {proof} |")

    return "\n".join(lines) + "\n"


def write_html_report(report: CompareReport, out_path: str | Path) -> Path:
    """Write a zero-CDN standalone HTML side-by-side comparison report."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    ocr_html = ""
    if report.ocr_warnings:
        items = "".join(
            f"<li><code>{html.escape(name)}</code>: page(s) "
            f"{', '.join(str(p) for p in pgs)} flagged <strong>NEEDS_OCR</strong></li>"
            for name, pgs in sorted(report.ocr_warnings.items())
        )
        ocr_html = f"""
        <div class="ocr-box">
          <strong>Scanned Page Warnings (Not Matched by Text):</strong>
          <ul>{items}</ul>
        </div>"""

    rows: list[str] = []
    for c in report.comparisons:
        badge_cls = c.kind.lower()
        t_head = f"{html.escape(c.target_doc)} · {html.escape(c.target_label)} (p.{c.target_page})"
        t_snip = html.escape(c.target_snippet)
        if c.best_match is not None:
            m = c.best_match
            a_head = (
                f"{html.escape(m.archive_doc)} · {html.escape(m.archive_label)} "
                f"(p.{m.archive_page})"
            )
            a_snip = html.escape(m.archive_snippet)
            meta = (
                f"combined={m.combined_score:.2f} | text={m.text_score:.2f} | "
                f"math={m.math_score:.2f}"
            )
            if m.diagram_hamming is not None:
                meta += f" | dhash_dist={m.diagram_hamming}"
            if m.diagram_conflict:
                meta += " | DIAGRAM_CONFLICT"
            match_cell = (
                f"<div class='doc-ref'>{a_head}</div>"
                f"<div class='snippet'>{a_snip}</div>"
                f"<div class='meta'>{meta}</div>"
            )
        else:
            match_cell = "<div class='meta'>No archive match above threshold.</div>"

        rows.append(
            f"""
            <tr>
              <td><span class="badge {badge_cls}">{c.kind}</span></td>
              <td><div class="doc-ref">{t_head}</div><div class="snippet">{t_snip}</div></td>
              <td>{match_cell}</td>
            </tr>"""
        )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Sieve PDF Comparison Report</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: #0a0a0a;
      color: #f8fafc;
      font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      padding: 28px;
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1120px; margin: 0 auto; }}
    h1 {{ font-size: 22px; margin-bottom: 8px; }}
    .stats {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin: 14px 0 18px;
      font-size: 13px;
      color: #cbd5e1;
    }}
    .stat-pill {{
      background: #141821;
      border: 1px solid #262e3d;
      padding: 6px 12px;
      border-radius: 6px;
      font-family: ui-monospace, monospace;
    }}
    .ocr-box {{
      background: rgba(245, 158, 11, 0.12);
      border: 1px solid #f59e0b;
      color: #fde68a;
      padding: 12px 16px;
      border-radius: 8px;
      margin-bottom: 18px;
      font-size: 13px;
    }}
    .ocr-box ul {{ margin-left: 18px; margin-top: 6px; }}
    table {{ width: 100%; border-collapse: collapse; background: #11151d; border-radius: 8px; }}
    th, td {{
      text-align: left;
      vertical-align: top;
      padding: 12px;
      border-bottom: 1px solid #232b3a;
      font-size: 13px;
    }}
    th {{ background: #161b26; color: #94a3b8; font-size: 11.5px; text-transform: uppercase; }}
    .doc-ref {{ font-family: ui-monospace, monospace; color: #38bdf8; font-size: 12px; }}
    .snippet {{ margin-top: 4px; color: #e2e8f0; }}
    .meta {{
      margin-top: 6px;
      font-family: ui-monospace, monospace;
      font-size: 11.5px;
      color: #94a3b8;
    }}
    .badge {{
      display: inline-block;
      padding: 3px 8px;
      border-radius: 4px;
      font-family: ui-monospace, monospace;
      font-size: 11px;
      font-weight: 700;
    }}
    .exact_clone {{ background: #991b1b; color: #fee2e2; }}
    .renamed_clone {{ background: #9a3412; color: #ffedd5; }}
    .visual_match {{ background: #1d4ed8; color: #dbeafe; }}
    .novel {{ background: #166534; color: #dcfce7; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Sieve PDF Comparison Report</h1>
    <div class="stats">
      <div class="stat-pill">
        Targets: {report.target_docs} ({report.total_target_blocks} blocks)
      </div>
      <div class="stat-pill">
        Archive: {report.archive_docs} ({report.total_archive_blocks} blocks)
      </div>
      <div class="stat-pill">
        Pruned: {report.boilerplate_lines_pruned} lines / {report.boilerplate_logos_pruned} logos
      </div>
      <div class="stat-pill">Exact: {report.counts.get("EXACT_CLONE", 0)}</div>
      <div class="stat-pill">Renamed: {report.counts.get("RENAMED_CLONE", 0)}</div>
      <div class="stat-pill">Visual: {report.counts.get("VISUAL_MATCH", 0)}</div>
      <div class="stat-pill">Novel: {report.counts.get("NOVEL", 0)}</div>
    </div>
    {ocr_html}
    <table>
      <thead>
        <tr>
          <th style="width: 140px;">Status</th>
          <th style="width: 43%;">Target Block</th>
          <th>Archive Match &amp; Evidence</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows)}
      </tbody>
    </table>
  </div>
</body>
</html>"""

    path.write_text(doc, encoding="utf-8")
    return path
