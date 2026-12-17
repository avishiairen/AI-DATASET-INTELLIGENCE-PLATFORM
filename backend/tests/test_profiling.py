import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.services.profiling import profile_bundle, profile_dataset


def test_clean_dataset_known_numeric_statistics():
    profile = profile_dataset(pd.DataFrame({"amount": [1, 2, 3, 4]}), "demo")
    n = profile.columns[0].numeric
    assert profile.quality_score == 100
    assert profile.total_cells == 4
    assert profile.memory_bytes > 0
    assert n.finite_count == 4
    assert n.mean == n.median == 2.5
    assert n.mode == []
    assert n.variance == pytest.approx(5 / 3)
    assert n.std == pytest.approx(math.sqrt(5 / 3))
    assert n.minimum == 1 and n.maximum == 4 and n.range == 3
    assert n.q1 == 1.75 and n.q3 == 3.25 and n.iqr == 1.5
    assert n.skewness == pytest.approx(0)
    assert n.kurtosis == pytest.approx(-1.2)
    assert n.outlier_count == 0


def test_profile_quality_without_mutation():
    df = pd.DataFrame({
        "amount": [1.0, 1.0, 2.0, np.inf, np.nan],
        "region": ["North", "North", " South ", " ", None],
        "flag": ["yes"] * 5,
    })
    original = df.copy(deep=True)
    bundle = profile_bundle(df, "demo")
    p = bundle.profile
    assert p.missing_cells == 3
    assert p.rows_with_missing == 2
    assert p.duplicate_rows == 1 and p.rows_in_duplicate_groups == 2
    assert p.constant_columns == 1
    assert p.whitespace_cells == 1
    assert p.non_finite_cells == 1
    assert p.quality_score == 77.92
    assert p.columns[0].numeric.mean == pytest.approx(4 / 3)
    assert p.columns[0].numeric.mode == [1.0]
    assert p.columns[0].numeric.mode_tie_count == 1
    assert bundle.quality.assessed_weight_percent == 60
    assert bundle.quality.dimensions[1].status == "indicative"
    assert bundle.quality.dimensions[1].effective_weight == 0
    pd.testing.assert_frame_equal(df, original)
    bundle.model_dump_json()


def test_repeated_categories_and_duplicate_rows_are_only_indicative():
    bundle = profile_bundle(pd.DataFrame({"color": ["red", "red", "blue", "blue"]}), "demo")
    assert bundle.profile.duplicate_rows == 2
    assert bundle.profile.quality_score == 100
    cat = bundle.profile.columns[0].categorical
    assert cat.unique_categories == 2
    assert cat.most_frequent.count == 2
    assert sum(f.count for f in cat.frequencies) == 4
    assert bundle.quality.dimensions[1].score == 50
    assert bundle.quality.dimensions[2].status == "not_assessed"


def test_outliers_and_zscore_union():
    df = pd.DataFrame({"x": [0] * 20 + [100], "empty": [None] * 21})
    bundle = profile_bundle(df, "demo", "Test")
    p = bundle.profile
    assert p.active_sheet == "Test"
    n = p.columns[0].numeric
    assert n.outlier_count == 1 and n.zscore_outlier_count == 1 and n.either_outlier_count == 1
    assert n.lower_whisker == n.upper_whisker == 0
    assert n.outlier_sample == [100]
    assert p.columns[1].missing_percent == 100
    assert not p.columns[1].constant
    finding = next(i for i in bundle.issues if i.category == "Anomaly")
    assert finding.affected_records == 1
    assert finding.affected_percent == 4.76
    assert finding.recommended_action and finding.recommendation_reason


def test_constant_near_constant_and_small_sample():
    df = pd.DataFrame({"a": ["same"] * 20, "b": ["same"] * 19 + ["else"]})
    p = profile_dataset(df, "demo")
    assert p.columns[0].constant
    assert p.columns[1].near_constant
    n = profile_dataset(pd.DataFrame({"n": [4]}), "small").columns[0].numeric
    assert n.std is None and n.variance is None
    assert n.skewness is None and n.kurtosis is None
    assert not n.iqr_assessed and not n.zscore_assessed
    assert n.outlier_count == 0


def test_text_missing_and_placeholder_labels():
    df = pd.DataFrame({"comment": ["a long sentence", "another longer sentence", "", " ", None, "N/A", "Unknown"]})
    col = profile_dataset(df, "demo").columns[0]
    assert col.semantic_type == "text"
    assert col.null_count == col.empty_count == col.whitespace_only_count == 1
    assert col.missing_count == 3
    assert col.suspicious_count == 2
    assert col.distinct_count == 4
    assert col.text.minimum_length == 3
    assert col.text.maximum_length == len("another longer sentence")
    assert col.text.average_length == pytest.approx((15 + 23 + 3 + 7) / 4)


