"""Website Q&A endpoint: embed query -> site-filtered Qdrant search -> grounded Gemini answer."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from google import genai
from google.genai import types

from app.config import settings
from app.schemas import ChatRequest, ChatResponse, Citation
from app.services.embeddings import embed_query
from app.services.graph_store import get_graph_facts
from app.services.vector_store import RetrievedChunk, search_chunks

router = APIRouter()

NOT_FOUND_MESSAGE = "I could not find this on the site."

SYSTEM_INSTRUCTION = (
    "You are a factual Website Intelligence Assistant. "
    "Answer the user's question using ONLY the provided website excerpts. "
    "Cite supporting sources inline using [1], [2], etc. matching the excerpt numbers. "
    f"If the provided excerpts do not contain enough information to answer, reply with exactly: '{NOT_FOUND_MESSAGE}'"
)


def _generate_answer_sync(
    question: str,
    chunks: list[RetrievedChunk],
    graph_facts: list[str] | None = None,
) -> str:
    """Call Gemini synchronously to synthesize a grounded answer from vector + graph context."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")

    context_blocks = []
    for idx, chunk in enumerate(chunks, start=1):
        context_blocks.append(
            f"[{idx}] Page: {chunk.page_title} ({chunk.page_url}) | Section: {chunk.section_title}\n"
            f"{chunk.content}"
        )

    graph_section = ""
    if graph_facts:
        graph_section = "\n\nKnowledge Graph Facts:\n" + "\n".join(f"- {fact}" for fact in graph_facts)

    prompt = (
        "Website excerpts:\n\n"
        + "\n\n---\n\n".join(context_blocks)
        + graph_section
        + f"\n\nUser question: {question}"
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_chat_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1,
        ),
    )
    return (response.text or "").strip() or NOT_FOUND_MESSAGE


def _build_citations(chunks: list[RetrievedChunk]) -> list[Citation]:
    """Build deduplicated source citations from retrieved chunks."""
    seen_urls: set[str] = set()
    citations: list[Citation] = []
    for chunk in chunks:
        if not chunk.page_url or chunk.page_url in seen_urls:
            continue
        seen_urls.add(chunk.page_url)
        snippet = chunk.content[:200].strip() + ("..." if len(chunk.content) > 200 else "")
        citations.append(
            Citation(
                page_url=chunk.page_url,
                title=chunk.page_title or None,
                snippet=snippet,
            )
        )
    return citations


@router.post("", response_model=ChatResponse)
async def chat_with_website(payload: ChatRequest) -> ChatResponse:
    """Answer a question about a specific ingested website with source citations."""
    try:
        query_vector = await embed_query(payload.question)
        chunks = await search_chunks(site_id=payload.site_id, query_vector=query_vector, limit=6)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if not chunks:
        return ChatResponse(
            site_id=payload.site_id,
            answer=NOT_FOUND_MESSAGE,
            citations=[],
        )

    try:
        graph_facts = await get_graph_facts(payload.site_id, limit=20)
    except Exception:
        graph_facts = []

    try:
        answer = await asyncio.to_thread(_generate_answer_sync, payload.question, chunks, graph_facts)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if answer.strip().rstrip(".") == NOT_FOUND_MESSAGE.rstrip("."):
        return ChatResponse(
            site_id=payload.site_id,
            answer=NOT_FOUND_MESSAGE,
            citations=[],
        )

    return ChatResponse(
        site_id=payload.site_id,
        answer=answer,
        citations=_build_citations(chunks),
    )
