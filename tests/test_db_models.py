import uuid
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.base import Base
from app.models.job import Job
from app.models.page import Page
from app.models.link import Link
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
async def test_job_and_page_persistence(session_factory):
    job_uuid = uuid.uuid4()
    
    async with session_factory() as db1:
        job = await job_service.create_job(
            db=db1,
            root_url="https://example.com",
            max_depth=2,
            job_id=job_uuid
        )
        assert job.id == job_uuid
        assert job.status == "queued"

    async with session_factory() as db2:
        page = await page_service.save_crawled_page(
            db=db2,
            job_id=job_uuid,
            url="https://example.com",
            title="Example Title",
            content="Example clean text content",
            status_code=200,
            links=["https://example.com/about", "https://example.com/contact"]
        )
        assert page is not None
        assert page.title == "Example Title"
        assert len(page.outgoing_links) == 2

    async with session_factory() as db3:
        fetched_job = await job_service.get_job(db3, job_uuid)
        assert fetched_job is not None
        assert len(fetched_job.pages) == 1
        assert fetched_job.pages[0].url == "https://example.com"
