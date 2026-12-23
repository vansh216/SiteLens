"""Gemini structured JSON extractor for knowledge graph entities and relationships."""

from __future__ import annotations

import asyncio

from google import genai
from google.genai import types

from app.config import settings
from app.schemas import CompanyProfile, ExtractedEntity, ExtractedRelationship, GraphExtractionResult
from app.services.crawler import CrawledPage

MAX_CHARS_PER_PAGE = 6000
PAGES_PER_BATCH = 3

EXTRACTION_INSTRUCTION = """You are a precise Knowledge Graph extraction engine.
Extract ONLY facts explicitly stated in the provided website pages.
Allowed entity types: Company, Product, Service, Industry, Customer, Person, Technology, Location.
Allowed relationship types:
- OFFERS (Company -> Product or Service)
- SERVES (Company -> Industry or Customer)
- COMPETES_WITH (Company -> Company)
- LED_BY (Company -> Person)
- USES (Company -> Technology)
- LOCATED_IN (Company -> Location)

Rules:
1. Every entity and relationship MUST include the exact source_url from the page header where it was found.
2. Keep entity names concise and canonical (e.g., "Stripe", "Kubernetes", "FinTech").
3. Do not invent or guess relationships not supported by the text."""


def _extract_batch_sync(pages: list[CrawledPage]) -> GraphExtractionResult:
    """Call Gemini synchronously with structured JSON output for a batch of pages."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")

    page_blocks = [
        f"=== PAGE URL: {page.url} | TITLE: {page.title} ===\n{page.markdown[:MAX_CHARS_PER_PAGE]}"
        for page in pages
    ]
    prompt = "Extract entities and relationships from these pages:\n\n" + "\n\n".join(page_blocks)

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_chat_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=EXTRACTION_INSTRUCTION,
            response_mime_type="application/json",
            response_schema=GraphExtractionResult,
            temperature=0.0,
        ),
    )

    if getattr(response, "parsed", None) is not None:
        return GraphExtractionResult.model_validate(response.parsed)
    if response.text:
        return GraphExtractionResult.model_validate_json(response.text)
    return GraphExtractionResult()


async def extract_graph_from_pages(pages: list[CrawledPage]) -> GraphExtractionResult:
    """Extract and deduplicate knowledge graph entities and relationships across crawled pages."""
    if not pages:
        return GraphExtractionResult()

    seen_entities: dict[tuple[str, str], ExtractedEntity] = {}
    seen_rels: dict[tuple[str, str, str], ExtractedRelationship] = {}

    for i in range(0, len(pages), PAGES_PER_BATCH):
        batch = pages[i : i + PAGES_PER_BATCH]
        result = await asyncio.to_thread(_extract_batch_sync, batch)

        for entity in result.entities:
            key = (entity.name.strip().lower(), entity.type)
            if entity.name.strip() and key not in seen_entities:
                seen_entities[key] = entity

        for rel in result.relationships:
            key = (rel.source.strip().lower(), rel.relation, rel.target.strip().lower())
            if rel.source.strip() and rel.target.strip() and key not in seen_rels:
                seen_rels[key] = rel

    return GraphExtractionResult(
        entities=list(seen_entities.values()),
        relationships=list(seen_rels.values()),
    )


def _extract_profile_sync(site_id: str, url: str, pages: list[CrawledPage]) -> CompanyProfile:
    """Call Gemini synchronously to extract a structured CompanyProfile JSON."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")

    # Prioritize homepage, about, products, and pricing pages within token budget
    sample_pages = pages[:6]
    page_blocks = [
        f"=== PAGE URL: {page.url} | TITLE: {page.title} ===\n{page.markdown[:4000]}"
        for page in sample_pages
    ]
    prompt = (
        f"Extract a structured company profile for site_id='{site_id}' and url='{url}' "
        "using ONLY the provided website pages. If pricing or any field is not mentioned, "
        "state 'Not specified on site' or leave the list empty.\n\n"
        + "\n\n".join(page_blocks)
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.generate_content(
        model=settings.gemini_chat_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=CompanyProfile,
            temperature=0.0,
        ),
    )

    if getattr(response, "parsed", None) is not None:
        profile = CompanyProfile.model_validate(response.parsed)
    elif response.text:
        profile = CompanyProfile.model_validate_json(response.text)
    else:
        profile = CompanyProfile(
            site_id=site_id,
            url=url,
            company_name=url,
            summary="No summary could be extracted.",
        )

    profile.site_id = site_id
    profile.url = url
    if not profile.source_urls:
        profile.source_urls = [p.url for p in sample_pages]
    return profile


async def extract_company_profile(
    site_id: str,
    url: str,
    pages: list[CrawledPage],
) -> CompanyProfile:
    """Extract a structured CompanyProfile from crawled pages."""
    return await asyncio.to_thread(_extract_profile_sync, site_id, url, pages)
