from urllib.parse import urlparse, urlunparse, urljoin, parse_qsl, urlencode
import re


def canonicalize_url(url: str, base_url: str = None) -> str:
    """Canonicalize and normalize a given URL."""
    if base_url:
        url = urljoin(base_url, url)

    parsed = urlparse(url)

    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()

    if not scheme or not netloc:
        return ""

    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]

    path = parsed.path
    if not path:
        path = "/"
    elif len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    query_params = parse_qsl(parsed.query, keep_blank_values=True)
    query_params.sort(key=lambda x: (x[0], x[1]))
    sorted_query = urlencode(query_params)

    canonicalized = urlunparse((scheme, netloc, path, parsed.params, sorted_query, ""))
    return canonicalized


def get_domain(url: str) -> str:
    """Extracts protocol + domain (netloc) from URL for robots.txt fetching."""
    parsed = urlparse(url)
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
