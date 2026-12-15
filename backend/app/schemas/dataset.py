from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SemanticType = Literal["numerical", "categorical", "datetime", "text", "boolean"]
FileFormat = Literal["csv", "excel"]


class ColumnSummary(BaseModel):
    """Schema and basic Phase 1 detection metadata for a single column."""

    name: str
    position: int
    raw_dtype: str
    semantic_type: SemanticType
    detection_reason: str
    non_null_count: int
    null_count: int
    unique_count: int
    sample_values: list[Any] = Field(default_factory=list)


class DatasetMetadata(BaseModel):
    """Persisted metadata describing an uploaded dataset."""

    dataset_id: str
    original_filename: str
    file_format: FileFormat
    file_size_bytes: int
    uploaded_at: datetime
    row_count: int
    column_count: int
    encoding: str | None = None
    delimiter: str | None = None
    sheet_names: list[str] = Field(default_factory=list)
    active_sheet: str | None = None
    semantic_type_counts: dict[SemanticType, int]
    columns: list[ColumnSummary]


class DatasetPreviewResponse(BaseModel):
    """Paginated slice of dataset rows safe for JSON serialization."""

    dataset_id: str
    total_rows: int
    offset: int
    limit: int
    columns: list[str]
    rows: list[dict[str, Any]]


class DatasetUploadResponse(BaseModel):
    """Combined response returned immediately after uploading a dataset."""

    dataset: DatasetMetadata
    preview: DatasetPreviewResponse


class DatasetListItem(BaseModel):
    """Compact summary for listing uploaded datasets in the workspace."""

    dataset_id: str
    original_filename: str
    file_format: FileFormat
    file_size_bytes: int
    uploaded_at: datetime
    row_count: int
    column_count: int
    active_sheet: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_name: str
    version: str
    phase: str
