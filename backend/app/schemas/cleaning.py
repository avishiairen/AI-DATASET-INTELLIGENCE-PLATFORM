from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Method = Literal[
    "drop_missing", "fill_mean", "fill_median", "fill_mode", "fill_constant",
    "drop_duplicates", "trim", "lowercase", "uppercase", "to_number",
    "to_datetime", "to_text", "cap_outliers", "remove_outliers",
    "one_hot", "standard_scale", "minmax_scale",
]


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Method
    column: str | None = None
    value: str | None = Field(default=None, max_length=1000)


class FitConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["analysis", "ml"] = "analysis"
    target: str | None = None
    train_percent: int = Field(default=80, ge=50, le=90)


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: str
    config: FitConfig
    operation: Operation


class ApplyRequest(PreviewRequest):
    token: str
    approved: Literal[True]


class ResetRequest(BaseModel):
    revision: str
    approved: Literal[True]


class HistoryEntry(BaseModel):
    operation: Operation
    affected_rows: int
    rows_removed: int
    details: str


class Recipe(BaseModel):
    revision: str = "initial"
    config: FitConfig | None = None
    history: list[HistoryEntry] = Field(default_factory=list)


class Snapshot(BaseModel):
    row_count: int
    column_count: int
    missing_cells: int
    duplicate_rows: int
    outlier_cells: int
    quality_score: float | None
    assessed_weight_percent: float
    columns: list[str]
    preview_columns: list[str]
    rows: list[dict[str, object]]


class CleaningState(BaseModel):
    recipe: Recipe
    original: Snapshot
    current: Snapshot
    train_rows: int | None = None
    holdout_rows: int | None = None


class CleaningPreview(BaseModel):
    token: str
    before: Snapshot
    after: Snapshot
    change: HistoryEntry
    train_rows: int | None = None
    holdout_rows: int | None = None
