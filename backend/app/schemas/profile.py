from pydantic import BaseModel


class NumericProfile(BaseModel):
    minimum: float | None
    maximum: float | None
    mean: float | None
    median: float | None
    std: float | None
    q1: float | None
    q3: float | None
    outlier_count: int


class ColumnProfile(BaseModel):
    name: str
    missing_count: int
    missing_percent: float
    distinct_count: int
    constant: bool
    whitespace_count: int
    non_finite_count: int
    numeric: NumericProfile | None = None


class DatasetProfile(BaseModel):
    dataset_id: str
    active_sheet: str | None
    row_count: int
    column_count: int
    missing_cells: int
    duplicate_rows: int
    constant_columns: int
    whitespace_cells: int
    non_finite_cells: int
    quality_score: float
    completeness: float
    uniqueness: float
    finite_values: float
    columns: list[ColumnProfile]
