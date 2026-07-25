import uuid
import json
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.job import Job
from app.core.logging import logger


class JobService:
    @staticmethod
    async def create_job(db: AsyncSession, root_url: str, max_depth: int, job_id: Optional[uuid.UUID] = None) -> Job:
        job = Job(
            id=job_id or uuid.uuid4(),
            root_url=root_url,
            status="queued",
            max_depth=max_depth,
            pages_crawled=0,
            error_log=json.dumps([])
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)
        return job

    @staticmethod
    async def get_job(db: AsyncSession, job_id: uuid.UUID) -> Optional[Job]:
        result = await db.execute(select(Job).where(Job.id == job_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def update_job_metrics(
        db: AsyncSession,
        job_id: uuid.UUID,
        status: Optional[str] = None,
        pages_crawled: Optional[int] = None,
        errors: Optional[List[str]] = None
    ) -> Optional[Job]:
        job = await JobService.get_job(db, job_id)
        if not job:
            return None

        if status:
            job.status = status
        if pages_crawled is not None:
            job.pages_crawled = pages_crawled
        if errors is not None:
            job.error_log = json.dumps(errors)

        await db.commit()
        await db.refresh(job)
        return job


job_service = JobService()
