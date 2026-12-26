from typing import Literal

from pydantic import BaseModel

Source = Literal["original", "cleaned"]
Method = Literal["pearson", "spearman"]
Kind = Literal["numerical", "categorical", "datetime", "text", "boolean"]


class Column(BaseModel):
    name: str
    kind: Kind
    valid_count: int
    distinct_count: int


class EdaOverview(BaseModel):
    source: Source
    revision: str
    training_only: bool
    row_count: int
    columns: list[Column]


class HistogramBin(BaseModel):
    lower: float
    upper: float
    count: int


class CategoryCount(BaseModel):
    label: str
    count: int


class BoxSummary(BaseModel):
    minimum: float
    q1: float
    median: float
    q3: float
    maximum: float
    lower_whisker: float
    upper_whisker: float
    outlier_count: int


class Distribution(BaseModel):
    column: str
    kind: Kind
    valid_count: int
    excluded_count: int
    histogram: list[HistogramBin] = []
    box: BoxSummary | None = None
    categories: list[CategoryCount] = []
    other_count: int = 0


class CorrelationMatrix(BaseModel):
    method: Method
    columns: list[str]
    values: list[list[float | None]]
    counts: list[list[int]]


class VifValue(BaseModel):
    column: str
    value: float | None
    status: Literal["ok", "constant", "collinear", "insufficient_rows"]


class VifResult(BaseModel):
    complete_rows: int
    values: list[VifValue]


class TestResult(BaseModel):
    name: str
    statistic: float | None
    p_value: float | None
    permutations: int
    note: str


class GroupSummary(BaseModel):
    label: str
    count: int
    mean: float
    box: BoxSummary


class Relationship(BaseModel):
    x: str
    y: str
    kind: Literal["numeric_numeric", "numeric_category", "category_category"]
    valid_count: int
    excluded_count: int
    effect_name: str
    effect: float | None
    test: TestResult
    points: list[tuple[float, float]] = []
    groups: list[GroupSummary] = []
    numeric_column: str | None = None
    row_labels: list[str] = []
    column_labels: list[str] = []
    contingency: list[list[int]] = []
