"""Bounded, read-only exploratory analysis using the existing numerical stack."""
from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np
import pandas as pd

from app.core.exceptions import DatasetPlatformError
from app.schemas.eda import (
    BoxSummary,
    CategoryCount,
    Column,
    CorrelationMatrix,
    Distribution,
    GroupSummary,
    HistogramBin,
    Relationship,
    TestResult,
    VifResult,
    VifValue,
)
from app.services.cleaning import missing
from app.services.profile_statistics import numerical_profile
from app.services.type_detector import infer_semantic_type

MAX_COLUMNS = 20
MAX_GROUPS = 20
MAX_POINTS = 500
MAX_TEST_ROWS = 10_000
PERMUTATIONS = 999


def invalid(message: str) -> DatasetPlatformError:
    return DatasetPlatformError(message, code="invalid_eda")


def kind(series: pd.Series) -> str:
    return infer_semantic_type(series[~missing(series)])[0]


def valid(series: pd.Series) -> pd.Series:
    if kind(series) == "numerical":
        values = series.to_numpy(dtype=float, na_value=np.nan)
        return pd.Series(np.isfinite(values), index=series.index)
    return ~missing(series)


def array(series: pd.Series) -> np.ndarray:
    return series.to_numpy(dtype=float, na_value=np.nan)


def scaled(values: np.ndarray) -> np.ndarray:
    return values / (float(np.abs(values).max()) or 1.0)


def describe_columns(frame: pd.DataFrame) -> list[Column]:
    return [
        Column(name=name, kind=kind(frame[name]), valid_count=int(mask.sum()),
               distinct_count=int(frame.loc[mask, name].nunique()))
        for name in frame.columns
        for mask in [valid(frame[name])]
    ]


def column(frame: pd.DataFrame, name: str) -> pd.Series:
    if name not in frame.columns:
        raise invalid("Select an existing column.")
    return frame[name]


def box_summary(values: pd.Series) -> BoxSummary | None:
    profile, _, _, _ = numerical_profile(values)
    if profile is None:
        return None
    return BoxSummary(
        minimum=profile.minimum, q1=profile.q1, median=profile.median,
        q3=profile.q3, maximum=profile.maximum, lower_whisker=profile.lower_whisker,
        upper_whisker=profile.upper_whisker, outlier_count=profile.outlier_count,
    )


def distribution(frame: pd.DataFrame, name: str, bins: int) -> Distribution:
    series = column(frame, name)
    dtype = kind(series)
    values = series[valid(series)]
    out = Distribution(
        column=name, kind=dtype, valid_count=len(values), excluded_count=len(series) - len(values),
    )
    if values.empty:
        return out
    if dtype == "numerical":
        numbers = array(values)
        out.box = box_summary(values)
        if numbers.min() == numbers.max():
            out.histogram = [HistogramBin(
                lower=float(numbers[0]), upper=float(numbers[0]), count=len(numbers),
            )]
        else:
            scale = float(np.abs(numbers).max()) or 1.0
            normalized = numbers / scale
            # Explicit edges allow scaled extremes and near-constant ranges without overflow.
            edges = np.unique(np.linspace(normalized.min(), normalized.max(), bins + 1))
            if len(edges) == 1:
                out.histogram = [HistogramBin(
                    lower=float(numbers.min()), upper=float(numbers.max()), count=len(numbers),
                )]
            else:
                counts, edges = np.histogram(normalized, bins=edges)
                out.histogram = [
                    HistogramBin(lower=float(a * scale), upper=float(b * scale), count=int(n))
                    for a, b, n in zip(edges[:-1], edges[1:], counts, strict=True)
                ]
    else:
        counts = values.value_counts()
        out.categories = [
            CategoryCount(label=str(label), count=int(count))
            for label, count in counts.head(15).items()
        ]
        out.other_count = len(values) - sum(item.count for item in out.categories)
    return out


def numeric_columns(frame: pd.DataFrame, selected: list[str] | None) -> list[str]:
    names = selected if selected is not None else [
        name for name in frame.columns if kind(frame[name]) == "numerical"
    ][:MAX_COLUMNS]
    if len(names) > MAX_COLUMNS or len(names) != len(set(names)):
        raise invalid(f"Select up to {MAX_COLUMNS} distinct numerical columns.")
    if any(kind(column(frame, name)) != "numerical" for name in names):
        raise invalid("Correlation and VIF require numerical columns.")
    return names


