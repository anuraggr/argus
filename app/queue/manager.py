import json
import uuid
import time
from typing import Optional, Dict, Any, List
from redis.asyncio import Redis
from app.queue.redis import get_redis
from app.db.session import AsyncSessionLocal
from app.services.job_service import job_service
from app.core.metrics import DLQ_TASKS_TOTAL, QUEUE_SIZE_GAUGE
from app.core.logging import logger

HIGH_PRIORITY_QUEUE_KEY = "argus:queue:high"
QUEUE_KEY = "argus:queue:jobs"
DLQ_KEY = "argus:queue:dlq"


def _pending_key(job_id: str) -> str:
    return f"argus:job:{job_id}:pending"


class QueueManager:

    @staticmethod
    async def create_job(url: str, depth: int, priority: bool = False) -> str:
        """Initialize crawl job and enqueue root task."""
        redis = await get_redis()
        job_uuid = uuid.uuid4()
        job_id = str(job_uuid)
        job_hash_key = f"argus:job:{job_id}"

        try:
            async with AsyncSessionLocal() as db:
                await job_service.create_job(db=db, root_url=url, max_depth=depth, job_id=job_uuid)
        except Exception as exc:
            logger.error(f"Failed to persist initial job {job_id} to PostgreSQL: {exc}")

        job_meta = {
            "job_id": job_id,
            "root_url": url,
            "status": "queued",
            "pages_crawled": "0",
            "max_depth": str(depth),
            "created_at": str(time.time()),
            "errors": json.dumps([]),
        }

        await redis.hset(job_hash_key, mapping=job_meta)
        await redis.set(_pending_key(job_id), 1)

        task_payload = {
            "job_id": job_id,
            "url": url,
            "depth": 0,
            "max_depth": depth,
        }

        target_queue = HIGH_PRIORITY_QUEUE_KEY if priority else QUEUE_KEY
        await redis.rpush(target_queue, json.dumps(task_payload))

        logger.info(
            f"Enqueued initial crawl job {job_id} into {'HIGH PRIORITY' if priority else 'STANDARD'} queue "
            f"for URL: {url} at depth 0"
        )
        return job_id

    @staticmethod
    async def dequeue_task(timeout: int = 2) -> Optional[Dict[str, Any]]:
        """Dequeue task payload, prioritizing high-priority queue."""
        redis = await get_redis()
        result = await redis.blpop([HIGH_PRIORITY_QUEUE_KEY, QUEUE_KEY], timeout=timeout)
        if not result:
            return None
        queue_name, raw_payload = result
        return json.loads(raw_payload)

    @staticmethod
    async def enqueue_child_tasks(job_id: str, urls: List[str], depth: int, max_depth: int, priority: bool = False) -> int:
        """Enqueue child tasks. Increment pending counter before pushing to queue to avoid hitting zero transiently."""
        if not urls:
            return 0

        redis = await get_redis()
        count = len(urls)

        await redis.incrby(_pending_key(job_id), count)

        target_queue = HIGH_PRIORITY_QUEUE_KEY if priority else QUEUE_KEY
        pipe = redis.pipeline(transaction=False)
        for url in urls:
            task_payload = {
                "job_id": job_id,
                "url": url,
                "depth": depth,
                "max_depth": max_depth,
            }
            pipe.rpush(target_queue, json.dumps(task_payload))
        await pipe.execute()

        return count

    @staticmethod
    async def complete_task(job_id: str) -> bool:
        """Decrement pending counter. Must be called exactly once per dequeued task."""
        redis = await get_redis()
        pending = await redis.decr(_pending_key(job_id))

        if pending <= 0:
            # All tasks for this job have finished processing
            await QueueManager.update_job_status(job_id, "completed")
            logger.info(f"[{job_id}] All tasks completed. Job marked as 'completed'.")
            return True

        return False

    @staticmethod
    async def push_to_dlq(task_payload: Dict[str, Any], error_reason: str) -> None:
        """Push failed tasks to DLQ."""
        redis = await get_redis()
        dlq_item = {
            **task_payload,
            "failed_at": str(time.time()),
            "error_reason": error_reason,
        }
        await redis.rpush(DLQ_KEY, json.dumps(dlq_item))
        DLQ_TASKS_TOTAL.inc()
        logger.error(f"Task for URL '{task_payload.get('url')}' pushed to DLQ. Reason: {error_reason}")

    @staticmethod
    async def is_url_visited(job_id: str, canonical_url: str) -> bool:
        """Return True if URL was already visited."""
        redis = await get_redis()
        set_key = f"argus:visited:{job_id}"
        added = await redis.sadd(set_key, canonical_url)
        return added == 0

    @staticmethod
    async def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status."""
        redis = await get_redis()
        job_hash_key = f"argus:job:{job_id}"
        data = await redis.hgetall(job_hash_key)
        if not data:
            return None

        errors = json.loads(data.get("errors", "[]"))
        return {
            "job_id": data.get("job_id", job_id),
            "status": data.get("status", "unknown"),
            "pages_crawled": int(data.get("pages_crawled", 0)),
            "depth": int(data.get("max_depth", 0)),
            "errors": errors,
        }

    @staticmethod
    async def update_job_status(job_id: str, status: str) -> None:
        """Update job status."""
        redis = await get_redis()
        job_hash_key = f"argus:job:{job_id}"
        await redis.hset(job_hash_key, "status", status)

        try:
            async with AsyncSessionLocal() as db:
                await job_service.update_job_metrics(db=db, job_id=uuid.UUID(job_id), status=status)
        except Exception as exc:
            logger.error(f"Failed to update job status in PostgreSQL: {exc}")

    @staticmethod
    async def increment_pages_crawled(job_id: str) -> int:
        """Increment crawled pages count."""
        redis = await get_redis()
        job_hash_key = f"argus:job:{job_id}"
        count = await redis.hincrby(job_hash_key, "pages_crawled", 1)
        return count

    @staticmethod
    async def record_job_error(job_id: str, error_msg: str) -> None:
        """Append error message to job."""
        redis = await get_redis()
        job_hash_key = f"argus:job:{job_id}"
        raw_errors = await redis.hget(job_hash_key, "errors")
        errors = json.loads(raw_errors) if raw_errors else []
        errors.append(error_msg)
        await redis.hset(job_hash_key, "errors", json.dumps(errors))


queue_manager = QueueManager()
