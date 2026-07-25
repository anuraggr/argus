from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.search import SearchResponse
from app.services.search_service import search_service

router = APIRouter()


@router.get(
    "/search",
    response_model=SearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search Crawled Pages",
    description="Search crawled pages by keyword"
)
async def search_pages(
    q: str = Query(..., min_length=1, max_length=255, description="Search query string", examples=["python async"]),
    limit: int = Query(20, ge=1, le=100, description="Max search results to return"),
    db: AsyncSession = Depends(get_db)
) -> SearchResponse:
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search query string 'q' cannot be empty."
        )

    return await search_service.search(db=db, query=q, limit=limit)
