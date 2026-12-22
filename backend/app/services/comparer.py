"""Multi-website comparison service using cached CompanyProfile JSON and Neo4j insights."""

from __future__ import annotations

import asyncio
import json

from google import genai
from google.genai import types

from app.config import settings
from app.schemas import CompanyProfile, CompareResponse
from app.services.graph_store import get_shared_graph_insights
from app.services.profile_store import get_company_profile

COMPARISON_INSTRUCTION = """You are a B2B Competitive Intelligence Analyst.
Compare the provided company profiles strictly based on their extracted JSON data and Neo4j shared graph insights.
Output a clean Markdown comparison table with companies as columns and the requested aspects as rows, followed by a brief 2-3 bullet Key Takeaways section citing source URLs.
If a detail is missing for a company, write 'Not specified on site'. Never invent facts."""


def _generate_comparison_sync(
    profiles: list[CompanyProfile],
    aspects: list[str],
    shared_insights: list[str],
) -> str:
    """Call Gemini synchronously to produce a side-by-side Markdown comparison."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")

    profiles_json = json.dumps([p.model_dump() for p in profiles], indent=2)
    insights_text = "\n".join(f"- {item}" for item in shared_insights) if shared_insights else "None detected."
    aspects_text = ", ".join(aspects)

    prompt = (
        f"Compare these {len(profiles)} companies across the following aspects: {aspects_text}.\n\n"
        f"Company Profiles (JSON):\n{profiles_json}\n\n"
        f"Shared Knowledge Graph Insights:\n{insights_text}"
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    model_name = settings.gemini_pro_model or settings.gemini_chat_model
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=COMPARISON_INSTRUCTION,
            temperature=0.1,
        ),
    )
    return (response.text or "").strip()


async def compare_sites(
    site_ids: list[str],
    aspects: list[str] | None = None,
) -> CompareResponse:
    """Load structured profiles for 2-5 site_ids and generate a side-by-side comparison."""
    unique_ids = list(dict.fromkeys(site_ids))
    if len(unique_ids) < 2 or len(unique_ids) > 5:
        raise ValueError("Please provide between 2 and 5 distinct site_ids to compare.")

    profiles: list[CompanyProfile] = []
    missing: list[str] = []
    for sid in unique_ids:
        profile = await get_company_profile(sid)
        if profile is None:
            missing.append(sid)
        else:
            profiles.append(profile)

    if missing:
        raise ValueError(
            f"No cached profile found for site_id(s): {', '.join(missing)}. Please ingest them first."
        )

    try:
        shared_insights = await get_shared_graph_insights(unique_ids)
    except Exception:
        shared_insights = []

    target_aspects = aspects or ["products", "target_customers", "pricing", "tech_stack"]
    comparison_md = await asyncio.to_thread(
        _generate_comparison_sync, profiles, target_aspects, shared_insights
    )

    return CompareResponse(
        site_ids=unique_ids,
        comparison_markdown=comparison_md,
        shared_graph_insights=shared_insights,
    )
