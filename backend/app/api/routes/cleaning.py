from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.routes.datasets import RepoDep
from app.schemas.cleaning import (
    ApplyRequest,
    CleaningPreview,
    CleaningState,
    PreviewRequest,
    ResetRequest,
)
from app.storage.cleaning import CleaningWorkspace

router = APIRouter(prefix="/datasets/{dataset_id}/cleaning", tags=["cleaning"])


@router.get("", response_model=CleaningState)
def get_cleaning(dataset_id: str, repo: RepoDep, sheet_name: str | None = None):
    return CleaningWorkspace(repo, dataset_id, sheet_name).state()


@router.post("/preview", response_model=CleaningPreview)
def preview_cleaning(
    dataset_id: str, payload: PreviewRequest, repo: RepoDep, sheet_name: str | None = None,
):
    workspace = CleaningWorkspace(repo, dataset_id, sheet_name)
    return workspace.preview(workspace.recipe(), payload)


@router.post("/apply", response_model=CleaningState)
def apply_cleaning(
    dataset_id: str, payload: ApplyRequest, repo: RepoDep, sheet_name: str | None = None,
):
    return CleaningWorkspace(repo, dataset_id, sheet_name).apply(payload)


@router.post("/reset", response_model=CleaningState)
def reset_cleaning(
    dataset_id: str, payload: ResetRequest, repo: RepoDep, sheet_name: str | None = None,
):
    return CleaningWorkspace(repo, dataset_id, sheet_name).reset(payload.revision)


@router.get("/export")
def export_cleaning(
    dataset_id: str, repo: RepoDep, sheet_name: str | None = None,
    partition: Literal["all", "train", "holdout"] = "all",
):
    csv = CleaningWorkspace(repo, dataset_id, sheet_name).export(partition)
    return Response(
        csv, media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{dataset_id}-{partition}-cleaned.csv"'},
    )