def test_mixed_numeric_and_formatting():
    df = pd.DataFrame({
        "value": ["1", "2", "3", "4", "unknown"],
        "label": ["North", " north ", "North", "South", "South"],
    })
    p = profile_dataset(df, "demo")
    col = p.columns[0]
    assert col.semantic_type == "numerical"
    assert col.numeric.finite_count == 4
    assert col.invalid_count == 1 and col.mixed_type_count == 1
    assert p.columns[1].format_variant_count == 3
    assert p.columns[1].whitespace_count == 1


def test_runtime_mixed_types():
    col = profile_dataset(pd.DataFrame({"mixed": pd.Series([1, "foo", 2, "bar"], dtype=object)}), "demo").columns[0]
    assert col.mixed_type_count == 2
    assert set(col.mixed_types) == {"int", "str"}


def test_datetime_invalid_and_range():
    values = [f"2025-01-{i:02d}" for i in range(1, 10)] + ["not a date", None]
    col = profile_dataset(pd.DataFrame({"date": values}), "demo").columns[0]
    assert col.semantic_type == "datetime"
    assert col.datetime.valid_count == 9
    assert col.datetime.invalid_count == 1
    assert col.datetime.earliest.startswith("2025-01-01")
    assert col.datetime.latest.startswith("2025-01-09")
    assert col.datetime.range_days == 8
    assert col.missing_count == 1


def test_high_cardinality_and_identifier():
    df = pd.DataFrame({"customer_id": [f"A{i:04}" for i in range(100)], "category": [f"C{i:04}" for i in range(100)]})
    p = profile_dataset(df, "demo")
    assert p.columns[0].identifier_candidate
    cat = p.columns[1].categorical
    assert cat.high_cardinality
    assert cat.unique_categories == 100
    assert len(cat.frequencies) == 15
    assert cat.other_count == 85


def test_infinities_all_nulls_and_empty_frame():
    p = profile_dataset(pd.DataFrame({"n": [np.inf, -np.inf], "all_null": [None, None]}), "demo")
    assert p.columns[0].numeric is None
    assert p.columns[0].non_finite_count == 2
    assert p.columns[1].missing_count == 2
    assert p.finite_values == 0
    assert p.quality_score == pytest.approx(29.17)
    empty = profile_dataset(pd.DataFrame(columns=["x"]), "empty")
    assert empty.quality_score is None and empty.row_count == 0


def test_skew_and_extreme_finite_values_are_json_safe():
    n = profile_dataset(pd.DataFrame({"x": [0, 0, 1, 1, 100]}), "demo").columns[0].numeric
    assert n.skewness > 1 and n.kurtosis > 0
    bundle = profile_bundle(pd.DataFrame({"x": [-1e308, 1e308, 1e308, -1e308]}), "extreme")
    assert bundle.profile.columns[0].numeric.variance is None
    assert bundle.profile.columns[0].numeric.range is None
    bundle.model_dump_json()


def test_large_frame_and_unusual_column_names():
    size = 50_000
    df = pd.DataFrame({"gross / revenue (%)": np.arange(size), "city [label]": ["Mumbai"] * size})
    p = profile_dataset(df, "large")
    assert p.row_count == size
    assert p.total_cells == size * 2
    assert p.columns[0].name == "gross / revenue (%)"
    assert p.columns[0].numeric.mean == pytest.approx((size - 1) / 2)
    assert p.columns[1].constant
    assert p.duplicate_rows == 0


def test_bundled_customer_transactions():
    from app.services.ingestion import parse_dataset_bytes

    raw = (Path(__file__).resolve().parents[2] / "sample_data/customer_transactions.csv").read_bytes()
    parsed = parse_dataset_bytes("customer_transactions.csv", raw, allowed_extensions=(".csv",))
    p = profile_dataset(parsed.dataframe, "sample")
    assert p.row_count == 8 and p.column_count == 7
    assert p.missing_cells == 2
    assert p.duplicate_rows == 0
    amount = next(c for c in p.columns if c.name == "order_amount")
    assert amount.numeric.finite_count == 7
    assert amount.numeric.mean == pytest.approx((1450 + 240.50 + 89.99 + 512 + 3200 + 875.25 + 199) / 7)
    date = next(c for c in p.columns if c.name == "order_date")
    assert date.datetime.range_days == 7
