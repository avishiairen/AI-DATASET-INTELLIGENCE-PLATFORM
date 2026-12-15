import io

import pandas as pd
import pytest

from app.core.exceptions import (
    DatasetParseError,
    EmptyDatasetError,
    InvalidSheetError,
    UnsupportedFileError,
)
from app.services.ingestion import build_preview_rows, parse_dataset_bytes

ALLOWED = (".csv", ".xlsx", ".xls")


def test_parse_semicolon_cp1252_csv() -> None:
    csv_text = "id;city;amount\n1;München;12.5\n2;Zürich;\n"
    raw = csv_text.encode("cp1252")

    parsed = parse_dataset_bytes("sales.csv", raw, allowed_extensions=ALLOWED)

    assert parsed.file_format == "csv"
    assert parsed.delimiter == ";"
    assert parsed.encoding in ("cp1252", "latin-1")
    assert parsed.dataframe.shape == (2, 3)

    rows = build_preview_rows(parsed.dataframe, offset=0, limit=10)
    assert rows[0]["city"] == "München"
    assert rows[1]["amount"] is None


def test_parse_excel_with_multiple_sheets() -> None:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(
            writer, sheet_name="Summary", index=False
        )
        pd.DataFrame({"date": ["2025-01-01", "2025-01-02"], "score": [91, 88]}).to_excel(
            writer, sheet_name="Metrics", index=False
        )

    raw = buf.getvalue()
    parsed = parse_dataset_bytes(
        "report.xlsx", raw, allowed_extensions=ALLOWED, sheet_name="Metrics"
    )

    assert parsed.file_format == "excel"
    assert parsed.sheet_names == ["Summary", "Metrics"]
    assert parsed.active_sheet == "Metrics"
    assert list(parsed.dataframe.columns) == ["date", "score"]


def test_invalid_sheet_raises_clear_error() -> None:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1]}).to_excel(writer, sheet_name="OnlySheet", index=False)

    with pytest.raises(InvalidSheetError):
        parse_dataset_bytes(
            "report.xlsx", buf.getvalue(), allowed_extensions=ALLOWED, sheet_name="Missing"
        )


def test_rejects_unsupported_empty_and_binary_files() -> None:
    with pytest.raises(UnsupportedFileError):
        parse_dataset_bytes("archive.parquet", b"123", allowed_extensions=ALLOWED)

    with pytest.raises(EmptyDatasetError):
        parse_dataset_bytes("empty.csv", b"   \n", allowed_extensions=ALLOWED)

    with pytest.raises(EmptyDatasetError):
        parse_dataset_bytes("headers_only.csv", b"col_a,col_b\n", allowed_extensions=ALLOWED)

    with pytest.raises(DatasetParseError):
        parse_dataset_bytes("corrupt.csv", b"a,b\x00\x01\x02", allowed_extensions=ALLOWED)
