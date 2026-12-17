from __future__ import annotations

import re

import numpy as np
import pandas as pd

from app.schemas.dataset import SemanticType
from app.schemas.profile import ColumnProfile, DatasetProfile, ProfileBundle, QualityIssue
from app.services.profile_quality import issue, percent, quality_assessment
from app.services.profile_statistics import (
    categorical_profile,
    datetime_profile,
    numerical_profile,
    text_profile,
)
from app.services.type_detector import infer_semantic_type

SUSPICIOUS_LABELS = {"unknown", "n/a", "na", "null", "none", "?", "not applicable", "missing", "undefined"}
_ID_NAME = re.compile(r"(?:^|[\W_])(id|uuid|identifier|key|code)(?:$|[\W_])", re.IGNORECASE)


def _native_numeric(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def _infer_type(
    valid: pd.Series, name: str,
) -> tuple[SemanticType, str]:
    kind, reason = infer_semantic_type(valid)
    if kind == "text" or kind == "categorical":
        # CSV mixed tokens often make pandas infer a string column. Treat an
        # overwhelmingly numeric pattern as a tentative semantic type.
        if len(valid) >= 3 and not _ID_NAME.search(name):
            parsed = pd.to_numeric(valid, errors="coerce")
            if parsed.notna().mean() >= 0.8:
                return "numerical", "At least 80% of non-missing observations parse as numbers"
        strings = valid.astype(str)
        if len(valid) >= 20 and strings.str.len().max() <= 40 and not strings.str.contains(r"\s").any():
            return "categorical", "Short single-token labels; inspect cardinality and identifiers"
    return kind, reason


def _string_masks(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    # Missing/empty/padded are distinct, disjoint masks. The raw frame is not changed.
    if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series) or isinstance(series.dtype, pd.CategoricalDtype)):
        false = pd.Series(False, index=series.index)
        return pd.Series(None, index=series.index, dtype=object), false, false, false
    strings = series.map(lambda v: v if isinstance(v, str) else None)
    empty = strings.map(lambda v: isinstance(v, str) and v == "")
    blank = strings.map(lambda v: isinstance(v, str) and bool(v) and not v.strip())
    padded = strings.map(
        lambda v: isinstance(v, str) and bool(v.strip()) and v != v.strip()
    )
    return strings, empty, blank, padded


def _format_variants(strings: pd.Series) -> int:
    distinct = strings.value_counts()
    normalised = pd.Series([s.strip().casefold() for s in distinct.index], index=distinct.index)
    duplicated = normalised.duplicated(keep=False)
    return int(distinct[duplicated].sum())


def _mixed_types(valid: pd.Series, kind: SemanticType) -> tuple[list[str], int]:
    if not len(valid):
        return [], 0
    if pd.api.types.is_object_dtype(valid) or pd.api.types.is_string_dtype(valid):
        runtime = valid.map(lambda v: type(v).__name__)
        counts = runtime.value_counts()
        if len(counts) > 1:
            return sorted(str(x) for x in counts.index), int(len(valid) - counts.iloc[0])
        if kind == "numerical" and not _native_numeric(valid):
            parsed = pd.to_numeric(valid, errors="coerce").notna()
            failures = int((~parsed).sum())
            if parsed.any() and failures:
                return ["numeric-like", "non-numeric"], failures
        # Report mixed lexical patterns in mostly text fields as review signals.
        if kind in ("text", "categorical") and len(valid) >= 4:
            numeric = pd.to_numeric(valid, errors="coerce").notna()
            n = int(numeric.sum())
            if 0 < n < len(valid):
                return ["numeric-like", "non-numeric"], min(n, len(valid) - n)
    return [], 0


