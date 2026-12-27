"""Verified findings first; optional LLM may only reorder their evidence IDs."""
from __future__ import annotations

import http.client
import json
import re

import pandas as pd

from app.core.config import settings
from app.schemas.eda import Source
from app.schemas.insights import Finding, InsightReport
from app.schemas.profile import ProfileBundle
from app.services.eda import correlations

MAX_QUALITY_FINDINGS = 10
MAX_CORRELATION_COLUMNS = 12
MAX_CORRELATION_FINDINGS = 5


def ai_available() -> bool:
    return bool(
        settings.llm_provider == "gemini" and settings.llm_api_key
        and settings.llm_api_key.get_secret_value()
    )


def build_insights(
    frame: pd.DataFrame, bundle: ProfileBundle, source: Source,
    revision: str, training_only: bool,
) -> InsightReport:
    profile, quality = bundle.profile, bundle.quality
    findings = []
    for issue in bundle.issues[:MAX_QUALITY_FINDINGS]:
        findings.append(Finding(
            evidence_id=f"Q{len(findings) + 1}", category=issue.category, severity=issue.severity,
            title=issue.title, columns=issue.affected_columns,
            evidence=f"{issue.affected_records:,} affected records ({issue.affected_percent:g}%).",
            explanation=f"{issue.explanation} {issue.recommendation_reason}",
            recommendation=issue.recommended_action,
            affected_records=issue.affected_records, affected_percent=issue.affected_percent,
        ))

    eligible = [
        col.name for col in profile.columns
        if not col.identifier_candidate and col.numeric is not None
        and col.numeric.finite_count >= 10
        and pd.api.types.is_numeric_dtype(frame[col.name])
        and not pd.api.types.is_bool_dtype(frame[col.name])
        and col.numeric.minimum != col.numeric.maximum
    ]
    names = eligible[:MAX_CORRELATION_COLUMNS]
    if len(names) >= 2:
        matrix = correlations(frame, names, "pearson")
        pairs = [
            (value, matrix.counts[i][j], names[i], names[j])
            for i in range(len(names)) for j in range(i + 1, len(names))
            if (value := matrix.values[i][j]) is not None
            and abs(value) >= 0.7 and matrix.counts[i][j] >= 10
        ]
        pairs.sort(key=lambda item: (-abs(item[0]), -item[1], item[2], item[3]))
        for index, (value, count, x, y) in enumerate(pairs[:MAX_CORRELATION_FINDINGS], start=1):
            findings.append(Finding(
                evidence_id=f"R{index}", category="Association", severity="Low",
                title="Strong positive linear association" if value > 0
                else "Strong negative linear association",
                columns=[x, y], evidence=f"Pearson r = {value:.3f}; {count:,} complete pairs.",
                explanation=(
                    "The observed linear association meets the descriptive absolute r threshold "
                    "of 0.7. This is not a statistical significance or causation claim."
                ),
                recommendation="Inspect the scatter plot, possible confounders and feature redundancy.",
                coefficient=value, complete_pairs=count,
            ))
    return InsightReport(
        dataset_id=profile.dataset_id, active_sheet=profile.active_sheet, source=source,
        revision=revision, training_only=training_only, row_count=profile.row_count,
        column_count=profile.column_count, missing_cells=profile.missing_cells,
        duplicate_rows=profile.duplicate_rows, quality_score=quality.quality_score,
        assessed_weight_percent=quality.assessed_weight_percent, total_quality_issues=len(bundle.issues),
        correlation_columns_analyzed=len(names), correlation_columns_eligible=len(eligible),
        findings=findings, ai_available=ai_available(),
        methodology=(
            "Up to 10 highest-priority Phase 2 quality issues and five strong Pearson associations "
            "among the first 12 eligible non-identifier numeric columns. Correlations use at least "
            "10 finite complete pairs and |r| >= 0.7; this is exploratory, not causal or inferential. "
            "Scores cover assessed structural dimensions only."
        ),
    )


def provider_candidates(report: InsightReport) -> list[dict]:
    # No dataset names, column names, raw values, free text, or user-controlled strings.
    # Titles and categories are internal fixed detector labels; evidence IDs are server generated.
    return [
        {
            "id": finding.evidence_id, "category": finding.category, "severity": finding.severity,
            "title": finding.title,
            "affected_records": finding.affected_records, "affected_percent": finding.affected_percent,
            "correlation": finding.coefficient, "complete_pairs": finding.complete_pairs,
        }
        for finding in report.findings
    ]


def gemini_rank(candidates: list[dict]) -> list[str]:
    """Call the configured provider with aggregates; return only evidence IDs."""
    model = settings.llm_model
    if not ai_available() or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", model):
        raise ValueError("AI provider is not configured.")
    key = settings.llm_api_key
    assert key is not None
    prompt = (
        "Prioritize these verified dataset findings for a data analyst. "
        "Return JSON only, an object with a single key ordered_ids containing every supplied ID "
        "exactly once, most important first. Never invent an ID or emit explanations.\n"
        + json.dumps(candidates, allow_nan=False)
    )
    request = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                             "maxOutputTokens": 1024},
    }
    connection = http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=20)
    try:
        connection.request(
            "POST", f"/v1beta/models/{model}:generateContent",
            body=json.dumps(request).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key.get_secret_value()},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Provider request failed.")
        body = response.read(65_537)
        if len(body) > 65_536:
            raise ValueError("Provider response too large.")
        envelope = json.loads(body)
        text = "".join(
            part.get("text", "") for part in envelope["candidates"][0]["content"]["parts"]
            if not part.get("thought")
        )
        payload = json.loads(text)
        ids = payload["ordered_ids"]
        if not isinstance(payload, dict) or set(payload) != {"ordered_ids"}:
            raise ValueError("Invalid provider response.")
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError("Invalid evidence IDs.")
        return ids
    finally:
        connection.close()


def prioritize(report: InsightReport) -> InsightReport:
    if not report.findings or not report.ai_available:
        return report.model_copy(update={"warning": "AI is unavailable or there are no findings to rank."})
    try:
        ids = gemini_rank(provider_candidates(report))
        by_id = {item.evidence_id: item for item in report.findings}
        if len(ids) != len(by_id) or set(ids) != set(by_id):
            raise ValueError("The model returned unknown, duplicate or missing evidence IDs.")
        return report.model_copy(update={
            "findings": [by_id[ref] for ref in ids], "ranking": "gemini", "model": settings.llm_model,
        })
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError):
        # Never expose API keys, provider response bodies or request details to the client.
        return report.model_copy(update={
            "warning": "AI prioritization failed; verified local findings are still available."
        })
