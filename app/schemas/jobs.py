from typing import List, Optional
from pydantic import BaseModel, Field, HttpUrl


class CrawlJobCreate(BaseModel):
    url: str = Field(..., description="Root URL to begin crawling", examples=["https://news.ycombinator.com"])
    depth: int = Field(2, ge=0, le=10, description="Max depth limit for crawling links")


class CrawlJobResponse(BaseModel):
    job_id: str = Field(..., description="Unique job execution identifier")
    status: str = Field("queued", description="Initial job status")


class JobStatusResponse(BaseModel):
    job_id: str
    status: str = Field(..., description="queued, running, completed, or failed")
    pages_crawled: int = Field(0, description="Total number of pages successfully crawled")
    depth: int = Field(..., description="Target crawl depth limit")
    errors: List[str] = Field(default_factory=list, description="Log of encountered crawler errors")
