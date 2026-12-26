"""Explicit, deterministic transformations. Fit only on the supplied training rows."""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.exceptions import DatasetPlatformError
from app.schemas.cleaning import FitConfig, HistoryEntry, Operation


def invalid(message: str) -> DatasetPlatformError:
    return DatasetPlatformError(message, code="invalid_transformation")


def missing(series: pd.Series) -> pd.Series:
    return series.isna() | series.map(lambda v: isinstance(v, str) and not v.strip())


def split_training(frame: pd.DataFrame, config: FitConfig) -> pd.Index:
    """Stable feature-group split: exact feature duplicates stay in one partition."""
    if config.mode == "analysis":
        if config.target is not None:
            raise invalid("Select ML mode to specify a target.")
        return frame.index
    if config.target not in frame.columns or len(frame.columns) < 2:
        raise invalid("Select an existing target column and at least one feature.")
    hashes = pd.util.hash_pandas_object(frame.drop(columns=[config.target]), index=False)
    groups = np.sort(hashes.unique())
    if len(groups) < 2:
        raise invalid("ML mode needs at least two distinct feature groups.")
    count = max(1, min(len(groups) - 1, round(len(groups) * config.train_percent / 100)))
    return frame.index[hashes.isin(groups[:count])]


def numeric(series: pd.Series) -> pd.Series:
    if not pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        raise invalid("Convert this column to numbers before using this operation.")
    values = series.astype(float)
    if np.isinf(values).any():
        raise invalid("Convert non-finite values to missing with Convert to number first.")
    return values


