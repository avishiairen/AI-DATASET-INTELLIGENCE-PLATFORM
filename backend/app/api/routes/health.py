from fastapi import APIRouter

from app.core.config import settings
from app.schemas.dataset import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version="0.1.0",
        phase="Phase 1: Foundation & Ingestion",
    )
