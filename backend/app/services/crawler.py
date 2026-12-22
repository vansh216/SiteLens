"""Website crawler service powered by Crawl4AI."""

from __future__ import annotations

import hashlib
import re
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
except ImportError:  # pragma: no cover
    AsyncWebCrawler = None  # type: ignore[assignment]
    BrowserConfig = None  # type: ignore[assignment]
    CacheMode = None  # type: ignore[assignment]
    CrawlerRunConfig = None  # type: ignore[assignment]
from pydantic import BaseModel

from app.config import settings

SKIP_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".zip", ".tar", ".gz", ".mp4", ".mp3", ".css", ".js", ".xml", ".json",
}

PRIORITY_KEYWORDS = ("about", "product", "pricing", "feature", "career", "blog", "solution", "platform")


class CrawledPage(BaseModel):
    """Represents a single crawled web page with clean markdown."""

    url: str
    title: str
    markdown: str


def normalize_domain(netloc: str) -> str:
    """Normalize domain by lowercasing and stripping leading 'www.'."""
    host = netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def generate_site_id(url: str) -> str:
    """Create a deterministic, URL-safe site_id from a website URL."""
    parsed = urlparse(url)
    domain = normalize_domain(parsed.netloc) or "site"
    slug = re.sub(r"[^a-z0-9]+", "-", domain).strip("-")
    short_hash = hashlib.sha256(domain.encode("utf-8")).hexdigest()[:6]
    return f"{slug}-{short_hash}"


def _is_valid_same_domain_url(candidate: str, base_domain: str) -> bool:
    """Return True if candidate is an HTTP(S) URL on the same domain and not a binary asset."""
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return False
    if normalize_domain(parsed.netloc) != base_domain:
        return False
    path_lower = parsed.path.lower()
    return not any(path_lower.endswith(ext) for ext in SKIP_EXTENSIONS)


def _extract_links(result: object, current_url: str, base_domain: str) -> list[str]:
    """Extract and prioritize same-domain internal links from a Crawl4AI result."""
    raw_links: list[str] = []
    links_attr = getattr(result, "links", None)
    if isinstance(links_attr, dict):
        for group in ("internal", "external"):
            for item in links_attr.get(group, []) or []:
                href = item.get("href") if isinstance(item, dict) else getattr(item, "href", None)
                if href:
                    raw_links.append(href)

    # Fallback: scan markdown for [text](url) links if result.links is empty
    if not raw_links:
        markdown = getattr(result, "markdown", "") or ""
        raw_links = re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", markdown)

    seen: set[str] = set()
    cleaned: list[str] = []
    for href in raw_links:
        absolute = urldefrag(urljoin(current_url, href))[0].rstrip("/")
        if not absolute or absolute in seen:
            continue
        if _is_valid_same_domain_url(absolute, base_domain):
            seen.add(absolute)
            cleaned.append(absolute)

    # Prioritize high-signal company pages (about, products, pricing, careers, etc.)
    cleaned.sort(key=lambda u: (0 if any(k in u.lower() for k in PRIORITY_KEYWORDS) else 1, len(u)))
    return cleaned


def _extract_title(result: object, markdown: str, url: str) -> str:
    """Extract a clean page title from Crawl4AI metadata, markdown H1, or URL."""
    metadata = getattr(result, "metadata", None)
    if isinstance(metadata, dict) and metadata.get("title"):
        return str(metadata["title"]).strip()
    match = re.search(r"^#\s+(.+)$", markdown, flags=re.MULTILINE)
    if match:
        return match.group(1).strip()
    return url


async def crawl_website(
    url: str,
    max_pages: int | None = None,
) -> list[CrawledPage]:
    """Crawl a website up to max_pages (same domain only) and return clean markdown per page."""
    limit = max_pages if max_pages is not None else settings.max_crawl_pages
    start_url = urldefrag(url)[0].rstrip("/")
    base_domain = normalize_domain(urlparse(start_url).netloc)
    if not base_domain:
        raise ValueError(f"Invalid URL: {url}")

    queue: deque[str] = deque([start_url])
    visited: set[str] = set()
    pages: list[CrawledPage] = []

    if AsyncWebCrawler is None:
        raise RuntimeError("crawl4ai is not installed. Run 'pip install crawl4ai' or use Docker.")

    browser_config = BrowserConfig(headless=True, verbose=False)
    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=20,
        exclude_external_links=True,
        remove_overlay_elements=True,
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        while queue and len(pages) < limit:
            current_url = queue.popleft()
            if current_url in visited:
                continue
            visited.add(current_url)

            result = await crawler.arun(url=current_url, config=run_config)
            if not getattr(result, "success", False):
                continue

            raw_md = getattr(result, "markdown", "") or ""
            markdown = raw_md.strip() if isinstance(raw_md, str) else str(getattr(raw_md, "raw_markdown", "")).strip()
            if not markdown:
                continue

            title = _extract_title(result, markdown, current_url)
            pages.append(CrawledPage(url=current_url, title=title, markdown=markdown))

            for link in _extract_links(result, current_url, base_domain):
                if link not in visited:
                    queue.append(link)

    return pages
