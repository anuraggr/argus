import asyncio
import random
from typing import Optional, Dict, Any
import httpx
from app.core.config import settings
from app.core.logging import logger


class CrawlFetchResult:
    def __init__(
        self,
        url: str,
        status_code: Optional[int] = None,
        html_content: Optional[str] = None,
        error_message: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
    ):
        self.url = url
        self.status_code = status_code
        self.html_content = html_content
        self.error_message = error_message
        self.headers = headers or {}

    @property
    def is_success(self) -> bool:
        return self.status_code == 200 and self.html_content is not None


class AsyncPageFetcher:
    """Async HTTP page fetcher."""

    def __init__(
        self,
        timeout: int = settings.CRAWL_TIMEOUT_SECONDS,
        max_retries: int = settings.CRAWL_MAX_RETRIES,
        user_agent: str = "ArgusBot/1.0",
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.headers = {
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    async def fetch(self, url: str, client: httpx.AsyncClient) -> CrawlFetchResult:
        attempt = 0
        initial_delay = 0.5  # half second base delay

        while attempt <= self.max_retries:
            try:
                response = await client.get(
                    url,
                    headers=self.headers,
                    timeout=self.timeout,
                    follow_redirects=True,
                )

                if response.status_code == 200:
                    content_type = response.headers.get("content-type", "").lower()
                    if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                        return CrawlFetchResult(
                            url=url,
                            status_code=response.status_code,
                            error_message=f"Ignored non-HTML content type: {content_type}",
                        )

                    return CrawlFetchResult(
                        url=url,
                        status_code=200,
                        html_content=response.text,
                        headers=dict(response.headers),
                    )
                
                # Do not retry on 4xx client errors (e.g. 404, 403)
                if 400 <= response.status_code < 500:
                    return CrawlFetchResult(
                        url=url,
                        status_code=response.status_code,
                        error_message=f"HTTP Client Error {response.status_code}",
                    )

                error_msg = f"HTTP Server Error {response.status_code}"

            except (httpx.TimeoutException, httpx.NetworkError, httpx.ProtocolError) as exc:
                error_msg = f"Network exception: {type(exc).__name__} - {str(exc)}"
            except Exception as exc:
                error_msg = f"Unexpected fetch error: {str(exc)}"

            attempt += 1
            if attempt <= self.max_retries:
                backoff_delay = initial_delay * (2 ** (attempt - 1)) + random.uniform(0.1, 0.5)
                logger.warning(
                    f"Fetch failed for {url} (Attempt {attempt}/{self.max_retries}). "
                    f"Retrying in {backoff_delay:.2f}s... Reason: {error_msg}"
                )
                await asyncio.sleep(backoff_delay)

        logger.error(f"Exhausted max retries ({self.max_retries}) for URL: {url}")
        return CrawlFetchResult(url=url, error_message=error_msg)


page_fetcher = AsyncPageFetcher()
