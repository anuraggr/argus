from typing import List, Optional
from pydantic import BaseModel, Field


class SearchResultItem(BaseModel):
    title: str = Field(..., description="Document page title")
    url: str = Field(..., description="Canonical URL of the document")
    snippet: str = Field(..., description="Highlighted text snippet containing search terms")
    score: float = Field(..., description="Full-text search relevance rank score")


class SearchResponse(BaseModel):
    query: str = Field(..., description="Search query string")
    total_results: int = Field(..., description="Total matching documents count")
    cached: bool = Field(False, description="Indicates if result was served from Redis cache")
    results: List[SearchResultItem] = Field(..., description="Ranked search result items")
