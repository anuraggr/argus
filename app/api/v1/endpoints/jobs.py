from fastapi import APIRouter, HTTPException, status
from app.schemas.jobs import CrawlJobCreate, CrawlJobResponse, JobStatusResponse
from app.queue.manager import queue_manager
from app.utils.url import canonicalize_url
from app.core.logging import logger

router = APIRouter()


@router.post(
    "/crawl",
    response_model=CrawlJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit Crawl Job",
    description="Submit a URL for crawling"
)
async def create_crawl_job(job_in: CrawlJobCreate) -> CrawlJobResponse:
    canonical_url = canonicalize_url(str(job_in.url))
    if not canonical_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid target URL provided."
        )

    job_id = await queue_manager.create_job(url=canonical_url, depth=job_in.depth)
    return CrawlJobResponse(job_id=job_id, status="queued")


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Job Status",
    description="Get current status and metrics for a crawl job"
)
async def get_job_status(job_id: str) -> JobStatusResponse:
    job_info = await queue_manager.get_job_status(job_id)
    if not job_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crawl job with ID '{job_id}' not found."
        )
    
    return JobStatusResponse(**job_info)
