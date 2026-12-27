from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.eda import Source
from app.schemas.profile import Severity


class Finding(BaseModel):
    evidence_id: str
    category: str
    severity: Severity
    title: str
    columns: list[str]
    evidence: str
    explanation: str
    recommendation: str
    affected_records: int | None = None
    affected_percent: float | None = None
    coefficient: float | None = None
    complete_pairs: int | None = None


class InsightReport(BaseModel):
    dataset_id: str
    active_sheet: str | None
    source: Source
    revision: str
    training_only: bool
    row_count: int
    column_count: int
    missing_cells: int
    duplicate_rows: int
    quality_score: float | None
    assessed_weight_percent: float
    total_quality_issues: int
    correlation_columns_analyzed: int
    correlation_columns_eligible: int
    findings: list[Finding]
    methodology: str
    ai_available: bool
    ranking: Literal["local", "gemini"] = "local"
    model: str | None = None
    warning: str | None = None


class PrioritizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: str = Field(min_length=1, max_length=64)
    approved: Literal[True]
