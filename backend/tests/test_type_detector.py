import pandas as pd

from app.services.type_detector import infer_semantic_type, summarize_columns, to_json_safe


def test_infer_semantic_types_across_mixed_dataframe() -> None:
    df = pd.DataFrame(
        {
            "customer_id": [1001, 1002, 1003, 1004, 1005, 1006],
            "revenue": [120.5, 99.0, None, 410.25, 0.0, 215.75],
            "is_active": [True, False, True, True, False, True],
            "plan_tier": ["free", "pro", "pro", "enterprise", "free", "pro"],
            "signup_date": [
                "2025-01-10",
                "2025-02-14",
                "2025-03-01",
                "2025-04-19",
                "2025-05-22",
                "2025-06-30",
            ],
            "notes": [
                "Onboarded via self-serve checkout flow",
                "Requested enterprise SSO integration details",
                "Follow-up scheduled with solutions engineer",
                "Annual contract signed for 50 seats",
                "Upgraded after 14-day trial period",
                "Reported minor latency on CSV export",
            ],
            "string_bool": ["yes", "no", "yes", "yes", "no", "no"],
            "year_as_str": ["2020", "2021", "2022", "2023", "2024", "2025"],
        }
    )

    summaries, counts = summarize_columns(df)
    by_name = {col.name: col for col in summaries}

    assert by_name["customer_id"].semantic_type == "numerical"
    assert by_name["revenue"].semantic_type == "numerical"
    assert by_name["revenue"].null_count == 1
    assert by_name["revenue"].non_null_count == 5
    assert by_name["is_active"].semantic_type == "boolean"
    assert by_name["plan_tier"].semantic_type == "categorical"
    assert by_name["signup_date"].semantic_type == "datetime"
    assert by_name["notes"].semantic_type == "text"
    assert by_name["string_bool"].semantic_type == "boolean"
    # Pure 4-digit year strings must NOT be misclassified as datetime
    assert by_name["year_as_str"].semantic_type != "datetime"

    assert counts["numerical"] == 2
    assert counts["boolean"] == 2
    assert counts["datetime"] == 1


def test_all_null_column_defaults_safely_to_text() -> None:
    series = pd.Series([None, None, None], dtype="object")
    semantic_type, _ = infer_semantic_type(series)
    assert semantic_type == "text"


def test_to_json_safe_handles_nan_and_inf() -> None:
    assert to_json_safe(float("nan")) is None
    assert to_json_safe(float("inf")) is None
    assert to_json_safe(float("-inf")) is None
    assert to_json_safe(pd.Timestamp("2025-01-15T10:30:00")) == "2025-01-15T10:30:00"
