import time
from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from app.queue.redis import get_redis
from app.core.logging import logger

RATE_LIMIT_REQUESTS = 60  # 60 requests
RATE_LIMIT_WINDOW_SECONDS = 60  # per 60 seconds


class RedisRateLimitMiddleware(BaseHTTPMiddleware):


    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        if path in ["/api/v1/health", "/health", "/api/v1/metrics", "/metrics"]:
            return await call_next(request)

        client_ip = request.client.host if request.client else "127.0.0.1"
        key = f"argus:ratelimit:{client_ip}"
        now = time.time()
        window_start = now - RATE_LIMIT_WINDOW_SECONDS

        try:
            redis = await get_redis()
            async with redis.pipeline(transaction=True) as pipe:
                pipe.zremrangebyscore(key, 0, window_start)
                pipe.zadd(key, {str(now): now})
                pipe.zcard(key)
                pipe.expire(key, RATE_LIMIT_WINDOW_SECONDS)
                
                results = await pipe.execute()
                current_request_count = results[2]

            remaining = max(0, RATE_LIMIT_REQUESTS - current_request_count)

            if current_request_count > RATE_LIMIT_REQUESTS:
                logger.warning(f"Rate limit exceeded for IP {client_ip} on {path} ({current_request_count} reqs)")
                return Response(
                    content='{"detail": "Rate limit exceeded. Too many requests."}',
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    media_type="application/json",
                    headers={
                        "X-RateLimit-Limit": str(RATE_LIMIT_REQUESTS),
                        "X-RateLimit-Remaining": "0",
                        "Retry-After": str(RATE_LIMIT_WINDOW_SECONDS),
                    }
                )

            response = await call_next(request)
            response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_REQUESTS)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response

        except Exception as exc:
            logger.error(f"Rate limiting error (allowing request): {exc}")
            return await call_next(request)
