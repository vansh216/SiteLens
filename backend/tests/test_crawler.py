"""Unit tests for the Crawl4AI website crawler service using mocked pages."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Provide lightweight crawl4ai stubs if crawl4ai is not installed in the test environment
if "crawl4ai" not in sys.modules:
    mock_crawl4ai = MagicMock()
    mock_crawl4ai.CacheMode.BYPASS = "bypass"
    sys.modules["crawl4ai"] = mock_crawl4ai

from app.services.crawler import crawl_website, generate_site_id, normalize_domain  # noqa: E402


def test_normalize_domain_and_site_id() -> None:
    assert normalize_domain("WWW.Example.com:443") == "example.com"
    assert normalize_domain("docs.example.com") == "docs.example.com"
    site_id_a = generate_site_id("https://www.example.com/about")
    site_id_b = generate_site_id("https://example.com/pricing")
    assert site_id_a == site_id_b
    assert site_id_a.startswith("example-com-")


@pytest.mark.asyncio
async def test_crawl_website_same_domain_and_max_pages() -> None:
    mock_pages = {
        "https://acme.com": SimpleNamespace(
            success=True,
            markdown="# Acme Corp\nWe build AI developer tools.",
            metadata={"title": "Acme Home"},
            links={
                "internal": [
                    {"href": "/about"},
                    {"href": "https://acme.com/pricing"},
                    {"href": "https://acme.com/logo.png"},  # should be skipped
                ],
                "external": [
                    {"href": "https://external-site.com/blog"},  # should be skipped
                ],
            },
        ),
        "https://acme.com/about": SimpleNamespace(
            success=True,
            markdown="# About Acme\nFounded in 2024.",
            metadata={"title": "About Acme"},
            links={"internal": [], "external": []},
        ),
        "https://acme.com/pricing": SimpleNamespace(
            success=True,
            markdown="# Pricing\nFree and Pro tiers.",
            metadata={"title": "Pricing"},
            links={"internal": [], "external": []},
        ),
    }

    async def fake_arun(url: str, config: object = None) -> SimpleNamespace:
        return mock_pages.get(url, SimpleNamespace(success=False, markdown="", metadata={}, links={}))

    mock_crawler_instance = MagicMock()
    mock_crawler_instance.arun = AsyncMock(side_effect=fake_arun)
    mock_crawler_cm = MagicMock()
    mock_crawler_cm.__aenter__ = AsyncMock(return_value=mock_crawler_instance)
    mock_crawler_cm.__aexit__ = AsyncMock(return_value=None)

    with (
        patch("app.services.crawler.AsyncWebCrawler", return_value=mock_crawler_cm),
        patch("app.services.crawler.BrowserConfig", return_value=MagicMock()),
        patch("app.services.crawler.CrawlerRunConfig", return_value=MagicMock()),
        patch("app.services.crawler.CacheMode", MagicMock(BYPASS="bypass")),
    ):
        # Test max_pages=2 cap
        pages = await crawl_website("https://acme.com", max_pages=2)

    assert len(pages) == 2
    assert pages[0].url == "https://acme.com"
    assert pages[0].title == "Acme Home"
    assert all("external-site.com" not in p.url for p in pages)
    assert all(not p.url.endswith(".png") for p in pages)
