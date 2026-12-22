"""Website ingestion endpoint: crawl -> chunk -> embed -> store in Qdrant."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import IngestRequest, IngestResponse
from app.services.chunker import chunk_pages
from app.services.crawler import crawl_website, generate_site_id
from app.services.embeddings import embed_texts
from app.services.extractor import extract_company_profile, extract_graph_from_pages
from app.services.graph_store import upsert_graph
from app.services.profile_store import save_company_profile
from app.services.vector_store import upsert_chunks

router = APIRouter()


@router.post("", response_model=IngestResponse)
async def ingest_website(payload: IngestRequest) -> IngestResponse:
    """Crawl a company website, chunk by headings, embed with Gemini, and store in Qdrant."""
    url_str = str(payload.url)
    site_id = generate_site_id(url_str)

    try:
        pages = await crawl_website(url_str, max_pages=payload.max_pages)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if not pages:
        raise HTTPException(
            status_code=422,
            detail="No crawlable content was found at the provided URL.",
        )

    chunks = chunk_pages(pages)
    if not chunks:
        raise HTTPException(
            status_code=422,
            detail="Crawled pages produced no text chunks to index.",
        )

    try:
        vectors = await embed_texts([chunk.content for chunk in chunks])
        stored_count = await upsert_chunks(site_id=site_id, chunks=chunks, vectors=vectors)
        extraction = await extract_graph_from_pages(pages)
        entities_count, rels_count = await upsert_graph(site_id=site_id, extraction=extraction)
        profile = await extract_company_profile(site_id=site_id, url=url_str, pages=pages)
        await save_company_profile(profile)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return IngestResponse(
        site_id=site_id,
        url=url_str,
        pages_crawled=len(pages),
        chunks_stored=stored_count,
        entities_extracted=entities_count,
        relationships_extracted=rels_count,
        status="completed",
    )
