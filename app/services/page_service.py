import uuid
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.page import Page
from app.models.link import Link
from app.core.logging import logger


class PageService:
    @staticmethod
    async def save_crawled_page(
        db: AsyncSession,
        job_id: uuid.UUID,
        url: str,
        title: str,
        content: str,
        status_code: int,
        links: List[str]
    ) -> Optional[Page]:
        try:
            stmt = select(Page).where(Page.url == url)
            res = await db.execute(stmt)
            existing_page = res.scalar_one_or_none()

            if existing_page:
                logger.debug(f"Page URL already exists in database: {url}")
                return existing_page

            page = Page(
                job_id=job_id,
                url=url,
                title=title,
                content=content,
                status_code=status_code,
            )
            db.add(page)
            await db.flush()  # Flush to get page.id for links

            for target_url in links:
                link = Link(source_page_id=page.id, target_url=target_url)
                db.add(link)

            await db.commit()
            await db.refresh(page)
            return page

        except IntegrityError as exc:
            await db.rollback()
            logger.warning(f"Integrity error saving page {url}: {exc}")
            return None
        except Exception as exc:
            await db.rollback()
            logger.error(f"Error persisting page {url} to PostgreSQL: {exc}", exc_info=True)
            return None


page_service = PageService()
