"""Portable, self-contained reports from the same source snapshot as EDA."""
from __future__ import annotations

import io
import json
from html import escape
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from app.schemas.cleaning import Recipe
from app.schemas.insights import InsightReport
from app.schemas.profile import ProfileBundle


def display(value: object) -> str:
    return "Not assessed" if value is None else str(value)


def safe(value: object) -> str:
    return escape(display(value), quote=True)


def table(headers, rows) -> str:
    head = "".join(f"<th scope='col'>{safe(name)}</th>" for name in headers)
    body = "".join("<tr>" + "".join(f"<td>{safe(v)}</td>" for v in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html(filename: str, bundle: ProfileBundle, insights: InsightReport, recipe: Recipe) -> str:
    p, q = bundle.profile, bundle.quality
    scope = "Training partition only" if insights.training_only else "All rows"
    overview = table(
        ["Metric", "Value"],
        [
            ("Rows", f"{p.row_count:,}"), ("Columns", f"{p.column_count:,}"),
            ("Missing cells", f"{p.missing_cells:,}"), ("Excess duplicate rows", f"{p.duplicate_rows:,}"),
            ("Quality score / 100", p.quality_score), ("Assessed weight", f"{q.assessed_weight_percent:g}%"),
            ("Anomaly candidates", p.outlier_cells), ("Issues detected", p.issue_count),
        ],
    )
    dimensions = table(
        ["Dimension", "Status", "Score / 100", "Explanation"],
        [(d.name, d.status, d.score, d.explanation) for d in q.dimensions],
    )
    columns = table(
        ["Column", "Inferred type", "Missing", "Distinct", "Mean", "Median", "Minimum", "Maximum"],
        [
            (c.name, c.semantic_type, c.missing_count, c.distinct_count,
             c.numeric.mean if c.numeric else None, c.numeric.median if c.numeric else None,
             c.numeric.minimum if c.numeric else None, c.numeric.maximum if c.numeric else None)
            for c in p.columns[:100]
        ],
    )
    findings = "".join(
        f"<article><h3>{safe(f.evidence_id)} · {safe(f.title)}</h3>"
        f"<p>{safe(', '.join(f.columns) or 'Dataset-wide')} · {safe(f.severity)}</p>"
        f"<p><strong>Evidence:</strong> {safe(f.evidence)}</p>"
        f"<p>{safe(f.explanation)}</p><p><strong>Next step:</strong> {safe(f.recommendation)}</p></article>"
        for f in insights.findings
    ) or "<p>No findings met the configured detection and exploratory association criteria.</p>"
    issues = table(
        ["Severity", "Issue", "Columns", "Affected records", "Recommendation"],
        [(i.severity, i.title, ", ".join(i.affected_columns) or "Dataset-wide",
          i.affected_records, i.recommended_action) for i in bundle.issues[:50]],
    )
    history = table(
        ["Step", "Operation", "Column", "Affected rows", "Details"],
        [(i + 1, h.operation.method, h.operation.column or "Dataset-wide", h.affected_rows, h.details)
         for i, h in enumerate(recipe.history)],
    ) if recipe.history else "<p>No approved transformations.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Dataset intelligence report</title>
<style>
body{{font:15px/1.55 system-ui,sans-serif;color:#162338;background:#f5f7fa;margin:0}}
main{{max-width:1120px;margin:0 auto;padding:36px 24px}} h1{{font-size:30px;margin:0}}
h2{{font-size:21px;margin-top:32px}} h3{{margin:0;font-size:16px}}
p{{overflow-wrap:anywhere}} .meta{{color:#526278}} .scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:13px}}
th,td{{border:1px solid #d7dfeb;padding:9px;text-align:left;vertical-align:top;overflow-wrap:anywhere}}
th{{background:#e9eff7}} article{{background:#fff;border-left:3px solid #17759a;padding:14px;margin:12px 0}}
article p{{margin:5px 0}} @media print{{body{{background:#fff}}main{{padding:0}}article{{break-inside:avoid}}}}
</style></head><body><main>
<h1>Dataset intelligence report</h1><p class="meta">{safe(filename)} · {safe(p.active_sheet or 'CSV / default sheet')}<br>
Source: {safe(insights.source)} · Scope: {safe(scope)} · Recipe revision: {safe(insights.revision)}</p>
<h2>Dataset overview</h2><div class="scroll">{overview}</div>
<h2>Quality assessment</h2><p>{safe(q.methodology)}</p><div class="scroll">{dimensions}</div>
<h2>Evidence-backed findings</h2><p>{safe(insights.methodology)}</p>
<p>{safe(insights.correlation_columns_analyzed)} of {safe(insights.correlation_columns_eligible)} eligible numerical columns assessed for associations. Local verified findings; no external model request was made.</p>{findings}
<h2>Column statistics</h2><p>Showing {min(100, len(p.columns))} of {len(p.columns)} columns. Full structured profile is in the export bundle.</p><div class="scroll">{columns}</div>
<h2>Quality issues</h2><p>Showing {min(50, len(bundle.issues))} of {len(bundle.issues)} issues.</p><div class="scroll">{issues}</div>
<h2>Approved transformation history</h2><p>{'Not applied to the original source.' if insights.source == 'original' else 'Applied to the selected source.'}</p><div class="scroll">{history}</div>
<p class="meta">Structural assessment is not a guarantee of factual accuracy. Associations do not establish causation. Review findings before changing data. Raw files are unchanged.</p>
</main></body></html>"""


def export_archive(
    frame: pd.DataFrame, filename: str, bundle: ProfileBundle, insights: InsightReport, recipe: Recipe,
) -> bytes:
    output = io.BytesIO()
    manifest = {
        "format_version": 1, "dataset_id": insights.dataset_id, "sheet": insights.active_sheet,
        "source": insights.source, "revision": insights.revision, "training_only": insights.training_only,
        "rows": insights.row_count, "columns": insights.column_count,
        "files": ["report.html", "data.csv", "profile.json", "insights.json", "recipe.json"],
        "note": (
            "CSV preserves dataset values, including formula-like text; import as data, not executable "
            "spreadsheet formulas. CSV does not preserve pandas dtypes. No holdout rows in ML mode."
        ),
    }
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        archive.writestr("report.html", render_html(filename, bundle, insights, recipe))
        # Write CSV incrementally to the compressed entry; no second uncompressed CSV in memory.
        with archive.open("data.csv", "w") as raw, io.TextIOWrapper(raw, encoding="utf-8", newline="") as csv:
            frame.to_csv(csv, index=False)
        archive.writestr("profile.json", bundle.model_dump_json(indent=2))
        archive.writestr("insights.json", insights.model_dump_json(indent=2))
        archive.writestr("recipe.json", recipe.model_dump_json(indent=2))
    return output.getvalue()
