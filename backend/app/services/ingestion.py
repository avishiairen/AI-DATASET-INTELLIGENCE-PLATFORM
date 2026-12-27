from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from app.core.exceptions import (
    DatasetParseError,
    EmptyDatasetError,
    InvalidSheetError,
    UnsupportedFileError,
)
from app.services.type_detector import to_json_safe

CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
CANDIDATE_DELIMITERS = (",", ";", "\t", "|")


@dataclass
class ParsedDataset:
    dataframe: pd.DataFrame
    file_format: Literal["csv", "excel"]
    encoding: str | None = None
    delimiter: str | None = None
    sheet_names: list[str] | None = None
    active_sheet: str | None = None


def _normalize_column_names(columns: pd.Index) -> list[str]:
    """Ensure column names are non-empty unique strings while preserving meaning."""
    seen: dict[str, int] = {}
    normalized: list[str] = []
    for idx, col in enumerate(columns):
        base = str(col).strip()
        if not base or base == "nan":
            base = f"column_{idx + 1}"
        if base in seen:
            seen[base] += 1
            candidate = f"{base}_{seen[base]}"
            while candidate in seen:
                seen[base] += 1
                candidate = f"{base}_{seen[base]}"
            seen[candidate] = 1
            normalized.append(candidate)
        else:
            seen[base] = 1
            normalized.append(base)
    return normalized


def _detect_csv_delimiter(sample_text: str) -> str:
    """Detect delimiter reliably from a text sample, defaulting to comma."""
    non_empty_lines = [line for line in sample_text.splitlines() if line.strip()][:20]
    sample = "\n".join(non_empty_lines)
    if not sample:
        return ","

    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="".join(CANDIDATE_DELIMITERS))
        if dialect.delimiter in CANDIDATE_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass

    first_line = non_empty_lines[0]
    counts = {delim: first_line.count(delim) for delim in CANDIDATE_DELIMITERS}
    best_delim = max(counts, key=lambda d: counts[d])
    return best_delim if counts[best_delim] > 0 else ","


def _read_csv_bytes(raw_bytes: bytes) -> ParsedDataset:
    if not raw_bytes.strip():
        raise EmptyDatasetError("The CSV file is empty.")

    # Reject obvious binary payloads masquerading as CSV
    if b"\x00" in raw_bytes[:4096]:
        raise DatasetParseError("The file contains binary null bytes and is not a valid text CSV.")

    decoded_text: str | None = None
    used_encoding: str | None = None
    for encoding in CSV_ENCODINGS:
        try:
            decoded_text = raw_bytes.decode(encoding)
            used_encoding = encoding
            break
        except UnicodeDecodeError:
            continue

    if decoded_text is None:
        raise DatasetParseError(
            "Unable to decode CSV text using supported encodings (UTF-8, Windows-1252, Latin-1)."
        )

    delimiter = _detect_csv_delimiter(decoded_text[:16384])

    try:
        df = pd.read_csv(
            io.StringIO(decoded_text),
            sep=delimiter,
            low_memory=False,
            keep_default_na=False,
            na_values=[""],
        )
    except pd.errors.EmptyDataError as exc:
        raise EmptyDatasetError("The CSV file has no parseable headers or rows.") from exc
    except Exception as exc:
        raise DatasetParseError(f"Failed to parse CSV file: {exc}") from exc

    if df.shape[1] == 0:
        raise EmptyDatasetError("The CSV file contains no columns.")
    if df.shape[0] == 0:
        raise EmptyDatasetError("The CSV file contains headers but zero data rows.")

    df.columns = _normalize_column_names(df.columns)
    return ParsedDataset(
        dataframe=df,
        file_format="csv",
        encoding=used_encoding,
        delimiter=delimiter,
    )


def _read_excel_bytes(raw_bytes: bytes, sheet_name: str | None = None) -> ParsedDataset:
    if not raw_bytes:
        raise EmptyDatasetError("The Excel file is empty.")

    buffer = io.BytesIO(raw_bytes)
    try:
        excel_file = pd.ExcelFile(buffer)
    except Exception as exc:
        raise DatasetParseError(f"Failed to open Excel workbook: {exc}") from exc

    sheet_names = [str(name) for name in excel_file.sheet_names]
    if not sheet_names:
        raise EmptyDatasetError("The Excel workbook contains no worksheets.")

    target_sheet = sheet_name if sheet_name is not None else sheet_names[0]
    if target_sheet not in sheet_names:
        raise InvalidSheetError(target_sheet, sheet_names)

    try:
        df = pd.read_excel(excel_file, sheet_name=target_sheet, keep_default_na=False, na_values=[""])
    except Exception as exc:
        raise DatasetParseError(
            f"Failed to parse worksheet '{target_sheet}': {exc}"
        ) from exc

    if df.shape[1] == 0:
        raise EmptyDatasetError(f"Worksheet '{target_sheet}' contains no columns.")
    if df.shape[0] == 0:
        raise EmptyDatasetError(f"Worksheet '{target_sheet}' contains zero data rows.")

    df.columns = _normalize_column_names(df.columns)
    return ParsedDataset(
        dataframe=df,
        file_format="excel",
        sheet_names=sheet_names,
        active_sheet=target_sheet,
    )


def parse_dataset_bytes(
    filename: str,
    raw_bytes: bytes,
    *,
    allowed_extensions: tuple[str, ...],
    sheet_name: str | None = None,
) -> ParsedDataset:
    """Parse raw uploaded CSV or Excel bytes into a validated DataFrame."""
    ext = Path(filename).suffix.lower()
    if ext not in allowed_extensions:
        raise UnsupportedFileError(filename, allowed_extensions)

    if ext == ".csv":
        return _read_csv_bytes(raw_bytes)

    return _read_excel_bytes(raw_bytes, sheet_name=sheet_name)


def build_preview_rows(
    df: pd.DataFrame, *, offset: int = 0, limit: int = 100
) -> list[dict[str, object]]:
    """Slice a DataFrame and return JSON-serializable row dictionaries."""
    sliced = df.iloc[offset : offset + limit]
    columns = [str(col) for col in sliced.columns]
    rows: list[dict[str, object]] = []
    for row_tuple in sliced.itertuples(index=False, name=None):
        rows.append(
            {col: to_json_safe(val) for col, val in zip(columns, row_tuple, strict=True)}
        )
    return rows
