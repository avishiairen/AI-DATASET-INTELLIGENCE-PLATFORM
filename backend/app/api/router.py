from fastapi import APIRouter

from app.api.routes import cleaning, datasets, eda, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(datasets.router)


api_router.include_router(cleaning.router)
api_router.include_router(eda.router)
