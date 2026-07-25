import urllib.robotparser
from typing import Optional
import httpx
from app.utils.url import get_domain
from app.core.logging import logger
from app.queue.redis import get_redis


ROBOTS_CACHE_TTL_SECONDS = 3600  # 1 hour cache TTL for robots.txt rules


class RobotsManager:
    """Check robots.txt rules."""

    def __init__(self, user_agent: str = "ArgusBot"):
        self.user_agent = user_agent

    async def can_fetch(self, url: str, http_client: httpx.AsyncClient) -> bool:
        domain = get_domain(url)
        if not domain:
            return False

        robots_url = f"{domain}/robots.txt"
        cache_key = f"argus:robots:{domain}"

        try:
            redis = await get_redis()
            cached_robots = await redis.get(cache_key)
        except Exception:
            redis = None
            cached_robots = None

        if cached_robots is not None:
            robots_content = cached_robots
        else:
            robots_content = await self._fetch_robots_txt(robots_url, http_client)
            if redis and robots_content is not None:
                try:
                    await redis.set(cache_key, robots_content, ex=ROBOTS_CACHE_TTL_SECONDS)
                except Exception as exc:
                    logger.warning(f"Failed to cache robots.txt in Redis: {exc}")

        if not robots_content:
            # If robots.txt doesn't exist (e.g. 404), crawling is allowed by default
            return True

        parser = urllib.robotparser.RobotFileParser()
        parser.parse(robots_content.splitlines())
        return parser.can_fetch(self.user_agent, url)

    async def _fetch_robots_txt(self, robots_url: str, http_client: httpx.AsyncClient) -> Optional[str]:
        try:
            response = await http_client.get(robots_url, timeout=5.0, follow_redirects=True)
            if response.status_code == 200:
                return response.text
            return ""
        except Exception as exc:
            logger.debug(f"Could not fetch robots.txt from {robots_url}: {exc}")
            return ""


robots_manager = RobotsManager()
