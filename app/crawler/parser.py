from typing import List, Tuple, Set
from bs4 import BeautifulSoup
from app.utils.url import canonicalize_url
from app.core.logging import logger


class ParsedPage:
    def __init__(self, title: str, visible_text: str, links: List[str]):
        self.title = title
        self.visible_text = visible_text
        self.links = links


class HTMLParserEngine:
    """Parses HTML documents to extract title, visible text, and hyperlinked URLs."""

    @staticmethod
    def parse(html_content: str, base_url: str) -> ParsedPage:
        if not html_content or not html_content.strip():
            return ParsedPage(title="", visible_text="", links=[])

        try:
            soup = BeautifulSoup(html_content, "lxml")
        except Exception:
            soup = BeautifulSoup(html_content, "html.parser")

        title = ""
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        elif soup.find("h1"):
            title = soup.find("h1").get_text(strip=True)

        for element in soup(["script", "style", "noscript", "header", "footer", "nav", "svg", "meta"]):
            element.decompose()

            element.decompose()

        text = soup.get_text(separator=" ", strip=True)
        clean_text = " ".join(text.split())

        discovered_links: Set[str] = set()
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
                continue
            
            canonical_link = canonicalize_url(href, base_url=base_url)
            if canonical_link and canonical_link.startswith(("http://", "https://")):
                discovered_links.add(canonical_link)

        return ParsedPage(
            title=title,
            visible_text=clean_text,
            links=list(discovered_links)
        )


html_parser = HTMLParserEngine()
