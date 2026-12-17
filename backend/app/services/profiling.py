from __future__ import annotations

import math

import numpy as np
import pandas as pd

from app.schemas.profile import ColumnProfile, DatasetProfile, NumericProfile


def _finite(value: float) -> float | None:
    result = float(value)
    return result if math.isfinite(result) else None


def profile_dataset(
    df: pd.DataFrame, dataset_id: str, active_sheet: str | None = None
) -> DatasetProfile:
    """Profile the full active sheet without mutating it or the archived source."""
    rows, cols = df.shape
    profiles: list[ColumnProfile] = []
    for index, name in enumerate(df.columns):
        series = df.iloc[:, index]
        strings = series.map(lambda value: value if isinstance(value, str) else None)
        blank = strings.map(lambda value: isinstance(value, str) and not value.strip())
        whitespace = strings.map(
            lambda value: isinstance(value, str) and bool(value.strip()) and value != value.strip()
        )
        missing = series.isna() | blank
        valid = series[~missing]
        distinct = int(valid.nunique())
        numeric = None
        non_finite_count = 0
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            values = valid.to_numpy(dtype=float)
            finite = values[np.isfinite(values)]
            non_finite_count = int(len(values) - len(finite))
            if len(finite):
                with np.errstate(over="ignore", invalid="ignore"):
                    q1, median, q3 = np.quantile(finite, [0.25, 0.5, 0.75])
                    iqr = q3 - q1
                    outliers = int(
                        ((finite < q1 - 1.5 * iqr) | (finite > q3 + 1.5 * iqr)).sum()
                    ) if np.isfinite(iqr) and iqr > 0 and len(finite) >= 4 else 0
                    numeric = NumericProfile(
                        minimum=_finite(finite.min()),
                        maximum=_finite(finite.max()),
                        mean=_finite(finite.mean()),
                        median=_finite(median),
                        std=_finite(finite.std(ddof=1)) if len(finite) > 1 else None,
                        q1=_finite(q1),
                        q3=_finite(q3),
                        outlier_count=outliers,
                    )
        profiles.append(ColumnProfile(
            name=str(name),
            missing_count=int(missing.sum()),
            missing_percent=round(100 * int(missing.sum()) / rows, 2) if rows else 0,
            distinct_count=distinct,
            constant=distinct == 1,
            whitespace_count=int(whitespace.sum()),
            non_finite_count=non_finite_count,
            numeric=numeric,
        ))

    missing_cells = sum(p.missing_count for p in profiles)
    non_finite_cells = sum(p.non_finite_count for p in profiles)
    duplicate_rows = int(df.duplicated().sum()) if cols else 0
    cells = rows * cols
    completeness = 100 * (1 - missing_cells / cells) if cells else 0
    uniqueness = 100 * (1 - duplicate_rows / rows) if rows else 0
    finite_values = 100 * (1 - non_finite_cells / cells) if cells else 0
    return DatasetProfile(
        dataset_id=dataset_id,
        active_sheet=active_sheet,
        row_count=rows,
        column_count=cols,
        missing_cells=missing_cells,
        duplicate_rows=duplicate_rows,
        constant_columns=sum(p.constant for p in profiles),
        whitespace_cells=sum(p.whitespace_count for p in profiles),
        non_finite_cells=non_finite_cells,
        quality_score=round(0.6 * completeness + 0.25 * uniqueness + 0.15 * finite_values, 2),
        completeness=round(completeness, 2),
        uniqueness=round(uniqueness, 2),
        finite_values=round(finite_values, 2),
        columns=profiles,
    )