def profile_bundle(
    df: pd.DataFrame, dataset_id: str, active_sheet: str | None = None
) -> ProfileBundle:
    """One full-data pass, with bounded detail summaries and no raw-data mutation."""
    rows, cols = df.shape
    profiles: list[ColumnProfile] = []
    issues: list[QualityIssue] = []
    types: dict[SemanticType, int] = dict.fromkeys(
        ("numerical", "categorical", "datetime", "text", "boolean"), 0
    )
    rows_missing = np.zeros(rows, dtype=bool)
    native_numeric_observations = native_infinities = 0
    string_observations = outlier_observations = outlier_cells = 0

    for position, column in enumerate(df.columns):
        name = str(column)
        series = df.iloc[:, position]
        null = series.isna()
        strings, empty, blank, padded = _string_masks(series)
        missing = null | empty | blank
        rows_missing |= missing.to_numpy(dtype=bool)
        valid = series[~missing]
        kind, reason = _infer_type(valid, name)
        types[kind] += 1
        frequencies = valid.value_counts()
        distinct = len(frequencies)
        dominant = percent(int(frequencies.iloc[0]), len(valid)) if distinct else 0
        constant = distinct == 1
        near_constant = distinct > 1 and len(valid) >= 20 and dominant >= 95
        identifier = len(valid) >= 3 and distinct / len(valid) >= 0.98 and bool(_ID_NAME.search(name))
        present_strings = strings[~missing].dropna()
        string_observations += len(present_strings)
        suspicious = int(present_strings.str.strip().str.casefold().isin(SUSPICIOUS_LABELS).sum()) if len(present_strings) else 0
        variants = _format_variants(present_strings) if len(present_strings) else 0
        mixed_types, mixed_count = _mixed_types(valid, kind)

        numeric = categorical = dates = text = None
        non_finite = invalid = 0
        if kind == "numerical":
            numeric, non_finite, invalid, finite_count = numerical_profile(valid)
            if _native_numeric(series):
                native_numeric_observations += len(valid)
                native_infinities += non_finite
            if numeric and not identifier and (numeric.iqr_assessed or numeric.zscore_assessed):
                outlier_observations += finite_count
                outlier_cells += numeric.either_outlier_count
        elif kind == "datetime":
            dates = datetime_profile(valid)
            invalid = dates.invalid_count
        elif kind in ("categorical", "boolean"):
            categorical = categorical_profile(valid)
        elif kind == "text":
            text = text_profile(valid, int(empty.sum()))

        profile = ColumnProfile(
            name=name, position=position, semantic_type=kind, raw_dtype=str(series.dtype),
            detection_reason=reason, missing_count=int(missing.sum()),
            missing_percent=percent(int(missing.sum()), rows),
            null_count=int(null.sum()), empty_count=int(empty.sum()),
            whitespace_only_count=int(blank.sum()), distinct_count=distinct,
            constant=constant, near_constant=near_constant, dominant_percent=dominant,
            whitespace_count=int(padded.sum()), non_finite_count=non_finite,
            invalid_count=invalid, mixed_type_count=mixed_count, mixed_types=mixed_types,
            format_variant_count=variants, identifier_candidate=identifier,
            suspicious_count=suspicious, numeric=numeric, categorical=categorical,
            datetime=dates, text=text,
        )
        profiles.append(profile)
        def add(title, category, count, explanation, action, rationale, severity=None, *, column_name=name):
            issues.append(issue(
                title, category, [column_name], count, rows, explanation, action, rationale,
                severity=severity,
            ))

        if profile.missing_count:
            add("Missing observations", "Completeness", profile.missing_count,
                f"{profile.null_count} null, {profile.empty_count} empty and "
                f"{profile.whitespace_only_count} whitespace-only observations.",
                "Review the source and decide whether to retain, impute or exclude missing values.",
                "Missingness can bias aggregates; treatment depends on the missingness mechanism.")
        if non_finite:
            add("Non-finite numeric values", "Validity", non_finite,
                "Positive or negative infinity was observed.",
                "Investigate calculations or source values before numerical analysis.",
                "Infinite observations cannot participate in finite statistical moments.")
        if invalid:
            add("Potential type mismatch", "Validity", invalid,
                f"Non-missing values could not be parsed as inferred {kind} values.",
                "Confirm the intended type and review unparseable values.",
                "The semantic type is inferred; the values might be legitimate labels.")
        if mixed_count:
            add("Mixed value types or patterns", "Consistency", mixed_count,
                "Smaller representation group: " + ", ".join(mixed_types),
                "Confirm the intended schema; review mixed representations.",
                "Mixed representations can complicate type conversion.", "Low")
        if profile.whitespace_count:
            add("Leading/trailing whitespace", "Consistency", profile.whitespace_count,
                "Non-blank strings contain padding.",
                "Review whether trimming is appropriate for these values.",
                "Padding can split equivalent categories, but may be intentional.", "Low")
        if variants:
            add("Case or whitespace variants", "Consistency", variants,
                "Distinct strings collapse to the same trimmed, case-folded form.",
                "Review whether these variants refer to the same category.",
                "They may represent equivalent labels; case can also carry meaning.", "Low")
        if suspicious:
            add("Placeholder-like labels", "Validity", suspicious,
                "Labels such as Unknown, N/A, null or ? are present as literal values.",
                "Confirm the source convention; retain legitimate categories.",
                "Placeholder-looking values are not automatically missing or erroneous.", "Low")
        if constant or near_constant:
            add("Constant column" if constant else "Near-constant column", "Variation",
                int(frequencies.iloc[0]),
                f"The most common value accounts for {dominant}% of non-missing values.",
                "Check whether the column adds information for the intended analysis.",
                "Low variation may matter for modelling, but can be valid.", "Low")
        if identifier:
            add("Potential identifier", "Schema", len(valid),
                "A key-like name and at least 98% distinct non-missing values suggest an identifier.",
                "Confirm its role and avoid treating it as a numeric feature unless justified.",
                "Identifiers often encode identity rather than a measurable quantity.", "Low")
        if categorical and categorical.high_cardinality:
            add("High-cardinality categories", "Schema", len(valid),
                f"{categorical.unique_categories} distinct categories.",
                "Review encoding choices and whether categories are identifiers.",
                "High cardinality can increase feature complexity, not necessarily reduce quality.", "Low")
        if numeric and numeric.either_outlier_count and not identifier:
            add("Statistical outlier candidates", "Anomaly", numeric.either_outlier_count,
                f"IQR flagged {numeric.outlier_count}; Z-score flagged {numeric.zscore_outlier_count}; "
                f"union contains {numeric.either_outlier_count} observations.",
                "Inspect the distribution and verify unusual observations with domain knowledge.",
                "Statistical extremes can be real and should not be removed automatically.", "Low")

    duplicate_rows = int(df.duplicated().sum()) if cols else 0
    duplicate_group_rows = int(df.duplicated(keep=False).sum()) if cols else 0
    if duplicate_rows:
        issues.append(issue(
            "Exact duplicate records", "Uniqueness", [], duplicate_rows, rows,
            f"{duplicate_group_rows} rows belong to repeated groups; {duplicate_rows} are excess copies.",
            "Confirm record identity and whether repeated events are expected.",
            "Identical rows are not proof of duplicate business events.", severity="Medium",
        ))
    issues.sort(key=lambda i: ({"High": 0, "Medium": 1, "Low": 2}[i.severity], -i.affected_percent, i.title))
    missing_cells = sum(p.missing_count for p in profiles)
    non_finite_cells = sum(p.non_finite_count for p in profiles)
    padded_cells = sum(p.whitespace_count for p in profiles)
    cells = rows * cols
    quality = quality_assessment(
        dataset_id, active_sheet, cells=cells, rows=rows, missing=missing_cells,
        duplicates=duplicate_rows, numeric_observations=native_numeric_observations,
        infinities=native_infinities, formatting_observations=string_observations,
        padded=padded_cells, outlier_observations=outlier_observations, outliers=outlier_cells,
    )
    profile = DatasetProfile(
        dataset_id=dataset_id, active_sheet=active_sheet, row_count=rows, column_count=cols,
        total_cells=cells, memory_bytes=int(df.memory_usage(index=True, deep=True).sum()),
        semantic_type_counts=types, missing_cells=missing_cells, rows_with_missing=int(rows_missing.sum()),
        duplicate_rows=duplicate_rows, rows_in_duplicate_groups=duplicate_group_rows,
        constant_columns=sum(p.constant for p in profiles), whitespace_cells=padded_cells,
        non_finite_cells=non_finite_cells, invalid_cells=sum(p.invalid_count for p in profiles),
        mixed_type_cells=sum(p.mixed_type_count for p in profiles), outlier_cells=outlier_cells,
        issue_count=len(issues), quality_score=quality.quality_score,
        completeness=quality.dimensions[0].score,
        uniqueness=quality.dimensions[1].score,
        finite_values=quality.dimensions[2].score,
        column_matches=cols, columns=profiles,
    )
    return ProfileBundle(profile=profile, quality=quality, issues=issues)


def profile_dataset(
    df: pd.DataFrame, dataset_id: str, active_sheet: str | None = None,
) -> DatasetProfile:
    return profile_bundle(df, dataset_id, active_sheet).profile
