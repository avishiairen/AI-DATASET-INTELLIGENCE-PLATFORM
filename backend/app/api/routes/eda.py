from typing import Annotated

from fastapi import APIRouter, Query

from app.api.routes.datasets import RepoDep
from app.schemas.eda import (
    CorrelationMatrix,
    Distribution,
    EdaOverview,
    Method,
    Relationship,
    Source,
    VifResult,
)
from app.services import eda
from app.storage.cleaning import CleaningWorkspace

router = APIRouter(prefix="/datasets/{dataset_id}/eda", tags=["eda"])


def load_frame(repo, dataset_id, sheet_name, source, revision=None):
    workspace = CleaningWorkspace(repo, dataset_id, sheet_name)
    frame, recipe, training_only = workspace.analysis_frame(source, revision)
    return frame, recipe.revision, training_only


@router.get("", response_model=EdaOverview)
def overview(dataset_id: str, repo: RepoDep, source: Source = "original", sheet_name: str | None = None):
    frame, revision, training_only = load_frame(repo, dataset_id, sheet_name, source)
    return EdaOverview(
        source=source, revision=revision, training_only=training_only,
        row_count=len(frame), columns=eda.describe_columns(frame),
    )


@router.get("/distribution", response_model=Distribution)
def distribution(
    dataset_id: str, repo: RepoDep, column: str,
    bins: Annotated[int, Query(ge=5, le=50)] = 15, source: Source = "original",
    sheet_name: str | None = None, revision: str | None = None,
):
    frame, _, _ = load_frame(repo, dataset_id, sheet_name, source, revision)
    return eda.distribution(frame, column, bins)


@router.get("/correlations", response_model=CorrelationMatrix)
def correlations(
    dataset_id: str, repo: RepoDep, columns: Annotated[list[str] | None, Query()] = None,
    method: Method = "pearson", source: Source = "original", sheet_name: str | None = None,
    revision: str | None = None,
):
    frame, _, _ = load_frame(repo, dataset_id, sheet_name, source, revision)
    return eda.correlations(frame, columns, method)


@router.get("/vif", response_model=VifResult)
def vif(
    dataset_id: str, repo: RepoDep, columns: Annotated[list[str] | None, Query()] = None,
    source: Source = "original", sheet_name: str | None = None, revision: str | None = None,
):
    frame, _, _ = load_frame(repo, dataset_id, sheet_name, source, revision)
    return eda.vif(frame, columns)


@router.get("/relationship", response_model=Relationship)
def relationship(
    dataset_id: str, repo: RepoDep, x: str, y: str, method: Method = "pearson",
    source: Source = "original", sheet_name: str | None = None, revision: str | None = None,
):
    frame, _, _ = load_frame(repo, dataset_id, sheet_name, source, revision)
    return eda.relationship(frame, x, y, method)
