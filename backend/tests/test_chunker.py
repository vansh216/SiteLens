"""Unit tests for the heading-based markdown chunker."""

from __future__ import annotations

from app.services.chunker import chunk_markdown, chunk_pages, estimate_tokens
from app.services.crawler import CrawledPage


def test_chunk_markdown_merges_small_sections_and_respects_max_tokens() -> None:
    para = " ".join(["word"] * 120)  # ~156 tokens per paragraph
    markdown = (
        f"# Overview\n{para}\n\n"
        f"## Features\n{para}\n\n"
        f"## Pricing\n{para}\n\n"
        f"## Enterprise\n{para}\n\n"
        f"## Careers\n{para}"
    )
    page = CrawledPage(url="https://acme.com", title="Acme", markdown=markdown)

    chunks = chunk_markdown(page, min_tokens=500, max_tokens=800)

    assert len(chunks) >= 2
    assert all(c.page_url == "https://acme.com" for c in chunks)
    assert all(c.token_count <= 800 for c in chunks)
    assert chunks[0].section_title == "Overview"


def test_chunk_markdown_splits_oversized_section() -> None:
    # ~1,300 tokens in a single section across multiple paragraphs
    paragraphs = [" ".join([f"token{i}"] * 150) for i in range(6)]
    markdown = "# Deep Dive\n\n" + "\n\n".join(paragraphs)
    page = CrawledPage(url="https://acme.com/deep", title="Deep Dive", markdown=markdown)

    chunks = chunk_markdown(page, min_tokens=500, max_tokens=800)

    assert len(chunks) >= 2
    assert all(c.token_count <= 800 for c in chunks)
    assert all(c.section_title == "Deep Dive" for c in chunks)


def test_chunk_pages_sequential_indices() -> None:
    p1 = CrawledPage(url="https://acme.com/1", title="Page 1", markdown="# One\nHello world.")
    p2 = CrawledPage(url="https://acme.com/2", title="Page 2", markdown="# Two\nGoodbye world.")

    chunks = chunk_pages([p1, p2])
    assert [c.chunk_index for c in chunks] == [0, 1]
    assert estimate_tokens("one two three") >= 3
