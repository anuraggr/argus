import asyncio
import signal
import uuid
import httpx
from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.queue.redis import init_redis, close_redis
from app.queue.manager import queue_manager
from app.crawler.robots import robots_manager
from app.crawler.fetcher import page_fetcher
from app.crawler.parser import html_parser
from app.utils.url import canonicalize_url
from app.db.session import AsyncSessionLocal
from app.services.page_service import page_service
from app.core.metrics import CRAWLED_PAGES_TOTAL


class CrawlerWorker:

    def __init__(self):
        self.is_running = True

    def stop(self, *args):
        logger.info("Received termination signal. Stopping worker...")
        self.is_running = False

    async def run(self):
        setup_logging()
        logger.info("Initializing Argus Worker Process...")
        await init_redis()

        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self.stop)
            except NotImplementedError:
                pass

        limits = httpx.Limits(max_keepalive_connections=20, max_connections=50)
        timeout = httpx.Timeout(timeout=settings.CRAWL_TIMEOUT_SECONDS)

        async with httpx.AsyncClient(limits=limits, timeout=timeout) as http_client:
            logger.info("Worker consumer loop started. Waiting for crawl tasks in Redis...")

            while self.is_running:
                try:
                    task = await queue_manager.dequeue_task(timeout=2)
                    if not task:
                        await asyncio.sleep(0.5)
                        continue

                    await self.process_task(task, http_client)

                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    logger.error(f"Unexpected exception in worker loop: {exc}", exc_info=True)
                    await asyncio.sleep(1)

        logger.info("Shutting down Worker Redis connections...")
        await close_redis()
        logger.info("Worker process terminated cleanly.")

    async def process_task(self, task: dict, http_client: httpx.AsyncClient):
        job_id = task["job_id"]
        raw_url = task["url"]
        depth = task["depth"]
        max_depth = task["max_depth"]

        canonical_url = canonicalize_url(raw_url)
        if not canonical_url:
            await queue_manager.complete_task(job_id)
            return

        current_status = await queue_manager.get_job_status(job_id)
        if current_status and current_status["status"] == "queued":
            await queue_manager.update_job_status(job_id, "running")

        already_visited = await queue_manager.is_url_visited(job_id, canonical_url)
        if already_visited:
            logger.debug(f"Skipping duplicate URL already visited in job {job_id}: {canonical_url}")
            await queue_manager.complete_task(job_id)
            return

        allowed = await robots_manager.can_fetch(canonical_url, http_client)
        if not allowed:
            msg = f"Robots.txt restricted crawling for URL: {canonical_url}"
            logger.info(f"[{job_id}] {msg}")
            await queue_manager.record_job_error(job_id, msg)
            await queue_manager.complete_task(job_id)
            return

        logger.info(f"[{job_id}] Crawling (depth {depth}/{max_depth}): {canonical_url}")

        fetch_result = await page_fetcher.fetch(canonical_url, http_client)
        if not fetch_result.is_success:
            err_msg = f"Failed to fetch {canonical_url}: {fetch_result.error_message}"
            logger.warning(f"[{job_id}] {err_msg}")
            await queue_manager.record_job_error(job_id, err_msg)
            await queue_manager.push_to_dlq(task, fetch_result.error_message or "Fetch failed")
            await queue_manager.complete_task(job_id)
            return

        parsed = html_parser.parse(fetch_result.html_content, base_url=canonical_url)

        try:
            async with AsyncSessionLocal() as db:
                await page_service.save_crawled_page(
                    db=db,
                    job_id=uuid.UUID(job_id),
                    url=canonical_url,
                    title=parsed.title,
                    content=parsed.visible_text,
                    status_code=fetch_result.status_code or 200,
                    links=parsed.links
                )
        except Exception as exc:
            logger.error(f"[{job_id}] Failed to persist page {canonical_url} to PostgreSQL: {exc}")

        crawled_count = await queue_manager.increment_pages_crawled(job_id)
        CRAWLED_PAGES_TOTAL.labels(status="success").inc()

        logger.info(
            f"[{job_id}] Processed #{crawled_count} | Title: '{parsed.title[:50]}' | "
            f"Links extracted: {len(parsed.links)}"
        )

        if depth < max_depth:
            enqueued_count = await queue_manager.enqueue_child_tasks(
                job_id, parsed.links, depth + 1, max_depth
            )
            logger.debug(f"[{job_id}] Enqueued {enqueued_count} child links for depth {depth + 1}")

        await queue_manager.complete_task(job_id)


if __name__ == "__main__":
    worker = CrawlerWorker()
    asyncio.run(worker.run())