def correlation(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3:
        return None
    a, b = scaled(x), scaled(y)
    a, b = a - a.mean(), b - b.mean()
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return None
    return float(np.clip(np.dot(a, b) / denom, -1, 1))


def ranks(x: np.ndarray) -> np.ndarray:
    return pd.Series(x).rank(method="average").to_numpy(dtype=float)


def correlations(frame: pd.DataFrame, selected: list[str] | None, method: str) -> CorrelationMatrix:
    names = numeric_columns(frame, selected)
    arrays = [array(frame[name]) for name in names]
    size = len(names)
    values = [[None for _ in names] for _ in names]
    counts = [[0 for _ in names] for _ in names]
    for i in range(size):
        for j in range(i, size):
            mask = np.isfinite(arrays[i]) & np.isfinite(arrays[j])
            x, y = arrays[i][mask], arrays[j][mask]
            if method == "spearman":
                x, y = ranks(x), ranks(y)
            value = correlation(x, y)
            values[i][j] = values[j][i] = value
            counts[i][j] = counts[j][i] = len(x)
    return CorrelationMatrix(method=method, columns=names, values=values, counts=counts)


def vif(frame: pd.DataFrame, selected: list[str] | None) -> VifResult:
    names = numeric_columns(frame, selected)
    if not names:
        return VifResult(complete_rows=len(frame), values=[])
    matrix = np.column_stack([array(frame[name]) for name in names])
    matrix = matrix[np.isfinite(matrix).all(axis=1)]
    n = len(matrix)
    if n <= len(names):
        return VifResult(complete_rows=n, values=[
            VifValue(column=name, value=None, status="insufficient_rows") for name in names
        ])
    matrix = np.column_stack([scaled(matrix[:, i]) for i in range(len(names))])
    matrix -= matrix.mean(axis=0)
    norms = np.linalg.norm(matrix, axis=0)
    results = []
    for i, name in enumerate(names):
        if norms[i] == 0:
            results.append(VifValue(column=name, value=None, status="constant"))
            continue
        others = [j for j in range(len(names)) if j != i and norms[j] > 0]
        y = matrix[:, i] / norms[i]
        if others:
            x = matrix[:, others] / norms[others]
            coefficients = np.linalg.lstsq(x, y, rcond=None)[0]
            residual = y - x @ coefficients
            rss = float(residual @ residual)
        else:
            rss = 1.0
        if rss <= 1e-12:
            results.append(VifValue(column=name, value=None, status="collinear"))
        else:
            results.append(VifValue(column=name, value=max(1.0, 1.0 / rss), status="ok"))
    return VifResult(complete_rows=n, values=results)


def permutation_test(
    name: str, statistic: float | None, shuffled: np.ndarray,
    compute: Callable[[np.ndarray], float | None], *, two_sided: bool = False,
) -> TestResult:
    note = (
        "Monte Carlo permutation p-value (fixed seed, 999 permutations). "
        "Assumes exchangeable independent observations under the null; unadjusted for multiple tests."
    )
    observed = None if statistic is None or not math.isfinite(statistic) else statistic
    out = TestResult(name=name, statistic=observed, p_value=None, permutations=0, note=note)
    if statistic is None or not math.isfinite(statistic):
        out.note = "Statistic is undefined for these observations (constant or insufficient variation)."
        return out
    if len(shuffled) > MAX_TEST_ROWS:
        out.note = f"Inference omitted above {MAX_TEST_ROWS:,} complete rows; descriptive results use all rows."
        return out
    rng = np.random.default_rng(42)
    threshold = abs(statistic) if two_sided else statistic
    extreme = 0
    for _ in range(PERMUTATIONS):
        result = compute(rng.permutation(shuffled))
        if result is None or math.isnan(result):
            out.note = "Inference is undefined for one or more permutations."
            return out
        test = abs(result) if two_sided else result
        extreme += test >= threshold - 1e-12
    out.p_value = (extreme + 1) / (PERMUTATIONS + 1)
    out.permutations = PERMUTATIONS
    return out


def groups_for(series: pd.Series) -> tuple[np.ndarray, list[str]]:
    codes, unique = pd.factorize(series, sort=False)
    if len(unique) > MAX_GROUPS:
        raise invalid(f"Relationship tests support at most {MAX_GROUPS} distinct categories per column.")
    return codes, [str(v) for v in unique]


def group_stat(values: np.ndarray, codes: np.ndarray, sizes: np.ndarray) -> tuple[float | None, float | None]:
    k = len(sizes)
    if k < 2:
        return None, None
    means = np.bincount(codes, weights=values, minlength=k) / sizes
    deviations = values - means[codes]
    within = np.bincount(codes, weights=deviations ** 2, minlength=k)
    between = float(np.sum(sizes * (means - values.mean()) ** 2))
    total = float(within.sum() + between)
    effect = between / total if total > 0 else None
    if len(values) <= k or np.any(sizes < 2):
        return None, effect
    if k == 2:
        denominator = float(np.sqrt(np.sum(within / (sizes - 1) / sizes)))
        delta = float(means[0] - means[1])
        stat = delta / denominator if denominator > 0 else (math.inf if delta else 0.0)
    else:
        denominator = float(within.sum() / (len(values) - k))
        stat = between / (k - 1) / denominator if denominator > 0 else (math.inf if between else 0.0)
    return stat, effect


def relationship(frame: pd.DataFrame, x_name: str, y_name: str, method: str) -> Relationship:
    if x_name == y_name:
        raise invalid("Select two different columns.")
    x, y = column(frame, x_name), column(frame, y_name)
    x_kind, y_kind = kind(x), kind(y)
    supported = {"numerical", "categorical", "boolean", "text"}
    if x_kind not in supported or y_kind not in supported:
        raise invalid("Use numerical or discrete category columns for relationship analysis.")
    mask = valid(x) & valid(y)
    x, y = x[mask], y[mask]
    n = len(x)
    common = {"x": x_name, "y": y_name, "valid_count": n, "excluded_count": len(frame) - n}
    if x_kind == y_kind == "numerical":
        a, b = array(x), array(y)
        fit_a, fit_b = (ranks(a), ranks(b)) if method == "spearman" else (a, b)
        effect = correlation(fit_a, fit_b)
        test = permutation_test(
            method.title() + " correlation", effect, fit_b,
            lambda candidate: correlation(fit_a, candidate), two_sided=True,
        )
        indices = np.arange(n) if n <= MAX_POINTS else np.sort(
            np.random.default_rng(42).choice(n, MAX_POINTS, replace=False)
        )
        return Relationship(
            **common, kind="numeric_numeric", effect_name=method.title() + " r",
            effect=effect, test=test, points=list(zip(a[indices], b[indices], strict=True)),
        )
    if x_kind == "numerical" or y_kind == "numerical":
        number, category = (x, y) if x_kind == "numerical" else (y, x)
        codes, labels = groups_for(category)
        values = array(number)
        summaries = []
        if n:
            normalized = scaled(values)
            sizes = np.bincount(codes)
            stat, effect = group_stat(normalized, codes, sizes)
            for i, label in enumerate(labels):
                group = values[codes == i]
                box = box_summary(pd.Series(group))
                assert box is not None
                summaries.append(GroupSummary(
                    label=label, count=len(group),
                    mean=float(scaled(group).mean() * (float(np.abs(group).max()) or 1.0)),
                    box=box,
                ))
        else:
            normalized, sizes, stat, effect = values, np.array([], dtype=int), None, None
        name = "Welch t statistic" if len(labels) == 2 else "One-way ANOVA F statistic"
        test = permutation_test(
            name, stat, normalized,
            lambda candidate: group_stat(candidate, codes, sizes)[0],
            two_sided=len(labels) == 2,
        )
        return Relationship(
            **common, kind="numeric_category", effect_name="Eta squared", effect=effect, test=test,
            groups=summaries, numeric_column=str(number.name),
        )
    a, row_labels = groups_for(x)
    b, col_labels = groups_for(y)
    r, c = len(row_labels), len(col_labels)

    def table(codes: np.ndarray) -> np.ndarray:
        return np.bincount(a * c + codes, minlength=r * c).reshape(r, c)

    observed = table(b)
    expected = np.outer(observed.sum(axis=1), observed.sum(axis=0)) / n if n else observed
    def chi_square(codes: np.ndarray) -> float | None:
        if r < 2 or c < 2:
            return None
        return float(np.sum((table(codes) - expected) ** 2 / expected))

    stat = chi_square(b)
    effect = math.sqrt(stat / (n * min(r - 1, c - 1))) if stat is not None else None
    test = permutation_test("Chi-square statistic", stat, b, chi_square)
    return Relationship(
        **common, kind="category_category", effect_name="Cramer's V", effect=effect,
        test=test, row_labels=row_labels, column_labels=col_labels, contingency=observed.tolist(),
    )
