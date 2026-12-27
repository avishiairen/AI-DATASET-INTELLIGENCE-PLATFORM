from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel

from app.core.config import settings
from app.core.exceptions import (
    EmptyDatasetError,
    FileTooLargeError,
    UnsupportedFileError,
)
from app.schemas.dataset import (
    DatasetListItem,
    DatasetMetadata,
    DatasetPreviewResponse,
    DatasetUploadResponse,
    SemanticType,
)
from app.schemas.profile import DatasetProfile, IssuePage, QualityAssessment, Severity
from app.services.ingestion import build_preview_rows, parse_dataset_bytes
from app.storage.repository import LocalDatasetRepository

router = APIRouter(prefix="/datasets", tags=["datasets"])


class SelectSheetRequest(BaseModel):
    sheet_name: str


def get_repository() -> LocalDatasetRepository:
    return LocalDatasetRepository(settings.datasets_dir)


RepoDep = Annotated[LocalDatasetRepository, Depends(get_repository)]


@router.post("/upload", response_model=DatasetUploadResponse, status_code=201)
async def upload_dataset(
    file: Annotated[UploadFile, File(...)],
    repo: RepoDep,
    sheet_name: Annotated[str | None, Form()] = None,
    preview_limit: Annotated[
        int, Query(ge=1, le=settings.max_preview_rows)
    ] = settings.default_preview_rows,
) -> DatasetUploadResponse:
    filename = file.filename or "dataset"
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise UnsupportedFileError(filename, settings.allowed_extensions)

    raw_bytes = await file.read()
    if len(raw_bytes) == 0:
        raise EmptyDatasetError("The uploaded file is empty (0 bytes).")
    if len(raw_bytes) > settings.max_upload_size_bytes:
        raise FileTooLargeError(len(raw_bytes), settings.max_upload_size_bytes)

    parsed = parse_dataset_bytes(
        filename,
        raw_bytes,
        allowed_extensions=settings.allowed_extensions,
        sheet_name=sheet_name.strip() if sheet_name and sheet_name.strip() else None,
    )

    metadata = repo.create_from_upload(
        original_filename=filename,
        raw_bytes=raw_bytes,
        parsed=parsed,
    )
    rows = build_preview_rows(parsed.dataframe, offset=0, limit=preview_limit)
    preview = DatasetPreviewResponse(
        dataset_id=metadata.dataset_id,
        total_rows=metadata.row_count,
        offset=0,
        limit=preview_limit,
        columns=[col.name for col in metadata.columns],
        rows=rows,
    )
    return DatasetUploadResponse(dataset=metadata, preview=preview)


@router.get("", response_model=list[DatasetListItem])
def list_datasets(repo: RepoDep) -> list[DatasetListItem]:
    return repo.list_datasets()


@router.get("/{dataset_id}", response_model=DatasetMetadata)
def get_dataset(dataset_id: str, repo: RepoDep) -> DatasetMetadata:
    return repo.get_metadata(dataset_id)


@router.get("/{dataset_id}/preview", response_model=DatasetPreviewResponse)
def get_dataset_preview(
    dataset_id: str,
    repo: RepoDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[
        int, Query(ge=1, le=settings.max_preview_rows)
    ] = settings.default_preview_rows,
) -> DatasetPreviewResponse:
    metadata = repo.get_metadata(dataset_id)
    parsed = repo.load_raw_dataframe(dataset_id, settings.allowed_extensions)
    rows = build_preview_rows(parsed.dataframe, offset=offset, limit=limit)
    return DatasetPreviewResponse(
        dataset_id=dataset_id,
        total_rows=metadata.row_count,
        offset=offset,
        limit=limit,
        columns=[col.name for col in metadata.columns],
        rows=rows,
    )


@router.post("/{dataset_id}/sheet", response_model=DatasetUploadResponse)
def select_excel_sheet(
    dataset_id: str,
    payload: SelectSheetRequest,
    repo: RepoDep,
    preview_limit: Annotated[
        int, Query(ge=1, le=settings.max_preview_rows)
    ] = settings.default_preview_rows,
) -> DatasetUploadResponse:
    metadata = repo.get_metadata(dataset_id)
    if metadata.file_format != "excel":
        raise UnsupportedFileError(metadata.original_filename, (".xlsx", ".xls"))

    updated_meta, parsed = repo.switch_excel_sheet(
        dataset_id,
        payload.sheet_name,
        settings.allowed_extensions,
    )
    rows = build_preview_rows(parsed.dataframe, offset=0, limit=preview_limit)
    preview = DatasetPreviewResponse(
        dataset_id=dataset_id,
        total_rows=updated_meta.row_count,
        offset=0,
        limit=preview_limit,
        columns=[col.name for col in updated_meta.columns],
        rows=rows,
    )
    return DatasetUploadResponse(dataset=updated_meta, preview=preview)


@router.get("/{dataset_id}/profile", response_model=DatasetProfile)
def get_dataset_profile(
    dataset_id: str, repo: RepoDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    sheet_name: Annotated[str | None, Query()] = None,
    semantic_type: SemanticType | None = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    missing_only: bool = False,
) -> DatasetProfile:
    bundle = repo.get_profile_bundle(dataset_id, settings.allowed_extensions, sheet_name)
    profile = bundle.profile
    columns = [
        c for c in profile.columns
        if (semantic_type is None or c.semantic_type == semantic_type)
        and (not search or search.casefold() in c.name.casefold())
        and (not missing_only or c.missing_count > 0)
    ]
    return profile.model_copy(update={
        "columns": columns[offset:offset + limit], "column_offset": offset,
        "column_limit": limit, "column_matches": len(columns),
    })


@router.get("/{dataset_id}/quality", response_model=QualityAssessment)
def get_dataset_quality(
    dataset_id: str, repo: RepoDep, sheet_name: Annotated[str | None, Query()] = None,
) -> QualityAssessment:
    return repo.get_profile_bundle(dataset_id, settings.allowed_extensions, sheet_name).quality


@router.get("/{dataset_id}/issues", response_model=IssuePage)
def get_dataset_issues(
    dataset_id: str, repo: RepoDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    severity: Severity | None = None,
    sheet_name: Annotated[str | None, Query()] = None,
) -> IssuePage:
    bundle = repo.get_profile_bundle(dataset_id, settings.allowed_extensions, sheet_name)
    counts = {level: sum(i.severity == level for i in bundle.issues) for level in ("High", "Medium", "Low")}
    items = [i for i in bundle.issues if severity is None or i.severity == severity]
    return IssuePage(
        dataset_id=dataset_id, active_sheet=bundle.profile.active_sheet,
        total=len(items), offset=offset, limit=limit, severity_counts=counts,
        issues=items[offset:offset + limit],
    )
