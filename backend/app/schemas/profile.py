from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.dataset import SemanticType

Scalar = str | int | float | bool
Severity = Literal["Low", "Medium", "High"]


class Frequency(BaseModel):
    value: Scalar
    count: int
    percent: float


class NumericProfile(BaseModel):
    finite_count: int
    minimum: float
    maximum: float
    mean: float | None
    median: float
    std: float | None
    variance: float | None
    range: float | None
    mode: list[float]
    mode_tie_count: int
    q1: float
    q3: float
    iqr: float | None
    skewness: float | None
    kurtosis: float | None
    iqr_lower_fence: float | None
    iqr_upper_fence: float | None
    lower_whisker: float
    upper_whisker: float
    outlier_count: int
    zscore_outlier_count: int
    either_outlier_count: int
    iqr_assessed: bool
    zscore_assessed: bool
    outlier_sample: list[float]


class CategoryProfile(BaseModel):
    unique_categories: int
    frequencies: list[Frequency]
    other_count: int
    most_frequent: Frequency | None
    high_cardinality: bool


class DatetimeProfile(BaseModel):
    valid_count: int
    invalid_count: int
    earliest: str | None
    latest: str | None
    range_days: float | None
    interpretation: str


class TextProfile(BaseModel):
    average_length: float | None
    minimum_length: int | None
    maximum_length: int | None
    empty_strings: int


class ColumnProfile(BaseModel):
    name: str
    position: int
    semantic_type: SemanticType
    raw_dtype: str
    detection_reason: str
    missing_count: int
    missing_percent: float
    null_count: int
    empty_count: int
    whitespace_only_count: int
    distinct_count: int
    constant: bool
    near_constant: bool
    dominant_percent: float
    whitespace_count: int
    non_finite_count: int
    invalid_count: int
    mixed_type_count: int
    mixed_types: list[str]
    format_variant_count: int
    identifier_candidate: bool
    suspicious_count: int
    numeric: NumericProfile | None = None
    categorical: CategoryProfile | None = None
    datetime: DatetimeProfile | None = None
    text: TextProfile | None = None


class QualityDimension(BaseModel):
    name: str
    status: Literal["assessed", "indicative", "not_assessed"]
    score: float | None
    nominal_weight: float
    effective_weight: float
    explanation: str


class QualityAssessment(BaseModel):
    dataset_id: str
    active_sheet: str | None
    quality_score: float | None
    assessed_weight_percent: float
    dimensions: list[QualityDimension]
    methodology: str


class QualityIssue(BaseModel):
    title: str
    category: str
    severity: Severity
    affected_columns: list[str]
    affected_records: int
    affected_percent: float
    explanation: str
    recommended_action: str
    recommendation_reason: str


class IssuePage(BaseModel):
    dataset_id: str
    active_sheet: str | None
    total: int
    offset: int
    limit: int
    severity_counts: dict[Severity, int]
    issues: list[QualityIssue]


class DatasetProfile(BaseModel):
    dataset_id: str
    active_sheet: str | None
    row_count: int
    column_count: int
    total_cells: int
    memory_bytes: int
    semantic_type_counts: dict[SemanticType, int]
    missing_cells: int
    rows_with_missing: int
    duplicate_rows: int
    rows_in_duplicate_groups: int
    constant_columns: int
    whitespace_cells: int
    non_finite_cells: int
    invalid_cells: int
    mixed_type_cells: int
    outlier_cells: int
    issue_count: int
    quality_score: float | None
    completeness: float | None
    uniqueness: float | None
    finite_values: float | None
    column_matches: int = 0
    column_offset: int = 0
    column_limit: int = 100
    columns: list[ColumnProfile]


class ProfileBundle(BaseModel):
    profile: DatasetProfile
    quality: QualityAssessment
    issues: list[QualityIssue] = Field(default_factory=list)
