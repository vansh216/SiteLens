"""Multi-website comparison API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import CompanyProfile, CompareRequest, CompareResponse
from app.services.comparer import compare_sites
from app.services.profile_store import list_company_profiles

router = APIRouter()


@router.get("/sites", response_model=list[CompanyProfile])
async def list_ingested_sites() -> list[CompanyProfile]:
    """Return all cached company profiles available for chat, graph, or comparison."""
    return await list_company_profiles()


@router.post("", response_model=CompareResponse)
async def compare_websites(payload: CompareRequest) -> CompareResponse:
    """Compare 2 to 5 ingested websites side-by-side using cached profiles and Neo4j insights."""
    try:
        return await compare_sites(site_ids=payload.site_ids, aspects=payload.aspects)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