def transform(
    frame: pd.DataFrame, op: Operation, config: FitConfig, train: pd.Index,
) -> tuple[pd.DataFrame, HistoryEntry]:
    method, column = op.method, op.column
    if config.mode == "ml" and method in {"drop_missing", "drop_duplicates", "remove_outliers"}:
        raise invalid("Row removal is disabled in ML mode to preserve the holdout partition.")
    if method == "drop_duplicates":
        if column is not None:
            raise invalid("Duplicate removal acts on entire rows.")
        result = frame.drop_duplicates(keep="first")
        removed = len(frame) - len(result)
        return result, HistoryEntry(
            operation=op, affected_rows=removed, rows_removed=removed,
            details="Keep the first exact occurrence of each complete row.",
        )
    if column not in frame.columns:
        raise invalid("Select an existing column.")
    if config.mode == "ml" and column == config.target:
        raise invalid("The ML target column is protected from transformation.")
    series = frame[column]
    absent = missing(series)
    fit = series.loc[train.intersection(frame.index)]
    fit = fit[~missing(fit)]
    details = ""
    result = frame.copy()
    if method == "drop_missing":
        result = frame.loc[~absent].copy()
        affected = int(absent.sum())
        details = "Remove rows missing this column (null, empty or whitespace-only)."
    elif method.startswith("fill_"):
        if method in {"fill_mean", "fill_median"}:
            values = numeric(series)
            fitted = values.loc[fit.index].dropna()
            if fitted.empty:
                raise invalid("No finite fitting values are available.")
            value = float(fitted.mean() if method == "fill_mean" else fitted.median())
            if not np.isfinite(value):
                raise invalid("Fitted statistic is not finite.")
            result[column] = values.mask(absent, value)
        else:
            if method == "fill_mode":
                if fit.empty:
                    raise invalid("No non-missing fitting values are available.")
                # Stable tie-breaking: first occurrence among most frequent values.
                counts = fit.value_counts(sort=False)
                value = counts[counts == counts.max()].index[0]
            else:
                if op.value is None or not op.value.strip():
                    raise invalid("Provide a non-blank constant.")
                value = op.value
                if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
                    try:
                        value = float(value)
                    except ValueError as exc:
                        raise invalid("Provide a numeric constant for this column.") from exc
                    if not np.isfinite(value):
                        raise invalid("Provide a finite numeric constant.")
                    series = series.astype(float)
                elif pd.api.types.is_datetime64_any_dtype(series):
                    raise invalid("Use mode or convert dates to text before constant filling.")
            result[column] = series.astype(object).mask(absent, value).infer_objects()
        affected = int(absent.sum())
        details = f"Fill missing values with {value!s}."
    elif method in {"trim", "lowercase", "uppercase", "to_text"}:
        def convert(value):
            if pd.isna(value):
                return value
            if method == "to_text":
                return str(value)
            if not isinstance(value, str):
                return value
            return {"trim": str.strip, "lowercase": str.lower, "uppercase": str.upper}[method](value)

        result[column] = series.map(convert)
        affected = int(sum(
            type(a) is not type(b) or a != b
            for a, b in zip(series[~series.isna()], result[column][~series.isna()], strict=True)
        ))
        details = "Preserve nulls; apply the selected text conversion."
    elif method in {"to_number", "to_datetime"}:
        if method == "to_number":
            converted = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)
        else:
            if not op.value:
                raise invalid("Provide an explicit date format, e.g. %Y-%m-%d.")
            if pd.api.types.is_numeric_dtype(series):
                raise invalid("Convert numeric date codes to text first.")
            converted = pd.to_datetime(series.astype("string"), format=op.value, errors="coerce", utc=True)
        result[column] = converted
        invalid_count = int((~absent & converted.isna()).sum())
        affected = int((~series.isna()).sum())
        details = f"Convert column type; {invalid_count} non-missing values become null."
    elif method == "one_hot":
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            raise invalid("Convert numeric category codes to text before encoding.")
        if fit.map(type).nunique() > 1 or not all(isinstance(v, (str, bool, np.bool_)) for v in fit):
            raise invalid("Convert categories to text before encoding mixed or non-text values.")
        categories = sorted(fit.unique())
        if not categories or len(categories) > 50:
            raise invalid("One-hot encoding needs between 1 and 50 fitting categories.")
        if (len(frame.columns) + len(categories)) * len(frame) > 10_000_000:
            raise invalid("Encoding would exceed the 10 million cell safety limit.")
        names = [f"{column}__{value}" for value in categories]
        if len(set(names)) != len(names) or set(names) & set(frame.columns):
            raise invalid("Generated column names collide with existing columns.")
        encoded = pd.DataFrame(
            {name: series.eq(value).fillna(False).astype("int8")
             for name, value in zip(names, categories, strict=True)}, index=frame.index,
        )
        # A separate missing indicator is always present; unseen nonmissing categories are all zero.
        missing_name = f"{column}__missing"
        if missing_name in frame.columns or missing_name in encoded.columns:
            raise invalid("Generated missing indicator collides with a column name.")
        encoded[missing_name] = absent.astype("int8")
        result = pd.concat([frame.drop(columns=[column]), encoded], axis=1)
        affected = len(frame)
        details = f"Encode {len(categories)} fitting categories plus missing indicator; unseen values use all zeros."
    else:
        values = numeric(series)
        fitted = values.loc[fit.index].dropna()
        if fitted.empty:
            raise invalid("No finite fitting values are available.")
        if method in {"cap_outliers", "remove_outliers"}:
            if len(fitted) < 4:
                raise invalid("IQR treatment needs at least four fitting observations.")
            q1, q3 = fitted.quantile([0.25, 0.75])
            iqr = q3 - q1
            if not np.isfinite(iqr) or iqr <= 0:
                raise invalid("IQR must be positive and finite to identify outliers.")
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            if not np.isfinite([lower, upper]).all():
                raise invalid("Outlier fences are not finite.")
            outlier = (values < lower) | (values > upper)
            affected = int(outlier.sum())
            if method == "cap_outliers":
                result[column] = values.clip(lower, upper)
            else:
                result = frame.loc[~outlier].copy()
            details = f"Tukey 1.5 x IQR fences: {lower:.6g} to {upper:.6g}."
        else:
            if method == "standard_scale":
                center, spread = float(fitted.mean()), float(fitted.std(ddof=0))
            else:
                center, spread = float(fitted.min()), float(fitted.max() - fitted.min())
            if not np.isfinite([center, spread]).all() or spread <= 0:
                raise invalid("Scaling needs a positive, finite fitted spread.")
            scaled = (values - center) / spread
            if np.isinf(scaled).any():
                raise invalid("Scaling produced non-finite values.")
            result[column] = scaled
            affected = int(values.notna().sum())
            details = f"Fitted offset {center:.6g}; scale {spread:.6g}."
    if result.empty:
        raise invalid("This transformation would remove all rows.")
    return result, HistoryEntry(
        operation=op, affected_rows=affected, rows_removed=len(frame) - len(result), details=details,
    )
