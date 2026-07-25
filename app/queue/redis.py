from typing import Optional
from redis.asyncio import ConnectionPool, Redis
from app.core.config import settings
from app.core.logging import logger

redis_pool: Optional[ConnectionPool] = None
redis_client: Optional[Redis] = None


async def init_redis() -> None:
    global redis_pool, redis_client
    logger.info(f"Connecting to Redis at {settings.REDIS_URL}...")
    redis_pool = ConnectionPool.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        max_connections=20
    )
    redis_client = Redis(connection_pool=redis_pool)
    try:
        await redis_client.ping()
        logger.info("Successfully connected to Redis.")
    except Exception as exc:
        logger.error(f"Failed to connect to Redis during startup: {exc}")


async def close_redis() -> None:
    global redis_pool, redis_client
    if redis_client:
        await redis_client.aclose()
        logger.info("Closed Redis client.")
    if redis_pool:
        await redis_pool.aclose()
        logger.info("Closed Redis connection pool.")


async def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis client is not initialized.")
    return redis_client


async def check_redis_health() -> bool:
    try:
        if redis_client is None:
            return False
        res = await redis_client.ping()
        return res is True or res == "PONG"
    except Exception as exc:
        logger.error(f"Redis health check failed: {exc}")
        return False
