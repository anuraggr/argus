from fastapi import APIRouter
from app.api.v1.endpoints import health, jobs, search, metrics

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health & Operations"])
api_router.include_router(jobs.router, tags=["Crawl Jobs"])
api_router.include_router(search.router, tags=["Full-Text Search"])
api_router.include_router(metrics.router, tags=["Metrics & Observability"])
