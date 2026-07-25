import uuid
import pytest
from unittest.mock import patch, AsyncMock
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.base import Base
from app.models.job import Job
from app.models.page import Page
from app.services.search_service import search_service
from app.services.job_service import job_service
from app.services.page_service import page_service


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_search_service_query(session_factory):
    job_uuid = uuid.uuid4()

    # Populate DB with sample pages
    async with session_factory() as db:
        await job_service.create_job(db, "https://python.org", 2, job_id=job_uuid)
        await page_service.save_crawled_page(
            db=db,
            job_id=job_uuid,
            url="https://python.org/async",
            title="Python Asyncio Documentation",
            content="FastAPI uses Python asyncio for asynchronous programming and distributed systems.",
            status_code=200,
            links=[]
        )
        await page_service.save_crawled_page(
            db=db,
            job_id=job_uuid,
            url="https://example.com/cooking",
            title="Baking Recipes",
            content="Delicious cake baking and pastry recipes.",
            status_code=200,
            links=[]
        )

    # Search for 'asyncio'
    async with session_factory() as db:
        with patch("app.queue.redis.get_redis", side_effect=RuntimeError("No redis")):
            res = await search_service.search(db, query="asyncio", limit=10)
            assert res.total_results == 1
            assert res.results[0].url == "https://python.org/async"
            assert "<b>asyncio</b>" in res.results[0].snippet


@pytest.mark.asyncio
async def test_search_endpoint_api(async_client: AsyncClient):
    mock_search_res = {
        "query": "fastapi",
        "total_results": 1,
        "cached": False,
        "results": [
            {
                "title": "FastAPI Web Framework",
                "url": "https://fastapi.tiangolo.com",
                "snippet": "High performance <b>FastAPI</b> backend framework.",
                "score": 0.95
            }
        ]
    }

    with patch("app.services.search_service.search_service.search", return_value=mock_search_res):
        response = await async_client.get("/search?q=fastapi")
        assert response.status_code == 200
        data = response.json()
        assert data["query"] == "fastapi"
        assert len(data["results"]) == 1
        assert data["results"][0]["score"] == 0.95
