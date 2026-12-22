"""Qdrant vector store client with strict per-site metadata filtering."""

from __future__ import annotations

import uuid

from pydantic import BaseModel
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from app.config import settings
from app.services.chunker import TextChunk


class RetrievedChunk(BaseModel):
    """A chunk returned from Qdrant vector search with similarity score."""

    site_id: str
    page_url: str
    page_title: str
    section_title: str
    content: str
    score: float


def _get_qdrant_client() -> AsyncQdrantClient:
    """Create an async Qdrant client from settings."""
    return AsyncQdrantClient(url=settings.qdrant_url)


def _point_id(site_id: str, page_url: str, chunk_index: int) -> str:
    """Generate a deterministic UUID5 so re-ingesting a site updates cleanly."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{site_id}:{page_url}:{chunk_index}"))


async def ensure_collection(
    client: AsyncQdrantClient,
    vector_size: int,
    collection_name: str | None = None,
) -> None:
    """Create the Qdrant collection and site_id payload index if they do not exist."""
    name = collection_name or settings.qdrant_collection
    exists = await client.collection_exists(collection_name=name)
    if not exists:
        await client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
        await client.create_payload_index(
            collection_name=name,
            field_name="site_id",
            field_schema=PayloadSchemaType.KEYWORD,
        )


async def upsert_chunks(
    site_id: str,
    chunks: list[TextChunk],
    vectors: list[list[float]],
    collection_name: str | None = None,
) -> int:
    """Store embedded chunks in Qdrant with site_id and page_url metadata."""
    if not chunks or not vectors:
        return 0
    if len(chunks) != len(vectors):
        raise ValueError("chunks and vectors must have the same length.")

    name = collection_name or settings.qdrant_collection
    client = _get_qdrant_client()
    try:
        await ensure_collection(client, vector_size=len(vectors[0]), collection_name=name)

        points = [
            PointStruct(
                id=_point_id(site_id, chunk.page_url, chunk.chunk_index),
                vector=vector,
                payload={
                    "site_id": site_id,
                    "page_url": chunk.page_url,
                    "page_title": chunk.page_title,
                    "section_title": chunk.section_title,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]

        await client.upsert(collection_name=name, points=points, wait=True)
        return len(points)
    finally:
        await client.close()


async def search_chunks(
    site_id: str,
    query_vector: list[float],
    limit: int = 6,
    score_threshold: float = 0.35,
    collection_name: str | None = None,
) -> list[RetrievedChunk]:
    """Search Qdrant for top chunks strictly filtered by site_id."""
    name = collection_name or settings.qdrant_collection
    client = _get_qdrant_client()
    try:
        exists = await client.collection_exists(collection_name=name)
        if not exists:
            return []

        site_filter = Filter(
            must=[FieldCondition(key="site_id", match=MatchValue(value=site_id))]
        )

        response = await client.query_points(
            collection_name=name,
            query=query_vector,
            query_filter=site_filter,
            limit=limit,
            score_threshold=score_threshold,
            with_payload=True,
        )

        results: list[RetrievedChunk] = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                RetrievedChunk(
                    site_id=str(payload.get("site_id", site_id)),
                    page_url=str(payload.get("page_url", "")),
                    page_title=str(payload.get("page_title", "")),
                    section_title=str(payload.get("section_title", "")),
                    content=str(payload.get("content", "")),
                    score=float(point.score),
                )
            )
        return results
    finally:
        await client.close()
