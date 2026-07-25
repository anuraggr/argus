from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.api.v1.api import api_router
from app.api.v1.endpoints import jobs, search, metrics
from app.api.middleware.rate_limit import RedisRateLimitMiddleware
from app.queue.redis import init_redis, close_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} in environment '{settings.APP_ENV}'...")
    await init_redis()

    yield

    logger.info(f"Shutting down {settings.APP_NAME}...")
    await close_redis()


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RedisRateLimitMiddleware)
    app.include_router(api_router, prefix=settings.API_V1_STR)
    app.include_router(jobs.router, tags=["Crawl Jobs (Root Aliases)"])
    app.include_router(search.router, tags=["Full-Text Search (Root Aliases)"])
    app.include_router(metrics.router, tags=["Metrics (Root Aliases)"])

    return app


app = create_application()