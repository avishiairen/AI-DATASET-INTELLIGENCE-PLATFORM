from fastapi import APIRouter

from app.api.routes.datasets import RepoDep
from app.schemas.eda import Source
from app.schemas.insights import InsightReport, PrioritizeRequest
from app.services.insights import build_insights, prioritize
from app.services.profiling import profile_bundle
from app.storage.cleaning import CleaningWorkspace

router = APIRouter(prefix="/datasets/{dataset_id}/insights", tags=["insights"])


def compute(workspace: CleaningWorkspace, source: Source, revision: str | None = None):
    frame, recipe, training_only = workspace.analysis_frame(source, revision)
    bundle = profile_bundle(frame, workspace.dataset_id, workspace.sheet)
    return build_insights(frame, bundle, source, recipe.revision, training_only)


@router.get("", response_model=InsightReport)
def get_insights(
    dataset_id: str, repo: RepoDep, source: Source = "original",
    sheet_name: str | None = None,
):
    return compute(CleaningWorkspace(repo, dataset_id, sheet_name), source)


@router.post("/prioritize", response_model=InsightReport)
def prioritize_insights(
    dataset_id: str, payload: PrioritizeRequest, repo: RepoDep,
    source: Source = "original", sheet_name: str | None = None,
):
    # Explicit approval is validated by the request schema before any provider call.
    report = compute(CleaningWorkspace(repo, dataset_id, sheet_name), source, payload.revision)
    return prioritize(report)
