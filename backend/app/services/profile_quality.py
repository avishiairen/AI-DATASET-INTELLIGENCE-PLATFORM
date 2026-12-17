from app.schemas.profile import QualityAssessment, QualityDimension, QualityIssue, Severity


def percent(count: int, total: int) -> float:
    return round(100 * count / total, 2) if total else 0.0


def rate_good(bad: int, total: int) -> float | None:
    return 100 * (1 - bad / total) if total else None


def issue(
    title: str, category: str, columns: list[str], count: int, rows: int,
    explanation: str, action: str, reason: str, *, severity: Severity | None = None,
) -> QualityIssue:
    pct = percent(count, rows)
    level: Severity = severity or ("High" if pct >= 25 else "Medium" if pct >= 5 else "Low")
    return QualityIssue(
        title=title, category=category, severity=level, affected_columns=columns,
        affected_records=count, affected_percent=pct, explanation=explanation,
        recommended_action=action, recommendation_reason=reason,
    )


def quality_assessment(
    dataset_id: str, sheet: str | None, *, cells: int, rows: int, missing: int,
    duplicates: int, numeric_observations: int, infinities: int,
    formatting_observations: int, padded: int, outlier_observations: int, outliers: int,
) -> QualityAssessment:
    """Only objective, observable checks contribute to the overall score.

    A record key, formatting contract and domain rules are not available.
    Report their proxy rates as indicative, without implying verified defects.
    """
    dimensions = [
        ("Completeness", "assessed", rate_good(missing, cells), 35,
         "Non-missing cells / all cells; null and blank strings are missing."),
        ("Uniqueness", "indicative", rate_good(duplicates, rows), 20,
         "Exact duplicate-row excess only. No verified record key; identical records may be valid."),
        ("Validity", "assessed", rate_good(infinities, numeric_observations), 25,
         ("Finite native numeric observations / non-missing native numeric observations. "
          "Business constraints, inferred types and sentinel labels are not validated.")),
        ("Consistency", "indicative", rate_good(padded, formatting_observations), 10,
         "Unpadded string values / non-missing string values. No canonical formatting contract."),
        ("Anomaly assessment", "indicative", rate_good(outliers, outlier_observations), 10,
         ("Non-flagged finite observations among columns with at least one applicable detector. "
          "IQR and Z-score flags are candidates, not errors.")),
    ]
    total_weight = sum(w for _, status, score, w, _ in dimensions if status == "assessed" and score is not None)
    weighted = sum(score * w for _, status, score, w, _ in dimensions if status == "assessed" and score is not None)
    results = [
        QualityDimension(
            name=name, status=status if score is not None else "not_assessed",
            score=round(score, 2) if score is not None else None,
            nominal_weight=w,
            effective_weight=round(100 * w / total_weight, 2)
            if status == "assessed" and score is not None and total_weight else 0,
            explanation=explanation,
        )
        for name, status, score, w, explanation in dimensions
    ]
    return QualityAssessment(
        dataset_id=dataset_id, active_sheet=sheet,
        quality_score=round(weighted / total_weight, 2) if total_weight else None,
        assessed_weight_percent=total_weight, dimensions=results,
        methodology="Weighted mean of assessed dimensions only; nominal weights "
        "35/20/25/10/10. Unassessed and indicative checks receive no effective weight. "
        "Coverage is the sum of assessed nominal weights. This is an observed "
        "structural quality indicator, not factual accuracy, fitness for use or a data contract.",
    )
