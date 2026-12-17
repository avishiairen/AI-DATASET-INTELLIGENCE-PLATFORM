import numpy as np
import pandas as pd

from app.services.profiling import profile_dataset


def test_profile_reports_quality_without_mutation():
    df = pd.DataFrame({
        "amount": [1.0, 1.0, 2.0, np.inf, np.nan],
        "region": ["North", "North", " South ", " ", None],
        "flag": ["yes"] * 5,
    })
    original = df.copy(deep=True)
    profile = profile_dataset(df, "demo")
    assert profile.row_count == 5
    assert profile.missing_cells == 3
    assert profile.duplicate_rows == 1
    assert profile.constant_columns == 1
    assert profile.whitespace_cells == 1
    assert profile.non_finite_cells == 1
    assert profile.quality_score == 82.0
    assert profile.columns[0].numeric.mean == 4 / 3
    pd.testing.assert_frame_equal(df, original)
    profile.model_dump_json()


def test_outlier_and_empty_columns():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 100], "empty": [None] * 5})
    profile = profile_dataset(df, "demo", "Test")
    assert profile.active_sheet == "Test"
    assert profile.columns[0].numeric.outlier_count == 1
    assert profile.columns[1].missing_percent == 100
    assert not profile.columns[1].constant


def test_empty_frame():
    profile = profile_dataset(pd.DataFrame(columns=["x"]), "demo")
    assert profile.row_count == 0
    assert profile.quality_score == 0
    assert profile.columns[0].missing_percent == 0
