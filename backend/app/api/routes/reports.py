from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.routes.datasets import RepoDep
from app.schemas.eda import Source
from app.services.insights import build_insights
from app.services.profiling import profile_bundle
from app.services.reporting import export_archive, render_html
from app.storage.cleaning import CleaningWorkspace

router = APIRouter(prefix="/datasets/{dataset_id}/reports", tags=["reports"])


@router.get("")
def download_report(
    dataset_id: str, repo: RepoDep, source: Source = "original",
    format: Literal["html", "zip", "csv"] = "html",
    sheet_name: str | None = None, revision: str | None = None,
):
    workspace = CleaningWorkspace(repo, dataset_id, sheet_name)
    frame, recipe, training_only = workspace.analysis_frame(source, revision)
    # Dataset ID was validated by the repository. Never use user-uploaded filenames in headers.
    prefix = f"{dataset_id}-{source}" + ("-train" if training_only else "")
    if format == "csv":
        content, media = frame.to_csv(index=False), "text/csv"
    else:
        filename = repo.get_metadata(dataset_id).original_filename
        bundle = profile_bundle(frame, dataset_id, workspace.sheet)
        insights = build_insights(frame, bundle, source, recipe.revision, training_only)
        if format == "zip":
            content = export_archive(frame, filename, bundle, insights, recipe)
            media = "application/zip"
        else:
            content = render_html(filename, bundle, insights, recipe)
            media = "text/html"
    return Response(
        content=content, media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{prefix}.{format}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
