from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from app.schemas.dataset import ColumnSummary, SemanticType

_PURE_NUMERIC_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_DATE_HINT_RE = re.compile(r"[-/:T]|[A-Za-z]{3,}")
_BOOLEAN_PAIRS: list[set[str]] = [
    {"true", "false"},
    {"yes", "no"},
    {"y", "n"},
    {"t", "f"},
]


def to_json_safe(value: Any) -> Any:
    """Convert numpy/pandas scalars and non-finite floats into JSON-safe Python primitives."""
    if value is None:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        fval = float(value)
        if np.isnan(fval) or np.isinf(fval):
            return None
        return fval
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "isoformat") and callable(value.isoformat):
        return value.isoformat()
    if isinstance(value, str):
        return value
    return str(value)


def _looks_like_boolean_strings(non_null_strings: pd.Series) -> bool:
    if non_null_strings.empty:
        return False
    normalized = {s.strip().lower() for s in non_null_strings.head(500)}
    if not normalized or len(normalized) > 2:
        return False
    return any(normalized.issubset(pair) for pair in _BOOLEAN_PAIRS)


def _looks_like_datetime_strings(non_null_strings: pd.Series) -> bool:
    if non_null_strings.empty:
        return False
    sample = non_null_strings.head(200).astype(str).str.strip()
    sample = sample[sample != ""]
    if sample.empty:
        return False

    # Avoid misclassifying pure numbers like years ("2023") or numeric IDs as dates.
    if sample.str.match(_PURE_NUMERIC_RE).all():
        return False
    if not sample.str.contains(_DATE_HINT_RE, regex=True).any():
        return False

    try:
        parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    except (ValueError, TypeError, OverflowError):
        return False

    valid_ratio = float(parsed.notna().mean())
    return valid_ratio >= 0.85


def infer_semantic_type(series: pd.Series) -> tuple[SemanticType, str]:
    """Infer a column's semantic type and a transparent explanation."""
    if pd.api.types.is_bool_dtype(series):
        return "boolean", "Boolean column dtype"

    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime", f"Datetime column dtype ({series.dtype})"

    if pd.api.types.is_numeric_dtype(series):
        return "numerical", f"Numeric column dtype ({series.dtype})"

    if isinstance(series.dtype, pd.CategoricalDtype):
        return "categorical", "Explicit categorical dtype"

    non_null = series.dropna()
    non_null_count = len(non_null)
    if non_null_count == 0:
        return "text", "All values are null; defaulting to text"

    str_values = non_null.astype(str)

    if _looks_like_boolean_strings(str_values):
        return "boolean", "Discrete boolean-like string tokens"

    if _looks_like_datetime_strings(str_values):
        return "datetime", "String values parse consistently as dates/timestamps"

    unique_count = int(non_null.nunique(dropna=True))
    unique_ratio = unique_count / non_null_count
    avg_len = float(str_values.str.len().mean())

    if unique_count <= 20 and (unique_ratio <= 0.5 or (non_null_count >= 10 and unique_count < non_null_count)):
        return (
            "categorical",
            f"Low cardinality ({unique_count} unique values across {non_null_count} non-null rows)",
        )

    if unique_count <= 50 and unique_ratio <= 0.3 and avg_len <= 40:
        return (
            "categorical",
            f"Repeated discrete values ({unique_count} unique, {unique_ratio:.0%} unique ratio)",
        )

    return (
        "text",
        f"High cardinality or free-form strings ({unique_count} unique, avg {avg_len:.1f} chars)",
    )


def summarize_columns(df: pd.DataFrame) -> tuple[list[ColumnSummary], dict[SemanticType, int]]:
    """Build column-level metadata and semantic type counts for a DataFrame."""
    summaries: list[ColumnSummary] = []
    counts: dict[SemanticType, int] = {
        "numerical": 0,
        "categorical": 0,
        "datetime": 0,
        "text": 0,
        "boolean": 0,
    }

    total_rows = len(df)
    for position, col_name in enumerate(df.columns):
        series = df.iloc[:, position]
        semantic_type, reason = infer_semantic_type(series)
        counts[semantic_type] += 1

        non_null = series.dropna()
        non_null_count = len(non_null)
        null_count = total_rows - non_null_count
        unique_count = int(non_null.nunique(dropna=True))

        # Preserve order of first appearance for readable sample values
        seen: list[Any] = []
        for raw_val in non_null.head(25).tolist():
            safe_val = to_json_safe(raw_val)
            if safe_val is not None and safe_val not in seen:
                seen.append(safe_val)
            if len(seen) >= 3:
                break

        summaries.append(
            ColumnSummary(
                name=str(col_name),
                position=position,
                raw_dtype=str(series.dtype),
                semantic_type=semantic_type,
                detection_reason=reason,
                non_null_count=non_null_count,
                null_count=null_count,
                unique_count=unique_count,
                sample_values=seen,
            )
        )

    return summaries, counts
