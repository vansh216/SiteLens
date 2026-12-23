"""Unit tests for Step 3: Qdrant vector store, /api/ingest, and /api/chat."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import CompanyProfile, GraphExtractionResult
from app.services.chunker import TextChunk
from app.services.crawler import CrawledPage
from app.services.vector_store import RetrievedChunk, search_chunks, upsert_chunks


@pytest.mark.asyncio
async def test_vector_store_upsert_and_site_filtered_search() -> None:
    mock_client = MagicMock()
    mock_client.collection_exists = AsyncMock(side_effect=[False, True])
    mock_client.create_collection = AsyncMock()
    mock_client.create_payload_index = AsyncMock()
    mock_client.upsert = AsyncMock()
    mock_client.close = AsyncMock()
    mock_client.query_points = AsyncMock(
        return_value=SimpleNamespace(
            points=[
                SimpleNamespace(
                    score=0.91,
                    payload={
                        "site_id": "acme-com-123456",
                        "page_url": "https://acme.com/pricing",
                        "page_title": "Pricing",
                        "section_title": "Plans",
                        "content": "Pro plan costs $29/month.",
                    },
                )
            ]
        )
    )

    chunk = TextChunk(
        chunk_index=0,
        page_url="https://acme.com/pricing",
        page_title="Pricing",
        section_title="Plans",
        content="Pro plan costs $29/month.",
        token_count=6,
    )

    with patch("app.services.vector_store._get_qdrant_client", return_value=mock_client):
        stored = await upsert_chunks("acme-com-123456", [chunk], [[0.1, 0.2, 0.3]])
        results = await search_chunks("acme-com-123456", [0.1, 0.2, 0.3], limit=5)

    assert stored == 1
    mock_client.create_collection.assert_awaited_once()
    mock_client.create_payload_index.assert_awaited_once()
    assert len(results) == 1
    assert results[0].page_url == "https://acme.com/pricing"
    assert results[0].site_id == "acme-com-123456"

    # Verify site_id filter was passed to query_points
    call_kwargs = mock_client.query_points.call_args.kwargs
    query_filter = call_kwargs["query_filter"]
    assert query_filter.must[0].key == "site_id"
    assert query_filter.must[0].match.value == "acme-com-123456"


def test_ingest_endpoint_success() -> None:
    client = TestClient(app)
    fake_pages = [
        CrawledPage(url="https://acme.com", title="Acme", markdown="# Acme\nWe build AI tools."),
    ]

    fake_profile = CompanyProfile(
        site_id="acme-com-123456",
        url="https://acme.com",
        company_name="Acme",
        summary="We build AI tools.",
    )

    with (
        patch("app.api.ingest.crawl_website", AsyncMock(return_value=fake_pages)),
        patch("app.api.ingest.embed_texts", AsyncMock(return_value=[[0.1, 0.2, 0.3]])),
        patch("app.api.ingest.upsert_chunks", AsyncMock(return_value=1)),
        patch("app.api.ingest.extract_graph_from_pages", AsyncMock(return_value=GraphExtractionResult())),
        patch("app.api.ingest.upsert_graph", AsyncMock(return_value=(0, 0))),
        patch("app.api.ingest.extract_company_profile", AsyncMock(return_value=fake_profile)),
        patch("app.api.ingest.save_company_profile", AsyncMock(return_value=None)),
    ):
        resp = client.post("/api/ingest", json={"url": "https://acme.com", "max_pages": 5})

    assert resp.status_code == 200
    data = resp.json()
    assert data["site_id"].startswith("acme-com-")
    assert data["pages_crawled"] == 1
    assert data["chunks_stored"] == 1
    assert data["status"] == "completed"


def test_chat_endpoint_returns_not_found_when_no_chunks() -> None:
    client = TestClient(app)

    with (
        patch("app.api.chat.embed_query", AsyncMock(return_value=[0.1, 0.2, 0.3])),
        patch("app.api.chat.search_chunks", AsyncMock(return_value=[])),
    ):
        resp = client.post(
            "/api/chat",
            json={"site_id": "acme-com-123456", "question": "What is their revenue?"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "I could not find this on the site."
    assert data["citations"] == []


def test_chat_endpoint_returns_grounded_answer_with_citations() -> None:
    client = TestClient(app)
    fake_chunks = [
        RetrievedChunk(
            site_id="acme-com-123456",
            page_url="https://acme.com/pricing",
            page_title="Pricing",
            section_title="Pro Plan",
            content="The Pro plan costs $29/month and includes unlimited workspaces.",
            score=0.89,
        )
    ]

    with (
        patch("app.api.chat.embed_query", AsyncMock(return_value=[0.1, 0.2, 0.3])),
        patch("app.api.chat.search_chunks", AsyncMock(return_value=fake_chunks)),
        patch(
            "app.api.chat._generate_answer_sync",
            return_value="The Pro plan costs $29/month [1].",
        ),
    ):
        resp = client.post(
            "/api/chat",
            json={"site_id": "acme-com-123456", "question": "How much is the Pro plan?"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert "$29/month" in data["answer"]
    assert len(data["citations"]) == 1
    assert data["citations"][0]["page_url"] == "https://acme.com/pricing"
