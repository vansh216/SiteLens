"""Gemini embedding generation service."""

from __future__ import annotations

import asyncio

from google import genai
from google.genai import types

from app.config import settings

BATCH_SIZE = 50


def _get_client() -> genai.Client:
    """Create a Gemini API client using the configured API key."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")
    return genai.Client(api_key=settings.gemini_api_key)


def _embed_batch_sync(
    client: genai.Client,
    texts: list[str],
    task_type: str,
) -> list[list[float]]:
    """Synchronously embed a batch of texts using Gemini."""
    response = client.models.embed_content(
        model=settings.gemini_embedding_model,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    return [list(item.values) for item in response.embeddings]


async def embed_texts(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Embed a list of document chunks in batches using Gemini embeddings."""
    if not texts:
        return []

    client = _get_client()
    all_vectors: list[list[float]] = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        vectors = await asyncio.to_thread(_embed_batch_sync, client, batch, task_type)
        all_vectors.extend(vectors)

    return all_vectors


async def embed_query(query: str) -> list[float]:
    """Embed a single user search query for retrieval."""
    vectors = await embed_texts([query], task_type="RETRIEVAL_QUERY")
    return vectors[0]
