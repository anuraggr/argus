import hashlib
import json
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, text
from app.models.page import Page
from app.schemas.search import SearchResponse, SearchResultItem
from app.queue.redis import get_redis
from app.core.logging import logger

SEARCH_CACHE_TTL_SECONDS = 300  # 5 minutes cache TTL


class SearchService:
    """
    Handles full-text search with caching.
    """

    @staticmethod
    async def search(db: AsyncSession, query: str, limit: int = 20) -> SearchResponse:
        cleaned_query = query.strip()
        if not cleaned_query:
            return SearchResponse(query=query, total_results=0, cached=False, results=[])

        cache_key = f"argus:search:{hashlib.md5(cleaned_query.lower().encode()).hexdigest()}"
        try:
            redis = await get_redis()
            cached_data = await redis.get(cache_key)
            if cached_data:
                logger.info(f"Search cache HIT for query: '{cleaned_query}'")
                cached_json = json.loads(cached_data)
                cached_json["cached"] = True
                return SearchResponse(**cached_json)
        except Exception as exc:
            logger.warning(f"Redis search cache check failed: {exc}")
            redis = None

        logger.info(f"Search cache MISS for query: '{cleaned_query}'. Executing database query...")

        dialect_name = db.bind.dialect.name if db.bind else "postgresql"

        results: List[SearchResultItem] = []

        if dialect_name == "postgresql":
            results = await SearchService._search_postgres(db, cleaned_query, limit)
        else:
            results = await SearchService._search_fallback(db, cleaned_query, limit)

        response = SearchResponse(
            query=cleaned_query,
            total_results=len(results),
            cached=False,
            results=results
        )

        if redis and results:
            try:
                await redis.set(
                    cache_key,
                    json.dumps(response.model_dump()),
                    ex=SEARCH_CACHE_TTL_SECONDS
                )
            except Exception as exc:
                logger.warning(f"Failed to write search response to Redis cache: {exc}")

        return response

    @staticmethod
    async def _search_postgres(db: AsyncSession, query: str, limit: int) -> List[SearchResultItem]:
        ts_query = func.websearch_to_tsquery("english", query)
        ts_vector = func.to_tsvector(
            "english",
            func.coalesce(Page.title, "") + " " + func.coalesce(Page.content, "")
        )

        score_expr = func.ts_rank_cd(ts_vector, ts_query).label("score")
        snippet_expr = func.ts_headline(
            "english",
            func.coalesce(Page.content, ""),
            ts_query,
            "StartSel=<b>, StopSel=</b>, MaxWords=35, MinWords=15, ShortWord=3"
        ).label("snippet")

        stmt = (
            select(
                Page.title,
                Page.url,
                snippet_expr,
                score_expr
            )
            .where(ts_vector.op("@@")(ts_query))
            .order_by(score_expr.desc())
            .limit(limit)
        )

        res = await db.execute(stmt)
        rows = res.all()

        results = []
        for title, url, snippet, score in rows:
            results.append(
                SearchResultItem(
                    title=title or url,
                    url=url,
                    snippet=snippet or "",
                    score=round(float(score), 4)
                )
            )
        return results

    @staticmethod
    async def _search_fallback(db: AsyncSession, query: str, limit: int) -> List[SearchResultItem]:
        """
        Fallback search implementation for SQLite / non-Postgres environments (used in unit tests).
        """
        terms = query.lower().split()
        conditions = [or_(Page.title.ilike(f"%{term}%"), Page.content.ilike(f"%{term}%")) for term in terms]

        stmt = select(Page).where(*conditions).limit(limit)
        res = await db.execute(stmt)
        pages = res.scalars().all()

        results = []
        for page in pages:
            content = page.content or ""
            title = page.title or page.url

            snippet = content[:160] + "..." if len(content) > 160 else content
            for term in terms:
                if term in snippet.lower():
                    # Highlight matching term
                    start_idx = snippet.lower().find(term)
                    matched_word = snippet[start_idx:start_idx + len(term)]
                    snippet = snippet.replace(matched_word, f"<b>{matched_word}</b>")

            score = 0.5
            if any(term in (title or "").lower() for term in terms):
                score += 0.5

            results.append(
                SearchResultItem(
                    title=title,
                    url=page.url,
                    snippet=snippet,
                    score=round(score, 4)
                )
            )

        results.sort(key=lambda x: x.score, reverse=True)
        return results


search_service = SearchService()
