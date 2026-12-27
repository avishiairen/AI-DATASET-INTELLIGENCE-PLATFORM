from __future__ import annotations

import math

import numpy as np
import pandas as pd

from app.schemas.profile import (
    CategoryProfile,
    DatetimeProfile,
    Frequency,
    NumericProfile,
    TextProfile,
)
from app.services.type_detector import to_json_safe

TOP_CATEGORIES = 15
OUTLIER_SAMPLE = 20
MAX_LABEL_LENGTH = 200


def _display_value(value):
    safe = to_json_safe(value)
    if isinstance(safe, str) and len(safe) > MAX_LABEL_LENGTH:
        return safe[:MAX_LABEL_LENGTH] + "…"
    return safe


def finite_or_none(value: float) -> float | None:
    result = float(value)
    return result if math.isfinite(result) else None


def numerical_profile(values: pd.Series) -> tuple[NumericProfile | None, int, int, int]:
    """Return statistics and counts of non-finite, unparseable and finite observations."""
    parsed = pd.to_numeric(values, errors="coerce")
    arr = parsed.to_numpy(dtype=float, na_value=np.nan)
    invalid = int(np.isnan(arr).sum())
    non_finite = int(np.isinf(arr).sum())
    finite = arr[np.isfinite(arr)]
    n = len(finite)
    if n == 0:
        return None, non_finite, invalid, 0
    # Scale for stable moments and fences, including extremely large finite values.
    scale = float(np.max(np.abs(finite))) or 1.0
    scaled = finite / scale
    q1, median, q3 = np.quantile(scaled, [0.25, 0.5, 0.75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    iqr_assessed = n >= 4
    iqr_mask = (scaled < lower) | (scaled > upper) if iqr_assessed else np.zeros(n, dtype=bool)
    sample_std = float(scaled.std(ddof=1)) if n > 1 else None
    pop_std = float(scaled.std())
    zscore_assessed = n >= 3 and pop_std > 0
    z_mask = (
        np.abs((scaled - scaled.mean()) / pop_std) > 3
        if zscore_assessed else np.zeros(n, dtype=bool)
    )
    combined = iqr_mask | z_mask
    inside = finite[~iqr_mask]
    modes = pd.Series(finite).value_counts(sort=True)
    repeated = modes[modes == modes.iloc[0]] if modes.iloc[0] > 1 else modes.iloc[:0]
    with np.errstate(over="ignore", invalid="ignore"):
        variance = finite_or_none(np.square(sample_std * scale)) if sample_std is not None else None
        result = NumericProfile(
            finite_count=n,
            minimum=float(finite.min()),
            maximum=float(finite.max()),
            mean=finite_or_none(scaled.mean() * scale),
            median=float(median * scale),
            std=finite_or_none(sample_std * scale) if sample_std is not None else None,
            variance=variance,
            range=finite_or_none(float(finite.max()) - float(finite.min())),
            mode=sorted(float(x) for x in repeated.index[:5]),
            mode_tie_count=len(repeated),
            q1=float(q1 * scale),
            q3=float(q3 * scale),
            iqr=finite_or_none(iqr * scale),
            skewness=finite_or_none(pd.Series(scaled).skew()) if n >= 3 and pop_std > 0 else None,
            kurtosis=finite_or_none(pd.Series(scaled).kurt()) if n >= 4 and pop_std > 0 else None,
            iqr_lower_fence=finite_or_none(lower * scale) if iqr_assessed else None,
            iqr_upper_fence=finite_or_none(upper * scale) if iqr_assessed else None,
            lower_whisker=float(inside.min()) if len(inside) else float(finite.min()),
            upper_whisker=float(inside.max()) if len(inside) else float(finite.max()),
            outlier_count=int(iqr_mask.sum()),
            zscore_outlier_count=int(z_mask.sum()),
            either_outlier_count=int(combined.sum()),
            iqr_assessed=iqr_assessed,
            zscore_assessed=zscore_assessed,
            outlier_sample=finite[iqr_mask][:OUTLIER_SAMPLE].tolist(),
        )
    return result, non_finite, invalid, n


def categorical_profile(values: pd.Series) -> CategoryProfile:
    counts = values.value_counts(dropna=True)
    total = len(values)
    frequencies = [
        Frequency(value=_display_value(value), count=int(count), percent=round(100 * count / total, 2))
        for value, count in counts.head(TOP_CATEGORIES).items()
        if to_json_safe(value) is not None
    ]
    # High cardinality is a scale-dependent signal, not an error.
    high = len(counts) > 50 or (len(counts) >= 20 and len(counts) / max(total, 1) >= 0.5)
    return CategoryProfile(
        unique_categories=len(counts),
        frequencies=frequencies,
        most_frequent=frequencies[0] if frequencies else None,
        other_count=total - sum(f.count for f in frequencies),
        high_cardinality=high,
    )


def datetime_profile(values: pd.Series) -> DatetimeProfile:
    # UTC normalises offset-aware timestamps. Naive dates are treated as UTC;
    # ambiguous day/month strings use Pandas' month-first interpretation.
    parsed = pd.to_datetime(values, errors="coerce", format="mixed", utc=True)
    valid = parsed.dropna()
    first, last = (valid.min(), valid.max()) if len(valid) else (None, None)
    days = None
    if first is not None and last is not None:
        days = (last.to_pydatetime() - first.to_pydatetime()).total_seconds() / 86400
    return DatetimeProfile(
        valid_count=len(valid),
        invalid_count=len(values) - len(valid),
        earliest=first.isoformat() if first is not None else None,
        latest=last.isoformat() if last is not None else None,
        range_days=days,
        interpretation="UTC; naive dates treated as UTC; ambiguous dates interpreted month-first.",
    )


def text_profile(values: pd.Series, empty_count: int) -> TextProfile:
    lengths = values.astype(str).str.len()
    return TextProfile(
        average_length=float(lengths.mean()) if len(lengths) else None,
        minimum_length=int(lengths.min()) if len(lengths) else None,
        maximum_length=int(lengths.max()) if len(lengths) else None,
        empty_strings=empty_count,
    )
